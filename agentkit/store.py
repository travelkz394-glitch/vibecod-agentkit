"""SQLite persistence with schema migrations, audit events and backups."""
import json
import os
from contextlib import closing
import secrets
import sqlite3
import hashlib
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCHEMA_VERSION = 3

def now():
    return datetime.now(timezone.utc).isoformat()

SCHEMA = """
CREATE TABLE IF NOT EXISTS agents (
 id TEXT PRIMARY KEY, name TEXT NOT NULL, status TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS tasks (
 id INTEGER PRIMARY KEY, title TEXT NOT NULL, description TEXT NOT NULL,
 agent_id TEXT REFERENCES agents(id), status TEXT NOT NULL, progress INTEGER NOT NULL CHECK(progress BETWEEN 0 AND 100),
 version INTEGER NOT NULL DEFAULT 1, updated_at TEXT NOT NULL,
 lease_owner TEXT, lease_until TEXT, cancel_requested INTEGER NOT NULL DEFAULT 0, idempotency_key TEXT);
CREATE TABLE IF NOT EXISTS memory (
 id INTEGER PRIMARY KEY, agent_id TEXT NOT NULL REFERENCES agents(id),
 topic TEXT NOT NULL, content TEXT NOT NULL, created_at TEXT NOT NULL, expires_at TEXT);
CREATE TABLE IF NOT EXISTS quotas (
 agent_id TEXT NOT NULL REFERENCES agents(id), window TEXT NOT NULL,
 used INTEGER NOT NULL, capacity INTEGER NOT NULL, source TEXT NOT NULL,
 observed_at TEXT NOT NULL, reset_at TEXT, PRIMARY KEY(agent_id,window));
CREATE TABLE IF NOT EXISTS events (
 id INTEGER PRIMARY KEY, kind TEXT NOT NULL, entity TEXT NOT NULL, created_at TEXT NOT NULL, agent_id TEXT);
CREATE TABLE IF NOT EXISTS api_tokens (
 id TEXT PRIMARY KEY, name TEXT NOT NULL, role TEXT NOT NULL, agent_id TEXT,
 token_hash TEXT NOT NULL UNIQUE, revoked_at TEXT, created_at TEXT NOT NULL, last_used_at TEXT);
CREATE TABLE IF NOT EXISTS schema_migrations (
 version INTEGER PRIMARY KEY, name TEXT NOT NULL, applied_at TEXT NOT NULL);
"""

MIGRATIONS = [
    (1, "0.1 base schema"),
    (2, "scoped API tokens, audit agent_id, task leases/cancel/idempotency, memory expiry"),
    (3, "schema migration journal and indexes"),
]

class Conflict(Exception): pass
class Missing(Exception): pass
class Forbidden(Exception): pass

