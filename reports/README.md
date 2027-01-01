# Scanner and verification reports (AgentKit 0.2.1, 2027-01-01)

Reports in this directory were produced on the v0.2.1 public source tree. Local machine paths and personal data have been removed from the JSON files. Clean installs from `requirements.lock` and the 20-test suite passed on Python 3.11.18, 3.12.16 and 3.13.5 (see `docs/TEST_RESULTS.txt`).

| Check | Command | Result |
|---|---|---|
| Dependencies (PyPI/OSV) | `python -m pip_audit -r requirements.lock --format json --output reports/pip-audit.json` | 33 dependencies, 0 known vulnerabilities |
| Secrets | `gitleaks dir . --redact --report-format json --report-path reports/gitleaks.json` (gitleaks v8.30.1, checksum verified) | 0 leaks |
| Lint (E/F) | `python -m ruff check agentkit tests --output-format json` | 0 findings (E501/E701/E702 ignored for compact style, configured in `pyproject.toml`) |
| Static security | `python -m bandit -r agentkit -f json -o reports/bandit.json` | 0 high, 0 low, 2 medium (B608 SQL string construction, reviewed false positives) |
| Browser smoke | `python tests/browser_smoke.py --out screenshots` (Playwright + Chromium) | OK; desktop 1440×900 and mobile 390×844, version 0.2.1, CSP blocks inline script, XSS text escaped, task version conflict, memory search/delete, quota snapshot |

## Bandit medium findings (reviewed)

- `agentkit/store.py:116` (B608): the table name is checked against the fixed
  `{"agents","tasks","memory","quotas","events"}` allowlist on line 113; filter
  columns and sort order come from fixed literals, values are bound with `?`.
- `agentkit/store.py:345` (B608): iterates over a fixed tuple of seven table
  names only; no user input reaches the SQL string.

No code change is required for these false positives. High-severity Bandit
checks are enforced in CI (`bandit -r agentkit -lll`).

## Not verified in the local environment

- Docker build/run: Docker is not installed in the local authoring environment.
  The `docker` CI job builds the image, starts the container, checks uid 10001,
  `/health`, backup and restore. Compose and workflow YAML were parsed locally.
- GitHub Actions execution: workflow YAML was parsed locally; the matrix run
  happens on GitHub after the owner pushes the repository.
- MCP compatibility was checked with the official `mcp` Python client over
  stdio on Python 3.11, 3.12 and 3.13 (20/20 tests OK); other third-party MCP
  clients were not tested.
