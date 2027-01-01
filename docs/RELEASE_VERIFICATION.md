# Release verification / Проверка релиза 0.2.2

Input archive SHA256: `053076f2593b430bea470ab505570772de6c6144d2e190692a55beb24c82222d` (matched owner report). All 48 input files preserved, with deployment and documentation edits.

Static Python AST and YAML parsing passed. Historical reports, screenshots and 20/20 tests belong to v0.2.1. Fresh tests could not collect because MCP is absent; locked dependencies could not be installed in the available package environment (annotated-doc==0.0.7 unavailable). Docker/Podman are absent. No fresh security scanner or GitHub Actions run is claimed.

Release gate: owner approves private GitHub upload; all CI jobs pass, including installation, security, browser and Docker Compose backup/restore; owner verifies license and approves public visibility. If dependencies cannot resolve in CI, regenerate the lock from available compatible releases and rerun all tests and scanners before publication. Do not weaken hash checking. No agents, production servers, publication or application submission were performed.
