# VibeCod AgentKit

Local-first, provider-neutral infrastructure for coordinating AI agents. A small FastAPI + SQLite service with an agent registry, persistent notes, optimistic-lock tasks, reported quota snapshots, audit events, a read-only MCP server and a local web dashboard. No external model calls, no paid services required. Version 0.2.2.

[Русская документация](README.ru.md) · [API](docs/API.md) · [Security](SECURITY.md) · [Roadmap](ROADMAP.md) · [Publication checklist](docs/PUBLISH_RU.md)

## Screenshots

Desktop dashboard (tasks view):

![Desktop interface](screenshots/agentkit-desktop.png)

Mobile view, 390×844:

<img src="screenshots/agentkit-mobile.png" width="320" alt="Mobile interface">

## Run locally

Requires Python 3.11+ (tested on Python 3.11, 3.12 and 3.13). Create a clean virtual environment and install the pinned dependencies with hash verification, then install the package itself (this provides the `agentkit` / `agentkit-mcp` commands and makes `python -m agentkit.mcp_server` available from any directory):

```sh
# Linux / macOS
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --require-hashes -r requirements.lock
python -m pip install --no-deps .
```

```powershell
# Windows PowerShell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --require-hashes -r requirements.lock
python -m pip install --no-deps .
```

Generate a unique local token (do not commit or share it):

```sh
# Linux / macOS
export AGENTKIT_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
# Windows PowerShell:
# $env:AGENTKIT_TOKEN = python -c "import secrets; print(secrets.token_urlsafe(32))"
python -m agentkit
```

Open http://127.0.0.1:8000 and enter the token. The UI is empty on first launch; create an agent, assign a task, record a note, and enter a quota observation. Optional: run `python examples/seed_demo.py` before starting the app to populate a separate demo database (see script). No agents are executed. Usage records are manual or externally supplied observations, not live provider balances. Unknown limits remain unknown. Each quota window uses consistent units chosen by the reporting client.

## MCP through stdio

After the clean install above, `agentkit` and `agentkit-mcp` are installed in the virtual environment and `python -m agentkit.mcp_server` works from any working directory. `AGENTKIT_TOKEN` is not needed for MCP: the stdio server reads the SQLite database directly using OS file permissions.

Copy `examples/mcp-config.json` into your trusted MCP client configuration and replace both placeholders with absolute paths:

- `command`: absolute path to the Python executable in the same virtual environment, e.g. `/home/user/agentkit/.venv/bin/python` on Linux/macOS or `C:\Users\user\agentkit\.venv\Scripts\python.exe` on Windows;
- `AGENTKIT_DB`: absolute path to the same database file used by the API (for example `/home/user/agentkit/data/agentkit.db` or `C:\Users\user\agentkit\data\agentkit.db`).

Alternatively use the installed console script as `command` (`.../.venv/bin/agentkit-mcp` or `...\.venv\Scripts\agentkit-mcp.exe`) with an empty `args` list. Tools list agents, tasks, memory for a specified agent, quotas and events. No tool modifies data or launches agents. The MCP process inherits local filesystem permissions; only trusted users/clients may use it. Do not expose an unauthenticated network MCP endpoint.

## Docker

Create a local `.env` from `.env.example`, replacing the token placeholder with a strong random token.

```sh
docker compose up --build
```

Open http://127.0.0.1:8000. The volume retains the database. Stop with `docker compose down`; don't use `-v` unless intentionally erasing the database. For backups, run `docker compose exec -T agentkit python -m agentkit backup --db /data/agentkit.db --out /tmp/agentkit-backup.db` and then `docker compose cp agentkit:/tmp/agentkit-backup.db ./agentkit-backup.db`. Keep backups private. The image installs dependencies from `requirements.lock` with hash verification, runs as non-root uid 10001 and keeps `/data` as a writable volume. The CI `docker` job builds the image, checks `/health`, non-root uid and backup creation.

## Tests

```sh
python -m unittest discover -s tests -v
```

The suite contains 20 tests (API, migrations, backup/restore, RBAC, task concurrency, memory TTL/search, MCP stdio round-trip, UI/CSP checks). Runtime and test dependencies are fully pinned with PyPI sha256 hashes in `requirements.lock` (33 packages).

Optional browser smoke test (needs Playwright + Chromium, not included in the runtime lock):

```sh
python -m pip install playwright==1.64.1
python -m playwright install chromium
python tests/browser_smoke.py --out screenshots
```

The script starts a temporary local server with the current interpreter, checks CSP/XSS, agent/task/memory/quota flows, task version conflict, EN/RU and mobile 390×844 layout, and saves screenshots in `screenshots/`. Use `--server-python /path/to/venv/bin/python` if the script is launched from a different Python environment than the one with AgentKit dependencies. Scanner reports from pip-audit, gitleaks, ruff and bandit are in `reports/` (see `reports/README.md`); GitHub Actions runs tests, scanners, browser smoke and Docker checks.

## About the project

This is a standalone implementation. It contains no proprietary platform database, credentials or customer data. It is not affiliated with OpenAI or any other provider. No usage or adoption claims are made. License: Apache-2.0 (see `LICENSE` and `NOTICE`).

Release 0.2.2 passed all 12 jobs in [GitHub Actions run #1](https://github.com/travelkz394-glitch/vibecod-agentkit/actions/runs/53084097413), including nine OS/Python combinations, security, browser and Docker Compose backup/restore. Historical reports and screenshots describe 0.2.1; see [release verification](docs/RELEASE_VERIFICATION.md) for the exact tested commit.
