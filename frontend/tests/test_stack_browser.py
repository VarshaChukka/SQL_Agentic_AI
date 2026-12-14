"""Production build + FastAPI/LangGraph + a new PostgreSQL cluster. No API interception."""
import asyncio
import json
import os
import re
import secrets
import socket
import sys
import threading
import time
import unittest
from contextlib import asynccontextmanager, nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from browser_engine import launch_browser
from playwright.sync_api import expect, sync_playwright

BACKEND = Path(__file__).resolve().parents[2] / "backend"
sys.path[:0] = [str(BACKEND), str(BACKEND / "tests")]
from account_cases import AccountCases
from design_cases import DesignCases
from preference_cases import PreferenceCases
from pg_fixture import IsolatedCluster, provision_accounts


class ScriptedProvider:
    def __init__(self, **kwargs):
        self.tools = False

    def bind_tools(self, tools):
        self.tools = True
        return self

    async def ainvoke(self, messages):
        from langchain_core.messages import AIMessage
        if not self.tools:
            return AIMessage(content="The query checks fixture rows.")
        human = next(m.content for m in messages if m.type == "human")
        match = re.search(r"\x60\x60\x60sql\n(.*?)\n\x60\x60\x60", human, re.S)
        sql = match.group(1).replace("SELEC ", "SELECT ") if match else "SELECT 12 AS n"
        if messages[-1].type != "tool":
            return AIMessage(content="", tool_calls=[{"name":"run_query","args":{"sql":sql},"id":"fixture-call"}])
        return AIMessage(content=f"## Summary\nReads fixture data.\n## Final SQL\n\x60\x60\x60sql\n{sql}\n\x60\x60\x60")


