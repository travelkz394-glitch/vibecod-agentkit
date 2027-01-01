"""Create a separate synthetic database; never touches the production DB."""
from datetime import datetime, timezone
from pathlib import Path
from agentkit.store import Store
path = Path("data/demo.db")
if path.exists():
    raise SystemExit("Demo DB already exists; refusing to overwrite.")
s=Store(path)
for id,name,status in [("review-demo","Review agent (demo)","idle"),("docs-demo","Documentation agent (demo)","working")]:
    s.agent({"id":id,"name":name,"status":status})
t=s.task({"title":"Review API documentation","description":"Synthetic demo task","agent_id":"docs-demo"})
s.update_task(t["id"],{"expected_version":1,"status":"running","progress":40})
s.memory({"agent_id":"docs-demo","topic":"Demo note","content":"Synthetic: document API endpoints before release."})
s.quota({"agent_id":"docs-demo","window":"5h","used":35,"capacity":100,"source":"SYNTHETIC DEMO — not provider data","observed_at":datetime.now(timezone.utc).isoformat(timespec="microseconds"),"reset_at":None})
print(f"Created {path}. Set AGENTKIT_DB={path} before launching API or MCP.")
