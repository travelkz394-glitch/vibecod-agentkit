# API reference / Контракт API (0.2.1)

Base URL: http://127.0.0.1:8000. All /api endpoints require Authorization: Bearer <token>. The master AGENTKIT_TOKEN is an operator token. `/api/tokens` can create scoped tokens: `operator` (full), `readonly` (GET only), `agent` (own agent_id data only). Revoked tokens return 401; foreign agent access returns 403. POST/PATCH bodies use application/json.

| Method | Path | Purpose / Example body |
|---|---|---|
| GET | /api/agents, /api/tasks, /api/memory, /api/quotas, /api/events | List (limit 1–200, offset, agent_id where allowed; memory supports `q` search) |
| POST | /api/agents | Upsert by ID (operator only): {"id":"codex-demo","name":"Demo","status":"idle"} |
| POST | /api/tasks | {"title":"Review docs","description":"Optional","agent_id":"codex-demo"}; optional `Idempotency-Key` header |
| PATCH | /api/tasks/{id} | {"expected_version":1,"status":"running","progress":25}; stale version 409; cancelled task blocks agent updates |
| POST | /api/tasks/{id}/lease | {"expected_version":1,"agent_id":"codex-demo","ttl_seconds":300} |
| POST | /api/tasks/{id}/heartbeat | {"lease_owner":"codex-demo","ttl_seconds":300,"expected_version":2} |
| POST | /api/tasks/{id}/cancel | {"expected_version":2,"reason":"manual stop"}; manual operator edits remain possible by version check |
| GET/POST | /api/memory | {"agent_id":"codex-demo","topic":"Decision","content":"Use SQLite"}; response rows include `untrusted: true`, `expires_at` |
| DELETE | /api/memory/1 | 204; agent only own notes |
| GET/POST | /api/quotas | POST {"agent_id":"codex-demo","window":"5h","used":30,"capacity":100,"source":"manual demo","observed_at":"2026-12-31T12:00:00Z","reset_at":"2026-12-31T17:00:00Z"}; GET adds state/fresh/stale/remaining, no automatic reset |
| GET | /api/adapters | Capability discovery (interface only; no scraping/live calls) |
| GET/POST | /api/tokens | Operator only: create/read scoped tokens; POST {"name":"agent-a","role":"agent","agent_id":"codex-demo"}; token returned once |
| DELETE | /api/tokens/{id} | Revoke token (204) |
| GET | /api/export | Operator JSON export (api token hashes excluded) |
| GET | /api/openapi.json | Operator/readonly schema |

Errors: 401 unauthorized/revoked; 403 forbidden role or foreign agent; 404 missing resource; 409 stale version/idempotency conflict/cancelled/lease conflict; 413 body too large; 415 wrong content type; 422 validation. Tasks: pending/running/blocked/done/deferred; done requires progress 100 and vice versa. Dates ISO-8601 with timezone. Quota windows 5h/daily/weekly/monthly/custom, capacity positive, used nonnegative; stale readings rejected and shown as stale with remaining=null. No automatic resets or live polling.

CLI: `python -m agentkit` (serve), `python -m agentkit migrate --db path`, `backup --db path --out file`, `restore --backup file --db path`, `export --db path --out file`, `version`. Backups use SQLite backup API and restore verifies integrity.

MCP tool names remain list_agents, list_tasks, list_memory (agent_id required), list_quotas, list_events; stdio is read-only and local-only.
