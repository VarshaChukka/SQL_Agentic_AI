"""HTTP acceptance checks against only the temporary full-stack server and auth database."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
import secrets
import time
import unittest
from unittest.mock import patch

import asyncpg
import requests


class AccountCases:
    def client(self):
        client = requests.Session()
        client.headers.update({"X-Workspace-Request":"1","Origin":self.url})
        self.addCleanup(client.close)
        return client

    def api(self, client, path, data=None, *, status=200, method="post"):
        response = client.request(method,self.url+"/api/auth/"+path,json=data,timeout=12)
        self.assertEqual(response.status_code,status, f"{method} {path} returned {response.status_code}")
        return response.json()

    def fixture_sql(self, stmt, *args):
        async def execute():
            conn = await asyncpg.connect(host="127.0.0.1",port=self.port,user="fixture",database="fixture_accounts")
            try:
                return await conn.fetchval(stmt,*args)
            finally:
                await conn.close()
        with ThreadPoolExecutor(max_workers=1) as executor:
            return executor.submit(lambda: asyncio.run(execute())).result()

    def verification(self, client, challenge, destination, extra=None):
        for _ in range(100):
            if destination in self.mailbox:
                break
            time.sleep(.02)
        code = self.mailbox.pop(destination)
        self.assertFalse(code in str(challenge))
        return self.api(client,"verify",{"challenge":challenge["challenge"],"code":code,**(extra or {})})

    def register_member(self, client, destination):
        password = secrets.token_urlsafe(24)
        payload = {"name":"Fixture Member","identity":destination,"password":password,"confirmation":password}
        c = self.api(client,"register",payload)
        return password,self.verification(client,c,destination)

    def test_account_lifecycle(self):
        client = self.client()
        stranger = self.client()
        email = "member@example.com"
        self.assertEqual(stranger.get(self.url+"/api/query/schema").status_code,401)
        self.assertEqual(stranger.post(self.url+"/api/auth/guest",headers={"Origin":"https://invalid.example"}).status_code,403)
        guest = self.api(client,"guest")
        self.api(client,"sessions",method="get",status=403)
        password,user = self.register_member(client,email)
        self.assertNotEqual(user["session_id"],guest["session_id"])
        self.assertEqual(self.api(client,"me",method="get")["contacts"]["email"],email)
        self.api(client,"profile",{"name":"Updated Member"},method="patch")
        self.assertEqual(self.api(client,"me",method="get")["name"],"Updated Member")
        other_password,_ = self.register_member(stranger,"other@example.com")
        self.assertTrue(bool(other_password))
        self.api(stranger,"sessions/"+user["session_id"],method="delete")
        self.api(client,"me",method="get")
        self.api(client,"logout")
        self.api(client,"login",{"identity":email,"password":"incorrect"},status=401)
        self.api(client,"login",{"identity":email.upper(),"password":password,"remember":True})
        self.assertTrue(all(c.expires and c.has_nonstandard_attr("HttpOnly") for c in client.cookies))
        phone = "+14155552671"
        c = self.api(client,"identity",{"current":password,"identity":"+1 (415) 555-2671"})
        self.verification(client,c,phone)
        self.api(client,"logout")
        self.api(client,"login",{"identity":phone,"password":password})
        sid = self.api(client,"me",method="get")["session_id"]
        self.assertTrue(all(c.expires is None for c in client.cookies))
        old_refresh = client.cookies.get("sqlagent_refresh")
        self.fixture_sql("UPDATE account.sessions SET access_until=now() WHERE id=$1",sid)
        self.api(client,"me",method="get",status=401)
        self.api(client,"refresh")
        self.api(client,"me",method="get")
        replay = self.client()
        replay.cookies.set("sqlagent_refresh",old_refresh)
        self.api(replay,"refresh",status=401)
        self.api(client,"me",method="get",status=401)

        self.api(client,"login",{"identity":email,"password":password})
        alternate = self.client()
        self.api(alternate,"login",{"identity":email,"password":password})
        devices = self.api(client,"sessions",method="get")
        self.assertEqual(len(devices),2)
        self.api(client,"sessions/"+next(d["id"] for d in devices if not d["current"]),method="delete")
        self.api(alternate,"me",method="get",status=401)
        self.api(alternate,"login",{"identity":email,"password":password})
        self.api(client,"logout-all")
        self.api(alternate,"me",method="get",status=401)
        self.api(client,"login",{"identity":email,"password":password})
        self.expire_cooldown(email)
        reset = self.api(alternate,"forgot",{"identity":email})
        new = secrets.token_urlsafe(24)
        self.verification(alternate,reset,email,{"password":new,"confirmation":new})
        self.api(client,"me",method="get",status=401)
        self.api(client,"login",{"identity":email,"password":password},status=401)
        self.api(client,"login",{"identity":email,"password":new})
        self.api(client,"password",{"current":new,"password":password,"confirmation":password})
        self.api(client,"me",method="get",status=401)
        self.api(client,"login",{"identity":email,"password":password})
        self.expire_cooldown(phone)
        deletion = self.api(client,"delete",{"identity":phone,"confirmation":"DELETE"})
        self.verification(client,deletion,phone)
        self.api(client,"me",method="get",status=401)
        self.api(client,"login",{"identity":email,"password":password},status=401)

    def expire_cooldown(self, destination):
        from auth.store import digest
        self.fixture_sql("UPDATE account.buckets SET expires=now() WHERE key=$1",digest("delivery-cooldown",destination))

    def test_verification_limits(self):
        client = self.client()
        phone = "+442079460123"
        pw = secrets.token_urlsafe(24)
        payload = {"identity":phone,"password":pw,"confirmation":pw,"name":"Phone Member"}
        self.api(client,"register",{**payload,"password":"weak","confirmation":"weak"},status=422)
        c = self.api(client,"register",payload)
        self.api(client,"resend",c,status=429)
        self.expire_cooldown(phone)
        self.fixture_sql("UPDATE account.challenges SET sent_at=now()-interval '2 minutes' WHERE id=$1",c["challenge"])
        self.mailbox.pop(phone,None)
        self.api(client,"resend",c)
        self.verification(client,c,phone)
        self.api(client,"verify",{"challenge":c["challenge"],"code":"000000"},status=400)
        self.expire_cooldown(phone)
        duplicate = self.api(client,"register",payload)
        self.assertEqual(set(duplicate),set(c))
        self.assertNotIn(phone,self.mailbox)
        self.expire_cooldown(phone)
        recovery = self.api(client,"forgot",{"identity":phone})
        correct = self.mailbox.pop(phone)
        wrong = str((int(correct)+1)%1000000).zfill(6)
        for _ in range(5):
            self.api(client,"verify",{"challenge":recovery["challenge"],"code":wrong},status=400)
        self.api(client,"verify",{"challenge":recovery["challenge"],"code":correct},status=400)
        self.expire_cooldown(phone)
        expired = self.api(client,"forgot",{"identity":phone})
        self.fixture_sql("UPDATE account.challenges SET expires=now() WHERE id=$1",expired["challenge"])
        self.api(client,"verify",{"challenge":expired["challenge"],"code":self.mailbox.pop(phone)},status=400)
        for _ in range(10):
            self.api(client,"login",{"identity":"nobody@example.org","password":pw},status=401)
        self.api(client,"login",{"identity":"nobody@example.org","password":pw},status=429)

    def test_database_isolation(self):
        async def check():
            with self.assertRaises(asyncpg.InsufficientPrivilegeError):
                await asyncpg.connect(host="127.0.0.1",port=self.port,database="fixture_accounts",user="fixture_reader")
            from auth.store import verify_isolation
            admin = await asyncpg.connect(host="127.0.0.1",port=self.port,database="postgres",user="fixture")
            account = await asyncpg.connect(host="127.0.0.1",port=self.port,database="fixture_accounts",user="fixture_accounts")
            try:
                with self.assertRaises(RuntimeError):
                    await verify_isolation(admin,account)
                with self.assertRaises(RuntimeError):
                    await verify_isolation(account,account)
            finally:
                await account.close()
                await admin.close()
        asyncio.run(check())
        from agent.tools import get_indexes, get_schema
        for tool in (get_indexes,get_schema):
            output = asyncio.run_coroutine_threadsafe(tool.ainvoke({"table_name":"sessions"}),self.server_loop).result(5)
            self.assertNotIn("error",output)
            self.assertFalse(output.get("indexes") or output.get("tables"))
        c = self.client()
        self.api(c,"guest")
        self.assertEqual(c.post(self.url+"/api/query/run",json={"sql":"SELECT id FROM account.users"}).status_code,400)
        tables = c.get(self.url+"/api/query/schema").json()["tables"]
        self.assertIn("fixture_rows",tables)
        self.assertNotIn("sessions",tables)

    def test_guest_limits_and_expiry(self):
        from auth.store import digest
        client = self.client()
        sid = self.api(client,"guest")["session_id"]
        query = self.url + "/api/query/run"
        self.assertEqual(client.post(query,json={"sql":"SELECT 1"}).status_code,200)
        self.fixture_sql("UPDATE account.buckets SET hits=90 WHERE key=$1",digest("guest-work-session",sid))
        self.assertEqual(client.post(query,json={"sql":"SELECT 1"}).status_code,429)
        self.fixture_sql("UPDATE account.sessions SET expires=now() WHERE id=$1",sid)
        self.api(client,"me",method="get",status=401)
        self.api(client,"refresh",status=401)

    def test_google_provider(self):
        from auth import providers
        from config import get_settings
        cfg = get_settings()
        client = self.client()
        async def claims(_):
            return {"sub":"fixture-subject","email_verified":True,"email":"fixture@gmail.com",
                    "nonce":nonce,"name":"Google Fixture"}
        with patch.object(cfg,"google_client_id","fixture.apps.googleusercontent.com"), patch.object(providers,"google_claims",claims):
            nonce = self.api(client,"google/nonce")["nonce"]
            result = self.api(client,"google",{"credential":"fixture-assertion"})
            self.assertFalse(result["guest"])
            self.api(client,"google",{"credential":"fixture-assertion"},status=401)
            self.api(client,"logout")
            nonce = self.api(client,"google/nonce")["nonce"]
            self.api(client,"google",{"credential":"fixture-assertion"})
            self.assertEqual(self.api(client,"me",method="get")["contacts"]["email"],"fixture@gmail.com")