@unittest.skipUnless(os.environ.get("SQLAGENT_TEST_PG_BIN"), "temporary PostgreSQL binaries required")
class StackBrowserTests(DesignCases, PreferenceCases, AccountCases, IsolatedCluster, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.live = os.environ.get("SQLAGENT_TEST_LIVE_GROQ") == "1"
        super().setUpClass()
        import uvicorn
        from fastapi.staticfiles import StaticFiles
        sock = socket.socket()
        cls.addClassCleanup(sock.close)
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        cls.url = f"http://127.0.0.1:{port}"
        fixture = dict(env="test",host="127.0.0.1", port=port, frontend_url=cls.url,
            db_host="127.0.0.1", db_port=cls.port, db_name="postgres", db_user="fixture_reader", db_password=None,
            auth_db_dsn=f"postgresql://fixture_accounts@127.0.0.1:{cls.port}/fixture_accounts",
            auth_pepper=secrets.token_urlsafe(48),auth_secure_cookies=False,google_client_id="",
            query_timeout_seconds=10, max_result_rows=100, agent_max_iterations=8,
            agent_timeout_seconds=90)
        if cls.live:
            from config import get_settings
            try:
                settings = get_settings().model_copy(update=fixture)
            except ValueError:
                raise RuntimeError("Application settings failed validation for the live test.") from None
        else:
            settings = SimpleNamespace(**fixture, groq_api_key=None)
        config = SimpleNamespace(get_settings=lambda: settings)
        config_patch = patch.dict(sys.modules, {"config": config})
        config_patch.start()
        cls.addClassCleanup(config_patch.stop)
        provider = nullcontext() if cls.live else patch("langchain_groq.ChatGroq", ScriptedProvider)
        provider.__enter__()
        cls.addClassCleanup(provider.__exit__, None, None, None)
        import asyncpg
        async def seed():
            conn = await asyncpg.connect(host="127.0.0.1", port=cls.port, user="fixture", database="postgres")
            try:
                await conn.execute("CREATE TABLE fixture_rows AS SELECT 12 AS n")
            finally:
                await conn.close()
        asyncio.run(seed())
        asyncio.run(provision_accounts(cls.port))
        from auth import providers
        cls.mailbox = {}
        async def record(kind, dest, code):
            cls.mailbox[dest] = code
        for replacement in (patch.object(providers,"available",return_value=True), patch.object(providers,"deliver",record)):
            replacement.start()
            cls.addClassCleanup(replacement.stop)
        from main import app
        original_lifespan = app.router.lifespan_context
        @asynccontextmanager
        async def capture_loop(application):
            async with original_lifespan(application):
                cls.server_loop = asyncio.get_running_loop()
                yield
        app.router.lifespan_context = capture_loop
        cls.addClassCleanup(setattr,app.router,"lifespan_context",original_lifespan)
        app.mount("/", StaticFiles(directory=os.environ["SQLAGENT_TEST_DIST"], html=True))
        server = uvicorn.Server(uvicorn.Config(app, log_level="error", access_log=False))
        thread = threading.Thread(target=server.run, kwargs={"sockets":[sock]}, daemon=True)
        thread.start()
        def shutdown():
            server.should_exit = True
            thread.join(10)
            if thread.is_alive():
                raise RuntimeError("Fixture API shutdown timed out")
        cls.addClassCleanup(shutdown)
        for _ in range(200):
            if server.started:
                break
            if not thread.is_alive():
                raise RuntimeError("Fixture API failed to start")
            time.sleep(0.05)
        if not server.started:
            raise RuntimeError("Fixture API startup timed out")

    def test_readiness_and_request_correlation(self):
        from unittest.mock import AsyncMock
        client = self.client()
        ready = client.get(self.url+"/ready",timeout=5)
        self.assertEqual(ready.json(),{"ready":True})
        with patch("main.test_connection",AsyncMock(return_value=False)):
            degraded = client.get(self.url+"/ready",timeout=5)
            self.assertEqual(degraded.status_code,503)
            self.assertEqual(degraded.json(),{"ready":False})
        self.assertNotEqual(ready.headers["X-Request-ID"],degraded.headers["X-Request-ID"])
        oversized = client.post(self.url+"/api/query/run",data=b" "*(1024*1024+1),timeout=5)
        self.assertEqual(oversized.status_code,413)

    def test_account_forms(self):
        with sync_playwright() as driver:
            browser = launch_browser(driver)
            try:
                p = browser.new_page(viewport={"width":420,"height":850})
                p.goto(self.url)
                click = lambda name: p.get_by_role("button",name=name,exact=True).click()
                fill = lambda label, value: p.get_by_label(label,exact=True).fill(value)
                click("Continue as Guest")
                click("Guest account")
                click("Create account")
                email = "browser@example.org"
                pw = secrets.token_urlsafe(24)
                fill("Full name","Browser Member")
                fill("Email or international phone",email)
                fill("Password (12 or more characters)",pw)
                click("Show Password (12 or more characters)")
                fill("Confirm password",pw)
                click("Create account")
                expect(p.get_by_label("Verification code")).to_be_visible()
                fill("Verification code",self.mailbox.pop(email))
                click("Verify code")
                p.set_viewport_size({"width":1440,"height":900})
                click("Account")
                click("Update name")
                fill("Full name","Updated Browser Member")
                click("Update name")
                expect(p.locator("main").get_by_text("Updated Browser Member",exact=True)).to_be_visible()
                click("Active sessions")
                expect(p.get_by_text("Current session",exact=False)).to_be_visible()
                click("Back")
                click("Sign out")
                click("Forgot password")
                self.expire_cooldown(email)
                fill("Email or international phone",email)
                click("Recover password")
                expect(p.get_by_label("Verification code")).to_be_visible()
                fill("Verification code",self.mailbox.pop(email))
                new = secrets.token_urlsafe(24)
                fill("New password",new)
                fill("Confirm password",new)
                click("Verify code")
                fill("Email or international phone",email)
                fill("Password",new)
                p.get_by_label("Remember me").check()
                click("Sign in")
                expect(p.get_by_role("button",name="Account",exact=True)).to_be_visible()
                p.reload()
                click("Account")
                click("Delete account")
                self.expire_cooldown(email)
                fill("Email or international phone",email)
                fill("Type DELETE to permanently delete your account","DELETE")
                click("Delete account")
                expect(p.get_by_label("Verification code")).to_be_visible()
                fill("Verification code",self.mailbox.pop(email))
                click("Verify code")
                expect(p.get_by_role("heading",name="Sign in")).to_be_visible()
            finally:
                browser.close()

    def test_google_button(self):
        from auth import providers
        from config import get_settings
        async def claims(assertion):
            return {"sub":"browser-google", "nonce":assertion, "email_verified":True,
                    "email":"google-browser@gmail.com","name":"Google Browser"}
        sdk = """window.google={accounts:{id:{
          initialize(config){this.config=config},
          renderButton(container){const button=document.createElement('button');
            button.textContent='Fixture Google sign-in'; container.appendChild(button);
            button.onclick=()=>this.config.callback({credential:this.config.nonce});}
        }}};"""
        with patch.object(get_settings(),"google_client_id","fixture.apps.googleusercontent.com"), \
             patch.object(providers,"google_claims",claims), sync_playwright() as driver:
            browser = launch_browser(driver)
            try:
                page = browser.new_page()
                page.route("https://accounts.google.com/gsi/client",lambda route: route.fulfill(
                    content_type="application/javascript",body=sdk))
                page.goto(self.url)
                page.get_by_role("button",name="Fixture Google sign-in").click()
                page.get_by_role("button",name="Account",exact=True).click()
                expect(page.locator("main").get_by_text("Google Browser",exact=True)).to_be_visible()
            finally:
                browser.close()

    def test_browser_library_across_sessions(self):
        member = self.client()
        email = "browser-library@example.org"
        password,_ = self.register_member(member,email)
        self.api(member,"logout")
        with sync_playwright() as driver:
            for create in (True,False):
                browser = launch_browser(driver)
                try:
                    p = browser.new_page(viewport={"width":1400,"height":900})
                    p.goto(self.url)
                    def click(name):
                        p.get_by_role("button",name=name,exact=True).click()
                    if create:
                        click("Continue as Guest")
                        expect(p.get_by_role("button",name="Guest account")).to_be_visible()
                        result = p.request.post(self.url+"/api/query/run",headers={"X-Workspace-Request":"1"},
                                                data={"sql":"SELECT 37 AS fixture_value"})
                        self.assertEqual(result.status,200)
                        click("Guest account")
                        click("Sign in")
                    p.get_by_label("Email or international phone").fill(email)
                    p.get_by_label("Password",exact=True).fill(password)
                    click("Sign in")
                    if create:
                        click("Transfer history")
                    sidebar = p.locator("aside")
                    expect(sidebar.get_by_text("SELECT 37 AS fixture_value",exact=True)).to_be_visible()
                    sidebar.get_by_label("Search history").fill("fixture_value")
                    sidebar.get_by_text("SELECT 37 AS fixture_value",exact=True).click()
                    expect(p.get_by_role("cell",name="37")).to_be_visible()
                    click("Conversations")
                    if create:
                        sidebar.get_by_role("button",name="New chat",exact=True).click()
                        edit = p.get_by_placeholder("Ask a question",exact=False)
                        edit.fill("Describe this fixture column")
                        edit.press("Enter")
                        expect(p.get_by_text("The query checks fixture rows.",exact=True)).to_be_visible()
                        sidebar.get_by_title("Rename conversation").click()
                        p.get_by_label("Conversation title").fill("Saved fixture discussion")
                        click("Save title")
                        expect(sidebar.get_by_text("Saved fixture discussion",exact=True)).to_be_visible()
                    else:
                        sidebar.get_by_label("Search conversations").fill("column")
                        sidebar.get_by_text("Saved fixture discussion",exact=True).click()
                        expect(p.get_by_text("The query checks fixture rows.",exact=True)).to_be_visible()
                        sidebar.get_by_title("Delete conversation").click()
                        click("Delete")
                        expect(sidebar.get_by_text("No matching records.")).to_be_visible()
                finally:
                    browser.close()

    def test_guest_storage_cleanup_and_duplicate_race(self):
        from concurrent.futures import ThreadPoolExecutor
        from uuid import uuid4
        import history_repo
        guest = self.client()
        sid = self.api(guest,"guest")["session_id"]
        endpoint = self.url+"/api/query/run"
        key = {"Idempotency-Key":str(uuid4())}
        def submit(_):
            return guest.post(endpoint,json={"sql":"SELECT 32"},headers=key,timeout=10).status_code
        with ThreadPoolExecutor(max_workers=2) as workers:
            self.assertEqual(sorted(workers.map(submit,range(2))),[200,409])
        self.fixture_sql("UPDATE account.sessions SET expires=now() WHERE id=$1",sid)
        self.fixture_sql("UPDATE account.libraries SET expires=now() WHERE guest_session=$1",sid)
        self.assertEqual(guest.get(self.url+"/api/history").status_code,401)
        asyncio.run_coroutine_threadsafe(history_repo.cleanup(),self.server_loop).result(5)
        self.assertFalse(self.fixture_sql("SELECT EXISTS(SELECT 1 FROM account.libraries WHERE guest_session=$1)",sid))
        self.api(guest,"guest")
        result = guest.post(endpoint,json={"sql":"SELECT 'example' AS password"}).json()
        path = self.url+"/api/history/"+result["history_id"]
        saved = guest.get(path).json()
        self.assertEqual(saved["originalSql"],"[redacted]")
        self.assertEqual(saved["queryResult"]["rows"],[{"password":"[redacted]"}])
        self.register_member(guest,"decline-library@example.org")
        self.assertTrue(self.api(guest,"me",method="get")["pending_guest"])
        self.assertEqual(guest.post(self.url+"/api/history/transfer",json={"accept":False}).status_code,200)
        self.assertFalse(self.api(guest,"me",method="get")["pending_guest"])
        self.assertEqual(guest.get(path).status_code,404)

    def test_private_library_lifecycle(self):
        from uuid import uuid4
        from config import get_settings
        first, second, other = [self.client() for _ in range(3)]
        def call(client, method, path, body=None, status=200, **kwargs):
            response = client.request(method,self.url+"/api/"+path,json=body,timeout=15,**kwargs)
            self.assertEqual(response.status_code,status,path)
            return response.json()
        call(other,"GET","history",status=401)
        self.api(first,"guest")
        self.api(other,"guest")
        key = {"Idempotency-Key":str(uuid4())}
        sql = {"sql":"SELECT n FROM generate_series(1,4) AS n"}
        with patch.object(get_settings(),"history_rows",2,create=True):
            rid = call(first,"POST","query/run",sql,headers=key)["history_id"]
        call(first,"POST","query/run",sql,headers=key,status=409)
        record = call(first,"GET","history/"+rid)
        self.assertTrue(record["queryResult"]["truncated"])
        self.assertEqual(record["queryResult"]["rows"],[{"n":1},{"n":2}])
        self.assertEqual(record["queryResult"]["total_count"],4)
        call(other,"GET","history/"+rid,status=404)
        call(other,"DELETE","history/"+rid,status=404)
        call(first,"POST","query/run",{"sql":"SHOW server_version"},status=403)
        call(first,"POST","query/run",{"sql":"SELEC 1"},status=400)
        listing = call(first,"GET","history?limit=2")
        self.assertTrue(listing["more"])
        self.assertEqual([r["status"] for r in listing["items"]],["error","blocked"])
        self.assertEqual(call(first,"GET","history?mode=query&q=generate_series")["items"][0]["id"],rid)
        self.assertEqual(call(first,"GET","history?offset=2")["items"][0]["id"],rid)
        self.assertFalse(call(first,"GET","history?end=2000-01-01T00:00:00Z")["items"])
        thread = call(first,"POST","conversations",{},201)["id"]
        path = "conversations/"+thread
        msg = {"conversation_id":thread,"request_id":str(uuid4()),"message":"Explain fixture aggregation"}
        reply = call(first,"POST","chat/send",msg)
        self.assertEqual(call(first,"POST","chat/send",msg)["reply"],reply["reply"])
        call(first,"POST","chat/send",{**msg,"message":"changed"},409)
        self.assertTrue(call(first,"GET",path+"?limit=1")["more"])
        self.assertEqual(call(first,"GET","conversations?q=aggregation")["items"][0]["id"],thread)
        saved = call(first,"GET",path)
        rename = {"title":"Saved discussion","revision":saved["revision"]}
        call(first,"PATCH",path,rename)
        call(first,"PATCH",path,rename,409)
        call(other,"GET",path,status=404)
        call(other,"DELETE",path,status=404)
        email = "library@example.org"
        password,_ = self.register_member(first,email)
        self.assertTrue(self.api(first,"me",method="get")["pending_guest"])
        self.assertFalse(call(first,"GET","history")["items"])
        self.assertTrue(call(first,"POST","history/transfer",{"accept":True})["transferred"])
        self.assertFalse(call(first,"POST","history/transfer",{"accept":True})["transferred"])
        self.api(second,"login",{"identity":email,"password":password})
        self.assertEqual(call(second,"GET","history/"+rid)["originalSql"],sql["sql"])
        self.assertEqual(call(second,"GET",path)["title"],rename["title"])
        self.api(first,"logout")
        call(first,"GET",path,status=401)
        self.register_member(other,"library-other@example.org")
        call(other,"GET",path,status=404)
        call(other,"GET","history/"+rid,status=404)
        self.assertEqual(call(other,"POST","history/delete",{"ids":[rid]})["deleted"],0)
        self.assertEqual(call(second,"POST","history/delete",{"ids":[rid]})["deleted"],1)
        self.fixture_sql("UPDATE account.query_history SET created_at=now()-interval '100 days' WHERE id=$1",listing["items"][0]["id"])
        self.assertEqual(len(call(second,"GET","history")["items"]),1)
        call(second,"POST","history/delete",{"all":True})
        self.assertFalse(call(second,"GET","history")["items"])
        self.expire_cooldown(email)
        challenge=self.api(second,"delete",{"identity":email,"confirmation":"DELETE"})
        self.verification(second,challenge,email)
        self.assertFalse(self.fixture_sql("SELECT EXISTS(SELECT 1 FROM account.messages WHERE conversation_id=$1)",thread))

    def test_five_modes(self):
        with sync_playwright() as driver:
            browser = launch_browser(driver)
            try:
                self.exercise(browser.new_page(viewport={"width":1440,"height":900}))
            finally:
                browser.close()

    def exercise(self, p):
        p.set_default_timeout(110000 if self.live else 30000)
        errors = []
        p.on("pageerror", lambda exc: errors.append(str(exc)))
        p.route("**/*", lambda route: route.continue_() if route.request.url.startswith(self.url + "/") else route.abort())
        count = "SELECT count(*)>0 FROM fixture_rows"
        p.add_init_script("Object.defineProperty(navigator,'clipboard',{value:{write:async items=>{for(const item of items){for(const type of item.types){await item.getType(type).catch(()=>null)}}},writeText:async s=>{window.fixtureCopy=s}}})")
        p.goto(self.url)
        if self.live:
            email = "live-library@example.org"
            password,_ = self.register_member(self.client(),email)
            p.get_by_label("Email or international phone").fill(email)
            p.get_by_label("Password",exact=True).fill(password)
            p.get_by_role("button",name="Sign in",exact=True).click()
            expect(p.get_by_role("button",name="Account",exact=True)).to_be_visible()
        else:
            with p.expect_response(lambda r: r.url.endswith("/api/auth/guest")) as entry:
                p.get_by_role("button",name="Continue as Guest").click()
            self.assertEqual(entry.value.status,200)
        for sql in ("SELECT 12 AS n", "SELEC 12 AS n", count):
            response = p.request.post(self.url+"/api/query/run",headers={"X-Workspace-Request":"1"},data={"sql":sql})
            self.assertEqual(response.status,400 if sql.startswith("SELEC ") else 200)
        p.reload()
        button = lambda name: p.get_by_role("button", name=name, exact=True)
        def load(sql):
            with p.expect_response(lambda r: "/api/history/" in r.url):
                p.locator("aside").get_by_text(sql, exact=True).first.click()

        def run(label, endpoint):
            with p.expect_response(lambda r: r.url == self.url + endpoint) as pending:
                button(label).last.click()
            response = pending.value
            self.assertEqual(response.status, 200)
            return response.json()
        load("SELECT 12 AS n")
        data = run("Run Query", "/api/query/run")
        self.assertIsInstance(data["analysis"],str,data.get("analysis_error") or "No query analysis received.")
        report = data["analysis"].strip()
        stored = p.request.get(self.url+"/api/history/"+data["history_id"])
        self.assertEqual(stored.json()["queryResult"]["rows"], [{"n":12}])
        self.assertTrue(report)
        self.assertNotEqual(report, "Query executed. See Results and Execution Plan for details.")
        expect(p.get_by_role("table", name="Query results").get_by_role("cell", name="12")).to_be_visible()
        button("Execution Plan").click()
        expect(p.get_by_text("Result", exact=True)).to_be_visible()
        button("Results").click()
        print("Passed Query analysis and plan", flush=True)
        for mode, sql in (("Debug","SELEC 12 AS n"), ("Optimize",count), ("Explain","SELECT 12 AS n")):
            load(sql)
            button(mode).first.click()
            data = run(mode, "/api/agent/run")
            self.assertEqual(data["status"], "completed")
            self.assertTrue(data["steps"])
            record = p.request.get(self.url+"/api/history/"+data["history_id"]).json()
            self.assertEqual(record["activeMode"],mode.lower())
            self.assertEqual(record["agentFinalSql"],data["final_sql"])
            self.assertEqual(record["originalSql"],sql)
            self.assertTrue(record["agentSteps"])
            if mode == "Optimize":
                self.assertIn("EXISTS", data["final_sql"])
                self.assertTrue(data["execution_plan"])
            expect(p.get_by_role("table", name="Query results").get_by_role("cell", name="true" if mode=="Optimize" else "12")).to_be_visible()
            print(f"Passed {mode}", flush=True)
        button("Natural Language").click()
        question = "Return the integer twelve as a single column named n."
        p.get_by_placeholder("Ask anything",exact=False).fill(question)
        data = run("Convert", "/api/agent/run")
        self.assertEqual(data["status"], "completed")
        expect(p.get_by_role("table", name="Query results").get_by_role("cell", name="12")).to_be_visible()
        p.get_by_title("Copy SQL").last.click()
        self.assertEqual(p.evaluate("window.fixtureCopy.trim()"), data["final_sql"])
        p.reload()
        load(question)
        expect(p.get_by_role("table", name="Query results").get_by_role("cell", name="12")).to_be_visible()
        expect(p.get_by_placeholder("Ask anything",exact=False)).to_have_value(question)
        print("Passed Natural Language, copy and restore", flush=True)
        button("Chat").click()
        chat = p.get_by_placeholder("Ask a question",exact=False)
        for question in ("What does my SQL do?", "Which column does it return?"):
            chat.fill(question)
            with p.expect_response(lambda r:r.url.endswith("/api/chat/send")) as reply:
                chat.press("Enter")
            self.assertEqual(reply.value.status, 200)
            self.assertTrue(reply.value.json()["reply"].strip())
            expect(chat).to_be_enabled()
        thread_id = reply.value.json()["conversation_id"]
        saved = p.request.get(self.url+"/api/conversations/"+thread_id).json()
        self.assertEqual([r["role"] for r in saved["items"]],["user","assistant"]*2)
        print("Passed two-turn chat", flush=True)
        auto = p.request.post(self.url + "/api/agent/run", headers={"X-Workspace-Request":"1"}, data={
            "mode": "auto", "message": "Execute this query and return the verified final SQL.",
            "sql": "SELECT 12 AS n",
        }, timeout=110000 if self.live else 10000)
        self.assertEqual(auto.status, 200)
        result = auto.json()
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["query_result"]["rows"], [{"n": 12}])
        auto_saved = p.request.get(self.url+"/api/history/"+result["history_id"]).json()
        self.assertEqual(auto_saved["activeMode"],"auto")
        print("Passed Auto API mode", flush=True)
        self.assertEqual(errors, [])
