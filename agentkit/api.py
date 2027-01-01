import hmac
import os
from pathlib import Path
from fastapi import FastAPI, Depends, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.middleware.trustedhost import TrustedHostMiddleware
from .models import Agent, Task, TaskPatch, TaskLease, TaskHeartbeat, TaskCancel, Memory, Quota, TokenCreate, Ident
from .store import Store, Missing, Conflict
from .adapters import CAPABILITIES

STATIC = Path(__file__).parent / "static"
MAX_BODY = 96 * 1024
VERSION = "0.2.2"

def create_app(db_path=None, token=None, memory_ttl_days=None):
    key = token if token is not None else os.getenv("AGENTKIT_TOKEN", "")
    if len(key) < 32 or not key.isascii() or key.startswith("REPLACE_"):
        raise RuntimeError("Set AGENTKIT_TOKEN to a random ASCII secret (32+ characters)")
    store = Store(db_path)
    if memory_ttl_days is None:
        try:
            memory_ttl_days = int(os.getenv("AGENTKIT_MEMORY_TTL_DAYS", "0"))
        except ValueError:
            memory_ttl_days = 0
    app = FastAPI(title="VibeCod AgentKit", version=VERSION, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.store = store
    hosts = os.getenv("AGENTKIT_ALLOWED_HOSTS", "localhost,127.0.0.1,testserver").split(",")
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts)
    bearer = HTTPBearer(auto_error=False)

    def auth(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
        if credentials is None:
            raise HTTPException(401, "Authentication required", headers={"WWW-Authenticate": "Bearer"})
        supplied = credentials.credentials
        if hmac.compare_digest(supplied.encode(), key.encode()):
            return {"id": "master", "role": "operator", "agent_id": None, "name": "master"}
        row = store.find_token(supplied)
        if row is None:
            raise HTTPException(401, "Authentication required", headers={"WWW-Authenticate": "Bearer"})
        return {"id": row["id"], "role": row["role"], "agent_id": row["agent_id"], "name": row["name"]}

    def need(p, *roles):
        if p["role"] not in roles:
            raise HTTPException(403, "Insufficient role")

    def own_or_operator(p, agent_id):
        if p["role"] == "agent" and p["agent_id"] != agent_id:
            raise HTTPException(403, "Foreign agent data is forbidden")

    @app.middleware("http")
    async def guard(request: Request, call_next):
        if request.method in {"POST", "PATCH", "PUT"}:
            if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
                return JSONResponse({"detail": "JSON required"}, 415)
            total = bytearray()
            async for chunk in request.stream():
                total.extend(chunk)
                if len(total) > MAX_BODY:
                    return JSONResponse({"detail": "Request too large"}, 413)
            request._body = bytes(total)
        res = await call_next(request)
        res.headers["Cache-Control"] = "no-store"
        res.headers["X-Content-Type-Options"] = "nosniff"
        res.headers["Referrer-Policy"] = "no-referrer"
        res.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        return res

    @app.exception_handler(Missing)
    async def missing(request, exc): return JSONResponse({"detail": str(exc)}, 404)

    @app.exception_handler(Conflict)
    async def conflict(request, exc): return JSONResponse({"detail": str(exc)}, 409)

    @app.get("/", include_in_schema=False)
    def home(): return FileResponse(STATIC / "index.html")

    @app.get("/app.js", include_in_schema=False)
    def js(): return FileResponse(STATIC / "app.js", media_type="text/javascript")

    @app.get("/style.css", include_in_schema=False)
    def css(): return FileResponse(STATIC / "style.css", media_type="text/css")

    @app.get("/health")
    def health(): return {"status": "ok", "version": VERSION}

    @app.get("/api/openapi.json")
    def schema(p: dict = Depends(auth)):
        need(p, "operator", "readonly")
        return app.openapi()

    @app.get("/api/adapters")
    def adapters(p: dict = Depends(auth)):
        return {"data": CAPABILITIES, "live_calls": False, "scraping_allowed": False}

    @app.get("/api/export")
    def export(p: dict = Depends(auth)):
        need(p, "operator")
        return store.export_json()

    @app.get("/api/tokens")
    def list_tokens(p: dict = Depends(auth)):
        need(p, "operator")
        return store.list_tokens()

    @app.post("/api/tokens", status_code=201)
    def create_token(data: TokenCreate, p: dict = Depends(auth)):
        need(p, "operator")
        return store.create_token(data.name, data.role, data.agent_id)

    @app.delete("/api/tokens/{token_id}", status_code=204)
    def revoke_token(token_id: str, p: dict = Depends(auth)):
        need(p, "operator")
        store.revoke_token(token_id)
        return Response(status_code=204)

    @app.get("/api/{collection}")
    def listing(collection: str, limit: int = Query(100, ge=1, le=200), offset: int = Query(0, ge=0),
                agent_id: Ident | None = None, q: str | None = Query(None, max_length=100),
                p: dict = Depends(auth)):
        if collection not in {"agents", "tasks", "memory", "quotas", "events"}:
            raise HTTPException(404, "Unknown collection")
        if q is not None and collection != "memory":
            raise HTTPException(422, "Search is only supported for memory")
        if p["role"] == "agent":
            if collection == "agents":
                own = [r for r in store.list("agents", 200) if r["id"] == p["agent_id"]]
                return own
            if collection == "events":
                return store.list("events", limit, p["agent_id"], offset)
            if agent_id is not None and agent_id != p["agent_id"]:
                raise HTTPException(403, "Foreign agent data is forbidden")
            return store.list(collection, limit, p["agent_id"], offset, q if collection == "memory" else None)
        if agent_id is not None and collection not in {"tasks", "memory", "quotas"}:
            raise HTTPException(422, "Agent filter not supported")
        return store.list(collection, limit, agent_id, offset, q if collection == "memory" else None)

    @app.post("/api/agents")
    def agent(data: Agent, p: dict = Depends(auth)):
        need(p, "operator")
        return store.agent(data.model_dump())

    @app.post("/api/tasks", status_code=201)
    def task(data: Task, request: Request, response: Response, p: dict = Depends(auth)):
        need(p, "operator", "agent")
        payload = data.model_dump()
        if p["role"] == "agent":
            if payload["agent_id"] is None:
                payload["agent_id"] = p["agent_id"]
            own_or_operator(p, payload["agent_id"])
        idem = request.headers.get("Idempotency-Key")
        if idem is not None:
            if not (1 <= len(idem) <= 128):
                raise HTTPException(422, "Invalid Idempotency-Key")
        row, created = store.create_task(payload, idem)
        if not created:
            response.status_code = 200
        return row

    @app.patch("/api/tasks/{task_id}")
    def patch(task_id: int, data: TaskPatch, p: dict = Depends(auth)):
        need(p, "operator", "agent")
        current = store.get_task(task_id)
        own_or_operator(p, current["agent_id"])
        return store.update_task(task_id, data.model_dump(exclude_unset=True), allow_cancelled=(p["role"] == "operator"))

    @app.post("/api/tasks/{task_id}/lease")
    def lease(task_id: int, data: TaskLease, p: dict = Depends(auth)):
        need(p, "operator", "agent")
        current = store.get_task(task_id)
        own_or_operator(p, current["agent_id"])
        if p["role"] == "agent":
            own_or_operator(p, data.agent_id)
        return store.lease_task(task_id, data.expected_version, data.agent_id, data.ttl_seconds)

    @app.post("/api/tasks/{task_id}/heartbeat")
    def heartbeat(task_id: int, data: TaskHeartbeat, p: dict = Depends(auth)):
        need(p, "operator", "agent")
        current = store.get_task(task_id)
        own_or_operator(p, current["agent_id"])
        if p["role"] == "agent":
            own_or_operator(p, data.lease_owner)
        return store.heartbeat_task(task_id, data.lease_owner, data.ttl_seconds, data.expected_version)

    @app.post("/api/tasks/{task_id}/cancel")
    def cancel(task_id: int, data: TaskCancel, p: dict = Depends(auth)):
        need(p, "operator", "agent")
        current = store.get_task(task_id)
        own_or_operator(p, current["agent_id"])
        return store.cancel_task(task_id, data.expected_version, data.reason, p["agent_id"])

    @app.post("/api/memory", status_code=201)
    def memory(data: Memory, p: dict = Depends(auth)):
        need(p, "operator", "agent")
        payload = data.model_dump()
        if p["role"] == "agent":
            own_or_operator(p, payload["agent_id"])
        return store.memory(payload, ttl_days=memory_ttl_days)

    @app.delete("/api/memory/{memory_id}", status_code=204)
    def delete_memory(memory_id: int, p: dict = Depends(auth)):
        need(p, "operator", "agent")
        row = store.get_memory(memory_id)
        if p["role"] == "agent":
            own_or_operator(p, row["agent_id"])
        store.delete_memory(memory_id)
        return Response(status_code=204)

    @app.post("/api/quotas")
    def quota(data: Quota, p: dict = Depends(auth)):
        need(p, "operator", "agent")
        payload = data.record()
        if p["role"] == "agent":
            own_or_operator(p, payload["agent_id"])
        return store.quota(payload)

    return app
