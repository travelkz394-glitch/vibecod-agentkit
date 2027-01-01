# Changelog

## 0.2.2 — release candidate (2027-01-01)
- Docker healthcheck and hardened Compose CI smoke, authentication check, backup/restore comparison and unconditional cleanup.
- Corrected backup instructions and clarified historical test evidence.
- Runtime CI verified: [all 12 jobs passed](https://github.com/travelkz394-glitch/vibecod-agentkit/actions/runs/53084097413); Docker Compose build, startup, backup and restore verified.

## 0.2.1 — public release preparation (2027-01-01)
- Version bumped to 0.2.1 across package metadata, CLI, API `/health`, UI and docs; `agentkit.__version__` aligned with package version
- Public archive cleaned: caches and local logs removed; `.gitignore` and `.dockerignore` extended; scanner reports sanitized of local paths
- Clean-install instructions fixed: install pinned dependencies from `requirements.lock` with `--require-hashes`, then install the package (`pip install --no-deps .`) so `agentkit` / `agentkit-mcp` and `python -m agentkit.mcp_server` work from any directory
- MCP setup instructions clarified for a fresh virtual environment on Linux/macOS/Windows (absolute interpreter and database paths)
- README.md and README.ru.md updated with embedded desktop/mobile screenshots, clean install, MCP, Docker and verification sections
- NOTICE finalized, publication checklist updated, repository description/GitHub Topics draft and OpenAI application draft refreshed
- Tested clean installs and 20 tests on Python 3.11, 3.12 and 3.13; browser smoke re-run on desktop and 390×844 mobile; scanner reports refreshed (pip-audit, gitleaks, ruff, bandit)

## 0.2.0 — staged functional release (2027-01-01)
- SQLite schema migrations with journal; upgrade from 0.1 keeps existing data
- Scoped API tokens: operator, readonly, agent (own data only); revocation; foreign access 403
- Task idempotency key, leases/heartbeat, cancellation and concurrent-write protection
- Memory search, TTL/expiry policy, untrusted-data flag and expired-note cleanup
- Provider adapter capability discovery (interface only; no scraping, no live calls); stale/unknown quota state
- CLI commands: migrate, backup, restore, export, version; JSON export without token hashes
- EN/RU interface switch, memory search UI, quota stale state, manual-only policy preserved
- Additional tests for migrations, backup/restore, RBAC, concurrency, quarantine/unknown states
- P0 hardening: full `requirements.lock` with sha256 hashes (33 packages); pip-audit/gitleaks/ruff/bandit reports in `reports/`; GitHub Actions jobs for tests, security scanners, browser smoke and Docker; Playwright browser smoke script + desktop/mobile screenshots; mobile navigation/table CSS fix (390x844); removed unused test imports

## 0.1.0 — release candidate (2027-01-01)
- Standalone SQLite core and authenticated REST API
- Agent registry, notes, optimistic task updates, quota observations, metadata audit
- Read-only stdio MCP, local browser dashboard, tests and Docker configuration
- Initial documentation and publication checklist
