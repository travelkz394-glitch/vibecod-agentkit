# Codex for Open Source — draft / черновик (v0.2.2)

Official application: https://openai.com/form/codex-for-oss/
Russian page: https://openai.com/ru-RU/form/codex-for-oss/
Program details: https://developers.openai.com/community/codex-for-oss

Checked 2027-01-01: the program offers selected maintainers six months of ChatGPT Pro, conditional Codex Security access and possible API credits. OpenAI looks for active maintenance, meaningful usage, ecosystem importance or broad adoption. A new candidate without real public activity has weak evidence; no approval or fixed dollar amount is guaranteed. Review the current form and terms before applying.

## English draft (adapt to actual form fields)
**Project:** VibeCod AgentKit
**Version / tag:** v0.2.2 (public release preparation; not yet published at the time of drafting)
**Public repository URL:** https://github.com/travelkz394-glitch/vibecod-agentkit (currently private; publish only after owner approval)
**Maintainer name / contact:** [your verified name and email]
**Role:** [repository owner/core maintainer; verify after publication]

**Description:** VibeCod AgentKit is an early-stage, local-first Python toolkit for coordinating AI coding agents independently of their providers. The 0.2.2 release includes a SQLite-backed FastAPI service with migrations, scoped operator/readonly/agent tokens, optimistic-lock tasks with idempotency keys, leases, heartbeats and cancellation, memory notes with search, TTL and an untrusted-content flag, manually reported quota snapshots with provenance, backup/restore/export CLI commands, a local EN/RU web dashboard and a read-only MCP stdio server. Dependencies are pinned with sha256 hashes; tests and security/scanner checks (pip-audit, gitleaks, ruff, bandit) and a browser smoke test are set up in GitHub Actions. It does not initiate provider model calls or expose private infrastructure.

**Why support would help:** Codex would help maintain the public toolkit by reviewing pull requests, improving tests, assessing security, documenting MCP integrations and preparing releases. We intend to prioritize secure local deployment and reproducible examples. API credits, if available, would support clearly scoped OSS maintenance workflows; they would not be represented as unlimited model usage.

**Adoption and maintenance evidence:** This is a newly prepared project. No public adoption metrics are claimed. Before submitting, add actual repository activity, releases, third-party usage or community feedback where available. [Insert verified evidence and links after publication.]

**Security and quality status:** GitHub Actions run #1 passed all 12 jobs: 20 tests on each of nine Windows/macOS/Ubuntu and Python 3.11/3.12/3.13 combinations, browser smoke, Docker Compose health and backup/restore; pip-audit reported 0 known vulnerabilities for 32 Linux-runner dependencies, Gitleaks reported 0 leaks, Ruff and Bandit high-severity gate passed. Evidence: https://github.com/travelkz394-glitch/vibecod-agentkit/actions/runs/53084097413. Not an independent external audit.

**License:** Apache-2.0 (see `LICENSE` and `NOTICE`).

## Русский смысл
Просим поддержку сопровождения открытого AgentKit: проверка PR, тесты, безопасность, документация MCP и выпуск релизов. Указать реальную статистику GitHub, текущий статус и роль владельца. Не утверждать, что проект уже широко используется, если это не так. Не отправлять заявку до появления публичного репозитория и подтверждения всех полей владельцем.

Complete maintainer details and verify public visibility and actual adoption evidence before submission. No application has been submitted.
