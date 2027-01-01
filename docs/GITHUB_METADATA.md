# GitHub repository metadata (English)

Prepared for the public repository; nothing has been published automatically.

## About / short description

> Local-first, provider-neutral coordination layer for AI agents: SQLite tasks with optimistic locking, memory notes with TTL, read-only MCP stdio server, quota snapshots, and a local web dashboard. No model execution, no cloud dependency.

Shorter variant (for the GitHub About field, under 350 characters):

> Local-first coordination layer for AI agents: versioned tasks, memory, quota snapshots, read-only MCP server and local web UI. SQLite + FastAPI, no model execution or cloud dependency.

## Suggested GitHub Topics

`ai-agents`, `agent-orchestration`, `multi-agent`, `mcp`, `model-context-protocol`, `fastapi`, `sqlite`, `local-first`, `python`, `agent-memory`, `task-management`, `quota-tracking`, `open-source`

## Suggested release title

`v0.2.2 — public release preparation`

## Suggested release notes

- Clean public source archive with pinned dependencies (`requirements.lock`, 33 packages with sha256 hashes)
- Version 0.2.2: migrations, scoped tokens/RBAC, task idempotency/lease/heartbeat/cancel, memory search/TTL, backup/restore/export, read-only MCP stdio, EN/RU web UI
- Verified in [GitHub Actions run #1](https://github.com/travelkz394-glitch/vibecod-agentkit/actions/runs/53084097413): 20/20 tests in each of nine OS/Python environments; all 12 jobs passed
- Browser smoke (desktop + mobile 390×844), CSP/XSS checks, pip-audit, gitleaks, ruff, bandit reports in `reports/`
- GitHub Actions: test matrix, security scanners, browser smoke, Docker build/health/backup/restore checks all passed

## First-run repository settings

- Enable GitHub Actions for the repository.
- Enable private vulnerability reporting (Security → Reporting).
- Add a license notice check: repository license is Apache-2.0 (`LICENSE`, `NOTICE`).
- Do not commit `.env`, databases, archives, tokens or personal data; `.gitignore` covers them.
- Publication requires owner confirmation; do not publish before approval.
