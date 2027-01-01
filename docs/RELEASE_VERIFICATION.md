# Release verification / Проверка релиза 0.2.2

Date: 2027-01-01. Tested source commit: `0ee34842855aa0725131c31b8d001c80bd75d207`. [GitHub Actions run #1](https://github.com/travelkz394-glitch/vibecod-agentkit/actions/runs/53084097413) completed successfully, 12/12 jobs.

- Windows, macOS and Ubuntu × Python 3.11, 3.12, 3.13: 20 tests passed in each of nine jobs (180 test executions).
- Docker Compose: build, container health, non-root uid 10001, unauthorized API response, SQLite backup/restore and dump comparison passed.
- Security job: pip-audit 32 dependencies on the Linux runner, 0 known vulnerabilities; Gitleaks 0 leaks; Ruff passed; Bandit high-severity gate passed.
- Browser smoke: desktop and mobile, passed.
- Archive reports and screenshots in reports/ and screenshots/ are historical v0.2.1 evidence; the linked CI run is the fresh v0.2.2 evidence.

The source archive SHA256 was `1f3eb1c0b36b75ed22bc31fb6350d8e52a9b2e3aec55db875d468403f7f50f1d`. The follow-up commit updates documentation only; executable code, configuration and lockfile are unchanged. CI was intentionally skipped for that documentation-only commit.

Owner approval of public visibility and the OpenAI application remains required. No release tag, public exposure, production deployment or application submission has occurred. The project remains an early-stage local-first tool, not an independently audited production service.