class Store:
    def __init__(self, path=None):
        self.path = Path(path or os.getenv("AGENTKIT_DB", "data/agentkit.db")).expanduser().resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd = os.open(self.path, os.O_CREAT | os.O_RDWR, 0o600)
        os.close(fd)
        with self.connect() as db:
            try:
                db.execute("PRAGMA journal_mode=WAL")
            except sqlite3.DatabaseError:
                pass
            db.executescript(SCHEMA)
            self._apply_migrations(db)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA busy_timeout=10000")
        try:
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def _columns(db, table):
        return {r["name"] for r in db.execute(f"PRAGMA table_info({table})")}

    def _apply_migrations(self, db):
        db.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY, name TEXT NOT NULL, applied_at TEXT NOT NULL)")
        applied = {r["version"] for r in db.execute("SELECT version FROM schema_migrations")}
        for version, name in MIGRATIONS:
            if version == 2 and version not in applied:
                task_cols = self._columns(db, "tasks")
                for col, ddl in (("lease_owner", "TEXT"), ("lease_until", "TEXT"),
                                 ("cancel_requested", "INTEGER NOT NULL DEFAULT 0"), ("idempotency_key", "TEXT")):
                    if col not in task_cols:
                        db.execute(f"ALTER TABLE tasks ADD COLUMN {col} {ddl}")
                if "expires_at" not in self._columns(db, "memory"):
                    db.execute("ALTER TABLE memory ADD COLUMN expires_at TEXT")
                if "agent_id" not in self._columns(db, "events"):
                    db.execute("ALTER TABLE events ADD COLUMN agent_id TEXT")
                db.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_tasks_idempotency ON tasks(idempotency_key) WHERE idempotency_key IS NOT NULL")
                db.execute("CREATE TABLE IF NOT EXISTS api_tokens (id TEXT PRIMARY KEY, name TEXT NOT NULL, role TEXT NOT NULL, agent_id TEXT, token_hash TEXT NOT NULL UNIQUE, revoked_at TEXT, created_at TEXT NOT NULL, last_used_at TEXT)")
            if version == 3 and version not in applied:
                db.execute("CREATE INDEX IF NOT EXISTS idx_events_agent ON events(agent_id)")
                db.execute("CREATE INDEX IF NOT EXISTS idx_memory_expires ON memory(expires_at)")
            if version not in applied:
                db.execute("INSERT INTO schema_migrations(version,name,applied_at) VALUES(?,?,?)", (version, name, now()))

    def schema_version(self):
        with self.connect() as db:
            row = db.execute("SELECT MAX(version) AS v FROM schema_migrations").fetchone()
            return int(row["v"] or 0)

    @staticmethod
    def event(db, kind, entity, agent_id=None):
        db.execute("INSERT INTO events(kind,entity,created_at,agent_id) VALUES(?,?,?,?)", (kind, str(entity), now(), agent_id))

    def list(self, table, limit=100, agent_id=None, offset=0, query=None):
        if table not in {"agents","tasks","memory","quotas","events"}:
            raise ValueError("Invalid table")
        order = {"agents":"id","tasks":"id DESC","memory":"id DESC","quotas":"agent_id,window","events":"id DESC"}[table]
        sql = f"SELECT * FROM {table}"
        params = []
        where = []
        if agent_id is not None:
            if table not in {"tasks","memory","quotas","events"}:
                raise ValueError("Invalid filter")
            if table == "events":
                where.append("agent_id=?")
            else:
                where.append("agent_id=?")
            params.append(agent_id)
        if table == "memory" and query:
            where.append("(topic LIKE ? OR content LIKE ?)")
            like = f"%{query}%"
            params.extend([like, like])
        if where:
            sql += " WHERE " + " AND ".join(where)
        with self.connect() as db:
            if table == "memory":
                db.execute("DELETE FROM memory WHERE expires_at IS NOT NULL AND expires_at <= ?", (now(),))
            rows = [dict(r) for r in db.execute(sql + f" ORDER BY {order} LIMIT ? OFFSET ?", (*params, min(max(limit, 1), 200), max(offset, 0)))]
            if table == "memory":
                for row in rows:
                    row["untrusted"] = True
            if table == "quotas":
                for row in rows:
                    row.update(self._quota_state(row))
            return rows

    @staticmethod
    def _quota_state(row):
        try:
            observed = datetime.fromisoformat(row["observed_at"])
            if observed.tzinfo is None:
                observed = observed.replace(tzinfo=timezone.utc)
            fresh = observed > datetime.now(timezone.utc) - timedelta(minutes=30)
            reset_passed = bool(row.get("reset_at") and datetime.fromisoformat(row["reset_at"]) <= datetime.now(timezone.utc))
        except Exception:
            fresh = False
            reset_passed = False
        state = "stale" if (not fresh or reset_passed) else "observed"
        remaining = max(0, row["capacity"] - row["used"]) if fresh and not reset_passed else None
        return {"fresh": fresh and not reset_passed, "stale": not fresh, "reset_passed": reset_passed,
                "state": state, "remaining": remaining}

    def get_task(self, task_id):
        with self.connect() as db:
            row = db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
            if row is None:
                raise Missing("Task not found")
            return dict(row)

    def get_memory(self, memory_id):
        with self.connect() as db:
            row = db.execute("SELECT * FROM memory WHERE id=?", (memory_id,)).fetchone()
            if row is None:
                raise Missing("Memory not found")
            return dict(row)

    def agent(self, data):
        with self.connect() as db:
            db.execute("INSERT INTO agents VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name,status=excluded.status,updated_at=excluded.updated_at",
                       (data["id"], data["name"], data["status"], now()))
            self.event(db, "agent.updated", data["id"], data["id"])
            return dict(db.execute("SELECT * FROM agents WHERE id=?", (data["id"],)).fetchone())

    @staticmethod
    def check_agent(db, agent_id):
        if agent_id is not None and db.execute("SELECT 1 FROM agents WHERE id=?", (agent_id,)).fetchone() is None:
            raise Missing("Agent not found")

    def task(self, data):
        return self.create_task(data, None)[0]

    def create_task(self, data, idempotency_key=None):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if idempotency_key:
                old = db.execute("SELECT * FROM tasks WHERE idempotency_key=?", (idempotency_key,)).fetchone()
                if old is not None:
                    if (old["title"], old["description"], old["agent_id"]) != (data["title"], data["description"], data["agent_id"]):
                        raise Conflict("Idempotency key reused with different task data")
                    return dict(old), False
            self.check_agent(db, data["agent_id"])
            cur = db.execute("INSERT INTO tasks(title,description,agent_id,status,progress,updated_at,idempotency_key) VALUES(?,?,?,?,?,?,?)",
                             (data["title"], data["description"], data["agent_id"], "pending", 0, now(), idempotency_key))
            self.event(db, "task.created", cur.lastrowid, data["agent_id"])
            return dict(db.execute("SELECT * FROM tasks WHERE id=?", (cur.lastrowid,)).fetchone()), True

    def update_task(self, task_id, data, allow_cancelled=False):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            old = db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
            if old is None: raise Missing("Task not found")
            if old["version"] != data["expected_version"]: raise Conflict("Task changed; reload before editing")
            if old["cancel_requested"] and not allow_cancelled:
                raise Conflict("Task cancelled; lease/agent updates are blocked")
            merged = dict(old)
            merged.update({k: v for k, v in data.items() if k != "expected_version"})
            if (merged["status"] == "done") != (merged["progress"] == 100):
                raise Conflict("Done status and 100% progress must agree")
            self.check_agent(db, merged["agent_id"])
            db.execute("UPDATE tasks SET title=?,description=?,agent_id=?,status=?,progress=?,version=version+1,updated_at=? WHERE id=?",
                       (merged["title"], merged["description"], merged["agent_id"], merged["status"], merged["progress"], now(), task_id))
            self.event(db, "task.updated", task_id, merged["agent_id"])
            return dict(db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone())

    def lease_task(self, task_id, expected_version, agent_id, ttl_seconds=300):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            old = db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
            if old is None: raise Missing("Task not found")
            if old["version"] != expected_version: raise Conflict("Task changed; reload before editing")
            if old["status"] in ("done", "cancelled") or old["cancel_requested"]:
                raise Conflict("Task is closed or cancelled")
            self.check_agent(db, agent_id)
            until = (datetime.now(timezone.utc) + timedelta(seconds=ttl_seconds)).isoformat()
            if old["lease_until"] and old["lease_owner"] and old["lease_owner"] != agent_id:
                try:
                    active = datetime.fromisoformat(old["lease_until"]) > datetime.now(timezone.utc)
                except Exception:
                    active = False
                if active:
                    raise Conflict("Task is already leased by another agent")
            db.execute("UPDATE tasks SET lease_owner=?,lease_until=?,version=version+1,updated_at=? WHERE id=?",
                       (agent_id, until, now(), task_id))
            self.event(db, "task.leased", task_id, agent_id)
            return dict(db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone())

    def heartbeat_task(self, task_id, lease_owner, ttl_seconds=300, expected_version=None):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            old = db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
            if old is None: raise Missing("Task not found")
            if old["cancel_requested"]:
                raise Conflict("Task cancelled")
            if old["lease_owner"] != lease_owner:
                raise Conflict("Lease owner does not match")
            if expected_version is not None and old["version"] != expected_version:
                raise Conflict("Task changed; reload before heartbeat")
            until = (datetime.now(timezone.utc) + timedelta(seconds=ttl_seconds)).isoformat()
            db.execute("UPDATE tasks SET lease_until=?,updated_at=? WHERE id=?", (until, now(), task_id))
            self.event(db, "task.heartbeat", task_id, lease_owner)
            return dict(db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone())

    def cancel_task(self, task_id, expected_version, reason=None, actor_agent=None):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            old = db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
            if old is None: raise Missing("Task not found")
            if old["version"] != expected_version: raise Conflict("Task changed; reload before editing")
            db.execute("UPDATE tasks SET cancel_requested=1,lease_owner=NULL,lease_until=NULL,version=version+1,updated_at=? WHERE id=?",
                       (now(), task_id))
            self.event(db, "task.cancelled", task_id, old["agent_id"] or actor_agent)
            return dict(db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone())

    def memory(self, data, ttl_days=None):
        with self.connect() as db:
            self.check_agent(db, data["agent_id"])
            expires = None
            if ttl_days and ttl_days > 0:
                expires = (datetime.now(timezone.utc) + timedelta(days=ttl_days)).isoformat()
            cur = db.execute("INSERT INTO memory(agent_id,topic,content,created_at,expires_at) VALUES(?,?,?,?,?)",
                             (data["agent_id"], data["topic"], data["content"], now(), expires))
            self.event(db, "memory.created", cur.lastrowid, data["agent_id"])
            return dict(db.execute("SELECT * FROM memory WHERE id=?", (cur.lastrowid,)).fetchone())

    def delete_memory(self, memory_id):
        with self.connect() as db:
            row = db.execute("SELECT agent_id FROM memory WHERE id=?", (memory_id,)).fetchone()
            if row is None or db.execute("DELETE FROM memory WHERE id=?", (memory_id,)).rowcount != 1:
                raise Missing("Memory not found")
            self.event(db, "memory.deleted", memory_id, row["agent_id"])

    def quota(self, data):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self.check_agent(db, data["agent_id"])
            old = db.execute("SELECT observed_at FROM quotas WHERE agent_id=? AND window=?", (data["agent_id"], data["window"])).fetchone()
            if old and old["observed_at"] >= data["observed_at"]:
                raise Conflict("Observation is not newer")
            db.execute("INSERT INTO quotas VALUES(?,?,?,?,?,?,?) ON CONFLICT(agent_id,window) DO UPDATE SET used=excluded.used,capacity=excluded.capacity,source=excluded.source,observed_at=excluded.observed_at,reset_at=excluded.reset_at",
                       tuple(data[k] for k in ("agent_id", "window", "used", "capacity", "source", "observed_at", "reset_at")))
            self.event(db, "quota.observed", data["agent_id"], data["agent_id"])
            row = dict(db.execute("SELECT * FROM quotas WHERE agent_id=? AND window=?", (data["agent_id"], data["window"])).fetchone())
            row.update(self._quota_state(row))
            return row

    def create_token(self, name, role, agent_id=None):
        token = secrets.token_urlsafe(32)
        tid = secrets.token_hex(12)
        with self.connect() as db:
            if role == "agent":
                if not agent_id:
                    raise Missing("Agent required for agent token")
                self.check_agent(db, agent_id)
            db.execute("INSERT INTO api_tokens(id,name,role,agent_id,token_hash,created_at) VALUES(?,?,?,?,?,?)",
                       (tid, name, role, agent_id, hashlib.sha256(token.encode()).hexdigest(), now()))
            self.event(db, "token.created", tid, agent_id)
        return {"id": tid, "name": name, "role": role, "agent_id": agent_id, "token": token, "created_at": now()}

    def find_token(self, token):
        if not token:
            return None
        h = hashlib.sha256(token.encode()).hexdigest()
        with self.connect() as db:
            row = db.execute("SELECT * FROM api_tokens WHERE token_hash=? AND revoked_at IS NULL", (h,)).fetchone()
            if row is None:
                return None
            db.execute("UPDATE api_tokens SET last_used_at=? WHERE id=?", (now(), row["id"]))
            return dict(row)

    def list_tokens(self):
        with self.connect() as db:
            return [dict(r) for r in db.execute("SELECT id,name,role,agent_id,revoked_at,created_at,last_used_at FROM api_tokens ORDER BY created_at DESC")]

    def revoke_token(self, token_id):
        with self.connect() as db:
            row = db.execute("SELECT agent_id FROM api_tokens WHERE id=?", (token_id,)).fetchone()
            if row is None:
                raise Missing("Token not found")
            db.execute("UPDATE api_tokens SET revoked_at=? WHERE id=?", (now(), token_id))
            self.event(db, "token.revoked", token_id, row["agent_id"])

    def export_json(self):
        tables = {}
        with self.connect() as db:
            for table in ("agents", "tasks", "memory", "quotas", "events", "api_tokens", "schema_migrations"):
                rows = []
                for row in db.execute(f"SELECT * FROM {table}"):
                    d = dict(row)
                    if table == "api_tokens":
                        d.pop("token_hash", None)
                    rows.append(d)
                tables[table] = rows
        return {"version": SCHEMA_VERSION, "exported_at": now(), "tables": tables}


def backup_database(source, destination):
    source = Path(source).expanduser().resolve()
    destination = Path(destination).expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError("Database not found")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(source)) as src, closing(sqlite3.connect(destination)) as dst:
        src.backup(dst)
    return destination


def restore_database(backup, destination):
    backup = Path(backup).expanduser().resolve()
    destination = Path(destination).expanduser().resolve()
    if not backup.is_file():
        raise FileNotFoundError("Backup not found")
    try:
        with closing(sqlite3.connect(backup)) as check:
            if check.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("Backup integrity check failed")
    except sqlite3.DatabaseError as exc:
        raise ValueError("Backup is not a valid SQLite database") from exc
    destination.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(backup)) as src, closing(sqlite3.connect(destination)) as dst:
        src.backup(dst)
    return destination


def export_json_file(db_path, destination):
    data = Store(db_path).export_json()
    destination = Path(destination).expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    return destination
