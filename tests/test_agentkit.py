import asyncio
import os
import sys
import tempfile
import unittest
from pathlib import Path
from fastapi.testclient import TestClient
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from agentkit.api import create_app
from agentkit.store import Store

class API(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name)/"test.db"
        self.client = TestClient(create_app(self.path,"a"*32))
        self.h = {"Authorization":"Bearer "+"a"*32}
    def tearDown(self):
        self.client.close()
        self.tmp.cleanup()
    def get(self,path): return self.client.get("/api/"+path,headers=self.h)
    def post(self,path,data): return self.client.post("/api/"+path,json=data,headers=self.h)
    def agent(self,id="codex"):
        r=self.post("agents",{"id":id,"name":id});self.assertEqual(r.status_code,200,r.text);return r.json()
    def task(self):
        self.agent()
        r=self.post("tasks",{"title":"Review","agent_id":"codex"});self.assertEqual(r.status_code,201,r.text);return r.json()
    def patch(self,id,data): return self.client.patch("/api/tasks/"+str(id),json=data,headers=self.h)
    def test_auth(self):
        for route in ("agents","memory","tasks","quotas","events","openapi.json"):
            self.assertEqual(self.client.get("/api/"+route).status_code,401)
        self.assertEqual(self.client.get("/api/agents",headers={"Authorization":"Bearer wrong"}).status_code,401)
        self.assertEqual(self.client.post("/api/agents",json={"id":"a","name":"a"}).status_code,401)
    def test_no_weak_token(self):
        with self.assertRaises(RuntimeError): create_app(self.path,"weak")
    def test_agents_persist(self):
        self.agent();self.assertEqual(Store(self.path).list("agents")[0]["id"],"codex")
        self.assertEqual(self.get("events").json()[0]["kind"],"agent.updated")
    def test_task_optimistic_lock(self):
        t=self.task();r=self.patch(t["id"],{"expected_version":1,"status":"running","progress":30})
        self.assertEqual(r.status_code,200,r.text);self.assertEqual(r.json()["version"],2)
        self.assertEqual(self.patch(t["id"],{"expected_version":1,"progress":50}).status_code,409)
        self.assertEqual(self.get("tasks").json()[0]["progress"],30)
    def test_done_consistency(self):
        t=self.task();self.assertEqual(self.patch(t["id"],{"expected_version":1,"status":"done"}).status_code,409)
        self.assertEqual(self.patch(t["id"],{"expected_version":1,"status":"done","progress":100}).status_code,200)
    def test_task_invalid(self):
        t=self.task()
        for patch in ({"expected_version":1,"progress":101},{"expected_version":1,"title":None},{"expected_version":1},{"expected_version":1,"version":10}):
            self.assertEqual(self.patch(t["id"],patch).status_code,422)
        self.assertEqual(self.patch(999,{"expected_version":1,"progress":10}).status_code,404)
    def test_missing_agent(self):
        self.assertEqual(self.post("tasks",{"title":"a","agent_id":"no"}).status_code,404)
        self.assertEqual(self.post("memory",{"agent_id":"no","topic":"a","content":"b"}).status_code,404)
    def test_memory_isolation_and_delete(self):
        self.agent("a");self.agent("b")
        r=self.post("memory",{"agent_id":"a","topic":"test","content":"<script>alert(1)</script>"});self.assertEqual(r.status_code,201,r.text)
        self.assertEqual(self.get("memory?agent_id=b").json(),[])
        self.assertEqual(self.get("memory?agent_id=a").json()[0]["content"],"<script>alert(1)</script>")
        self.assertEqual(self.client.delete("/api/memory/"+str(r.json()["id"]),headers=self.h).status_code,204)
        self.assertEqual(self.get("memory").json(),[])
    def test_quota_snapshots(self):
        self.agent();self.assertEqual(self.get("quotas").json(),[])
        q={"agent_id":"codex","window":"5h","used":30,"capacity":100,"source":"manual","observed_at":"2026-12-31T12:00:00Z"}
        self.assertEqual(self.post("quotas",q).status_code,200)
        self.assertEqual(self.post("quotas",q).status_code,409)
        q["observed_at"]="2026-12-31T13:00:00Z";q["used"]=40
        self.assertEqual(self.post("quotas",q).status_code,200)
        self.assertEqual(self.get("quotas").json()[0]["used"],40)
        self.assertEqual(self.post("quotas",{**q,"capacity":0}).status_code,422)
        self.assertEqual(self.post("quotas",{**q,"observed_at":"2026-12-31T13:00:00"}).status_code,422)
    def test_sql_injection_remains_data(self):
        self.agent()
        self.assertEqual(self.post("tasks",{"title":"x'); DROP TABLE agents; --"}).status_code,201)
        self.assertEqual(len(self.get("agents").json()),1)
    def test_limits_and_host(self):
        self.assertEqual(self.get("agents?limit=201").status_code,422)
        self.assertEqual(self.client.get("/",headers={"Host":"attacker.example"}).status_code,400)
        self.assertEqual(self.client.post("/api/agents",content="x"*100000,headers={**self.h,"Content-Type":"application/json"}).status_code,413)
        self.assertEqual(self.client.post("/api/agents",data={"id":"a"},headers=self.h).status_code,415)
    def test_static(self):
        self.assertEqual(self.client.get("/").status_code,200)
        self.assertIn("frame-ancestors 'none'",self.client.get("/").headers["Content-Security-Policy"])
        self.assertIn("textContent",self.client.get("/app.js").text)
        self.assertEqual(self.client.get("/style.css").status_code,200)
    def test_pagination(self):
        for i in range(3): self.agent(str(i))
        self.assertEqual(self.get("agents?limit=1&offset=1").json()[0]["id"],"1")
    def test_mcp_stdio(self):
        self.agent()
        async def check():
            params=StdioServerParameters(command=sys.executable,args=["-m","agentkit.mcp_server"],env={**os.environ,"AGENTKIT_DB":str(self.path)})
            async with stdio_client(params) as (read,write):
                async with ClientSession(read,write) as session:
                    await session.initialize()
                    tools=(await session.list_tools()).tools
                    self.assertEqual({t.name for t in tools},{"list_agents","list_tasks","list_memory","list_quotas","list_events"})
                    result=await session.call_tool("list_agents",{})
                    self.assertFalse(result.isError)
                    self.assertIn("codex",str(result))
        asyncio.run(asyncio.wait_for(check(),timeout=60))
if __name__=="__main__": unittest.main()
