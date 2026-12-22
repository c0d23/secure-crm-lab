import asyncio
import tempfile
import unittest
from pathlib import Path
import httpx
from app.lab import create_app
PASSWORD = "test-fixture-only-2026"
class LabTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        asyncio.get_running_loop().slow_callback_duration=2.0
        self.app=create_app(str(Path(self.tmp.name)/"test.db"), PASSWORD, 900)
        self.client=httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app),base_url="http://test")
    async def asyncTearDown(self):
        await self.client.aclose()
        self.tmp.cleanup()
    async def login(self, username):
        r=await self.client.post("/login",json={"username":username,"password":PASSWORD})
        self.assertEqual(r.status_code,200)
        return {"Authorization":"Bearer "+r.json()["access_token"]}
    async def test_unauthenticated_denied(self):
        self.assertEqual((await self.client.get("/leads")).status_code,401)
    async def test_wrong_password_denied(self):
        self.assertEqual((await self.client.post("/login",json={"username":"alice","password":"wrong"})).status_code,401)
    async def test_seller_reads_only_owned(self):
        h=await self.login("alice")
        r=await self.client.get("/leads",headers=h)
        self.assertEqual([x["id"] for x in r.json()],[1])
    async def test_manager_reads_own_org(self):
        h=await self.login("maria")
        self.assertEqual([x["id"] for x in (await self.client.get("/leads",headers=h)).json()],[1,2])
    async def test_seller_peer_denied(self):
        h=await self.login("alice")
        self.assertEqual((await self.client.get("/leads/2",headers=h)).status_code,404)
    async def test_cross_org_denied_even_admin(self):
        h=await self.login("admin-a")
        self.assertEqual((await self.client.get("/leads/3",headers=h)).status_code,404)
        self.assertEqual((await self.client.patch("/leads/3",headers=h,json={"stage":"qualified"})).status_code,404)
    async def test_owner_can_update_stage(self):
        h=await self.login("alice")
        r=await self.client.patch("/leads/1",headers=h,json={"stage":"qualified"})
        self.assertEqual(r.status_code,200)
        self.assertEqual((await self.client.get("/leads/1",headers=h)).json()["stage"],"qualified")
    async def test_peer_write_denied_and_unchanged(self):
        h=await self.login("alice")
        self.assertEqual((await self.client.patch("/leads/2",headers=h,json={"stage":"qualified"})).status_code,404)
        manager=await self.login("maria")
        self.assertEqual((await self.client.get("/leads/2",headers=manager)).json()["stage"],"new")
    async def test_role_spoof_rejected(self):
        h=await self.login("alice")
        self.assertEqual((await self.client.patch("/leads/1",headers=h,json={"stage":"qualified","role":"admin"})).status_code,422)
    async def test_invalid_stage_rejected(self):
        h=await self.login("alice")
        self.assertEqual((await self.client.patch("/leads/1",headers=h,json={"stage":"anything"})).status_code,422)
    async def test_invalid_transition_rejected(self):
        h=await self.login("alice")
        self.assertEqual((await self.client.patch("/leads/1",headers=h,json={"stage":"closed"})).status_code,409)
    async def test_logout_revokes_session(self):
        h=await self.login("alice")
        self.assertEqual((await self.client.post("/logout",headers=h)).status_code,200)
        self.assertEqual((await self.client.get("/leads",headers=h)).status_code,401)
    async def test_expired_session_denied(self):
        app=create_app(str(Path(self.tmp.name)/"expire.db"), PASSWORD, 0)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://test") as c:
            r=await c.post("/login",json={"username":"alice","password":PASSWORD})
            h={"Authorization":"Bearer "+r.json()["access_token"]}
            self.assertEqual((await c.get("/leads",headers=h)).status_code,401)
    async def test_seller_audit_forbidden(self):
        h=await self.login("alice")
        self.assertEqual((await self.client.get("/audit",headers=h)).status_code,403)
    async def test_audit_scoped_and_redacted(self):
        a=await self.login("alice")
        b=await self.login("bruno")
        await self.client.get("/leads/2",headers=a)
        await self.client.get("/leads/1",headers=b)
        admin=await self.login("admin-a")
        r=await self.client.get("/audit",headers=admin)
        self.assertEqual(r.status_code,200)
        rows=r.json()
        self.assertTrue(any(x["event"]=="lead.read.denied" for x in rows))
        self.assertTrue(all(x["org_id"]=="org-a" for x in rows))
        self.assertNotIn(PASSWORD,r.text)
        self.assertNotIn(a["Authorization"].split()[1],r.text)
    async def test_invalid_token_denied(self):
        self.assertEqual((await self.client.get("/leads",headers={"Authorization":"Bearer bogus"})).status_code,401)
    async def test_out_of_range_id_rejected(self):
        h=await self.login("alice")
        r=await self.client.get("/leads/99999999999999999999999999",headers=h)
        self.assertEqual(r.status_code,422)
    async def test_credentials_never_stored_as_plaintext(self):
        import sqlite3
        h=await self.login("alice")
        db=sqlite3.connect(str(Path(self.tmp.name)/"test.db"))
        try:
            stored_password=db.execute("SELECT password_hash FROM users WHERE username='alice'").fetchone()[0]
            stored_token=db.execute("SELECT token_hash FROM sessions").fetchone()[0]
        finally:
            db.close()
        self.assertNotIn(PASSWORD,stored_password)
        self.assertNotEqual(h["Authorization"].split()[1],stored_token)
    async def test_manager_cross_org_write_denied(self):
        h=await self.login("maria")
        self.assertEqual((await self.client.patch("/leads/3",headers=h,json={"stage":"qualified"})).status_code,404)
    async def test_local_dashboard_is_self_contained(self):
        r=await self.client.get("/")
        self.assertEqual(r.status_code,200)
        self.assertIn("text/html",r.headers["content-type"])
        self.assertIn("Secure CRM Lab",r.text)
        self.assertNotIn("https://",r.text)
