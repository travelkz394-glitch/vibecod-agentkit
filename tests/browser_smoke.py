"""Optional browser smoke test for AgentKit UI (desktop + mobile 390x844).

Run with a Python environment that has Playwright installed:
  python tests/browser_smoke.py --server-python .venv/Scripts/python.exe --out screenshots

It starts a temporary AgentKit server on an ephemeral localhost port, uses a
random test token kept in memory only, checks CSP/XSS, agents, tasks, version
conflict, memory notes + delete, quotas, RU/EN and saves screenshots.
"""
import argparse
import datetime as dt
import json
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait_health(base, timeout=90):
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(base + "/health", timeout=5) as r:
                if r.status == 200:
                    return
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(0.5)
    raise RuntimeError(f"AgentKit server did not start: {last}")


def main():
    expect.set_options(timeout=30000)
    ap = argparse.ArgumentParser()
    ap.add_argument("--server-python", default=sys.executable)
    ap.add_argument("--out", default=str(ROOT / "screenshots"))
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    token = secrets.token_urlsafe(36)
    port = free_port()
    base = f"http://127.0.0.1:{port}"
    tmpdir = tempfile.TemporaryDirectory(prefix="agentkit-browser-")
    env = {
        **os.environ,
        "AGENTKIT_TOKEN": token,
        "AGENTKIT_DB": str(Path(tmpdir.name) / "smoke.db"),
        "AGENTKIT_HOST": "127.0.0.1",
        "AGENTKIT_PORT": str(port),
        "AGENTKIT_ALLOWED_HOSTS": "127.0.0.1,localhost",
    }
    proc = subprocess.Popen(
        [args.server_python, "-m", "agentkit"],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    report = {"checks": [], "console_errors": [], "page_errors": []}
    try:
        wait_health(base)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1440, "height": 900})
            page = context.new_page()
            page.set_default_timeout(60000)
            page.set_default_navigation_timeout(60000)
            page.on("pageerror", lambda e: report["page_errors"].append(str(e)))
            page.on("console", lambda m: report["console_errors"].append(m.text) if m.type == "error" else None)
            dialogs = []
            page.on("dialog", lambda d: (dialogs.append(d.type), d.accept()))

            resp = page.goto(base + "/", wait_until="networkidle")
            expect(page.locator(".brand")).to_contain_text("0.2.2")
            report["checks"].append("UI shows version 0.2.2")
            csp = resp.headers.get("content-security-policy", "")
            assert "default-src 'self'" in csp and "frame-ancestors 'none'" in csp, csp
            report["checks"].append("CSP header present and restrictive")
            inline_ran = page.evaluate(
                "() => { const s = document.createElement('script'); s.textContent = 'window.__inline = 1'; "
                "document.body.appendChild(s); return window.__inline === 1; }"
            )
            assert not inline_ran, "inline script was not blocked by CSP"
            report["console_errors"].clear()  # expected CSP violation log from the negative test
            report["checks"].append("CSP blocks inline script injection")

            page.fill('#login input[name="token"]', token)
            page.click("#login button")
            expect(page.locator("#workspace")).to_be_visible()
            report["checks"].append("login with token")

            # RU/EN toggle
            page.click("#lang")
            expect(page.locator("html")).to_have_attribute("lang", "ru")
            expect(page.locator("#heading")).to_have_text("Обзор")
            page.click("#lang")
            expect(page.locator("html")).to_have_attribute("lang", "en")
            report["checks"].append("RU/EN toggle")

            # Agent create + HTML/XSS text handling
            page.click('button[data-tab="agents"]')
            page.click("#create")
            page.fill('#edit-form input[name="id"]', "smoke-agent")
            page.fill('#edit-form input[name="name"]', '<img src=x onerror="window.__xss=1">')
            page.select_option('#edit-form select[name="status"]', "idle")
            page.click('#edit-form button[type="submit"]')
            expect(page.locator("#content")).to_contain_text("smoke-agent")
            expect(page.locator("#content")).to_contain_text('<img src=x onerror="window.__xss=1">')
            assert page.evaluate("() => window.__xss === undefined"), "XSS executed"
            assert not dialogs, f"unexpected dialogs: {dialogs}"
            report["checks"].append("agent create and HTML rendered as text (no XSS)")

            # Task create, edit, and version conflict
            page.click('button[data-tab="tasks"]')
            page.click("#create")
            page.fill('#edit-form input[name="title"]', "Smoke task")
            page.fill('#edit-form textarea[name="description"]', "Browser smoke task")
            page.fill('#edit-form input[name="agent_id"]', "smoke-agent")
            page.click('#edit-form button[type="submit"]')
            expect(page.locator("#content")).to_contain_text("Smoke task")
            auth = {"Authorization": "Bearer " + token}
            tasks = context.request.get(base + "/api/tasks", headers=auth).json()
            task = next(t for t in tasks if t["title"] == "Smoke task")
            task_id = task["id"]
            # Edit form is opened with version 1; change the task via API behind its back.
            page.locator("#content tr", has_text="Smoke task").get_by_role("button", name="Edit").click()
            r = context.request.patch(
                base + f"/api/tasks/{task_id}",
                headers={**auth, "Content-Type": "application/json"},
                data=json.dumps({"expected_version": 1, "progress": 20, "status": "running"}),
            )
            assert r.status == 200, r.text()
            page.fill('#edit-form input[name="progress"]', "50")
            page.select_option('#edit-form select[name="status"]', "running")
            page.click('#edit-form button[type="submit"]')
            expect(page.locator("#notice")).to_contain_text("Task changed; reload before editing")
            report["checks"].append("task create/edit and version conflict notice")
            page.locator("#edit-form").get_by_role("button", name="Cancel").click()
            page.click("#refresh")

            # Memory note create, search, delete with confirm
            page.click('button[data-tab="memory"]')
            page.click("#create")
            page.fill('#edit-form input[name="agent_id"]', "smoke-agent")
            page.fill('#edit-form input[name="topic"]', "smoke-note")
            page.fill('#edit-form textarea[name="content"]', "note content <b>not html</b>")
            page.click('#edit-form button[type="submit"]')
            expect(page.locator("#content")).to_contain_text("smoke-note")
            page.fill('#search', "smoke-note")
            expect(page.locator("#content")).to_contain_text("note content <b>not html</b>")
            page.locator("#content tr", has_text="smoke-note").get_by_role("button", name="Delete").click()
            expect(page.locator("#content")).not_to_contain_text("smoke-note")
            report["checks"].append("memory note create, search, delete")

            # Quota snapshot
            page.click('button[data-tab="quotas"]')
            page.click("#create")
            page.fill('#edit-form input[name="agent_id"]', "smoke-agent")
            page.select_option('#edit-form select[name="window"]', "5h")
            page.fill('#edit-form input[name="used"]', "30")
            page.fill('#edit-form input[name="capacity"]', "100")
            page.fill('#edit-form input[name="source"]', "manual browser smoke")
            page.fill('#edit-form input[name="observed_at"]', dt.datetime.now(dt.timezone.utc).isoformat())
            page.click('#edit-form button[type="submit"]')
            expect(page.locator("#content")).to_contain_text("30 / 100")
            expect(page.locator("#content")).to_contain_text("observed")
            report["checks"].append("quota snapshot create visible")

            page.click('button[data-tab="tasks"]')
            expect(page.locator("#content")).to_contain_text("Smoke task")
            page.screenshot(path=str(out / "agentkit-desktop.png"), full_page=True)
            report["checks"].append("desktop screenshot saved")

            # Mobile 390x844
            mobile = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
            mp = mobile.new_page()
            mp.on("pageerror", lambda e: report["page_errors"].append("mobile: " + str(e)))
            mp.on("console", lambda m: report["console_errors"].append("mobile: " + m.text) if m.type == "error" else None)
            mp.goto(base + "/", wait_until="networkidle")
            mp.fill('#login input[name="token"]', token)
            mp.click("#login button")
            expect(mp.locator("#workspace")).to_be_visible()
            mp.click("#lang")
            expect(mp.locator("#heading")).to_have_text("Обзор")
            mp.click('button[data-tab="tasks"]')
            expect(mp.locator("#content")).to_contain_text("Smoke task")
            overflow = mp.evaluate("() => document.documentElement.scrollWidth > window.innerWidth")
            assert not overflow, "mobile horizontal overflow"
            mp.screenshot(path=str(out / "agentkit-mobile.png"), full_page=True)
            report["checks"].append("mobile 390x844 login, RU, task list, no horizontal overflow, screenshot")
            mobile.close()
            context.close()
            browser.close()
            report["console_errors"] = [e for e in report["console_errors"] if "409" not in e and "Conflict" not in e]
            assert not report["page_errors"], report["page_errors"]
            assert not report["console_errors"], report["console_errors"]
            report["ok"] = True
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
        tmpdir.cleanup()
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
