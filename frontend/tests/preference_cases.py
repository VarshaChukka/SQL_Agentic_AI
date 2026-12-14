"""Phase 4 acceptance against the disposable private database and HTTP server."""
import asyncio
import io
import re
from unittest.mock import patch

from PIL import Image
from browser_engine import launch_browser
from playwright.sync_api import expect, sync_playwright


class PreferenceCases:
    def test_private_preferences_and_activity(self):
        client, second, stranger = [self.client() for _ in range(3)]
        root=self.url+"/api"
        email="prefs@example.org"
        pw,_=self.register_member(client,email)
        self.register_member(stranger,"prefs-other@example.org")
        self.api(second,"login",{"identity":email,"password":pw})
        def cfg(c=client):
            return c.get(root+"/settings").json()
        def change(changes,revision=None):
            return client.patch(root+"/settings",json={"changes":changes,"revision":cfg()["revision"] if revision is None else revision})
        self.assertEqual(change({"theme":"unknown"}).status_code,422)
        self.assertEqual(change({"chat_days":9999}).status_code,422)
        rev=cfg()["revision"]
        self.assertEqual(change({"theme":"light","query_days":1},rev).status_code,200)
        self.assertEqual(change({"locale":"hi"},rev).status_code,409)
        self.assertEqual(cfg(second)["values"]["theme"],"light")
        self.assertEqual(cfg(stranger)["values"]["theme"],"system")
        run=lambda sql: client.post(root+"/query/run",json={"sql":sql}).json()
        old=run("SELECT 1")["history_id"]
        retained=run("SELECT 2")["history_id"]
        self.fixture_sql("UPDATE account.query_history SET created_at=now()-interval '2 days' WHERE id=$1",old)
        self.assertEqual(client.get(root+"/history/"+old).status_code,404)
        import history_repo
        asyncio.run_coroutine_threadsafe(history_repo.cleanup(),self.server_loop).result(5)
        self.assertFalse(self.fixture_sql("SELECT EXISTS(SELECT 1 FROM account.query_history WHERE id=$1)",old))
        self.assertEqual(change({"store_queries":False,"store_chats":False}).status_code,200)
        from uuid import uuid4
        key={"Idempotency-Key":str(uuid4())}
        self.assertIsNone(client.post(root+"/query/run",json={"sql":"SELECT 3"},headers=key).json()["history_id"])
        self.assertEqual(client.post(root+"/query/run",json={"sql":"SELECT 3"},headers=key).status_code,409)
        answer=client.post(root+"/chat/send",json={"message":"describe a column"});self.assertEqual(answer.status_code,200)
        self.assertEqual(client.get(root+"/conversations").json()["items"],[])
        self.assertEqual(client.post(root+"/conversations",json={}).status_code,409)
        self.assertEqual([r["id"] for r in client.get(root+"/history").json()["items"]],[retained])
        avatar=root+"/settings/avatar"
        self.assertEqual(client.put(avatar,data=b"ordinary text").status_code,422)
        self.assertEqual(client.put(avatar,data=b"x"*(2*1024*1024+1)).status_code,413)
        img=io.BytesIO();Image.new("RGB",(400,200)).save(img,"PNG")
        self.assertEqual(client.put(avatar,data=img.getvalue()).status_code,200)
        self.assertEqual(Image.open(io.BytesIO(second.get(avatar).content)).size,(256,128))
        self.assertEqual(stranger.get(avatar).status_code,404)
        data=client.get(root+"/settings/export").json()
        self.assertEqual(data["contacts"],[{"kind":"email","value":email}])
        self.assertEqual([q["id"] for q in data["queries"]],[retained])
        self.assertFalse(re.search(r'password_hash|access_hash|refresh_token|otp_records',str(data)))
        self.assertEqual(stranger.get(root+"/settings/export").json()["queries"],[])
        alerts=root+"/settings/notifications"
        items=client.get(alerts).json()
        self.assertIn("new_sign_in",[row["kind"] for row in items])
        stranger.delete(alerts+"/"+str(items[0]["id"]))
        self.assertEqual(len(client.get(alerts).json()),len(items))
        client.post(alerts+"/read");self.assertTrue(all(row["seen"] for row in client.get(alerts).json()))
        client.delete(alerts+"/"+str(items[0]["id"]))
        self.assertEqual(len(client.get(alerts).json()),len(items)-1)
        self.assertEqual(change({"email_alerts":True}).status_code,200)
        self.api(client,"profile",{"name":"Updated fixture"},method="patch")
        from auth import providers,store
        from preferences import deliver_pending
        from unittest.mock import AsyncMock
        with patch.object(providers,"email_message",AsyncMock()) as mail:
            asyncio.run_coroutine_threadsafe(deliver_pending(store.pool),self.server_loop).result(5)
            mail.assert_awaited_once()
            self.assertEqual(mail.await_args.args[0],email)
        self.assertEqual(change({"store_chats":True,"chat_days":1}).status_code,200)
        turn=client.post(root+"/chat/send",json={"message":"Export this fixture turn"}).json()
        convo=turn["conversation_id"]
        saved=client.get(root+"/settings/export").json()["conversations"]
        self.assertEqual([m["role"] for m in saved[0]["messages"]],["user","assistant"])
        self.fixture_sql("UPDATE account.conversations SET updated_at=now()-interval '2 days' WHERE id=$1",convo)
        self.assertEqual(client.get(root+"/conversations/"+convo).status_code,404)
        asyncio.run_coroutine_threadsafe(history_repo.cleanup(),self.server_loop).result(5)
        self.assertFalse(self.fixture_sql("SELECT EXISTS(SELECT 1 FROM account.messages WHERE conversation_id=$1)",convo))
        with patch("routes.library.monotonic",side_effect=[0,11]):
            self.assertEqual(client.post(root+"/query/run",json={"sql":"SELECT 4"}).status_code,200)
        self.assertEqual(sum(n["kind"]=="execution_finished" for n in client.get(alerts).json()),1)
        self.assertEqual(change({"completion_events":False}).status_code,200)
        with patch("routes.library.monotonic",side_effect=[0,11]):
            self.assertEqual(client.post(root+"/query/run",json={"sql":"SELECT 4"}).status_code,200)
        self.assertEqual(sum(n["kind"]=="execution_finished" for n in client.get(alerts).json()),1)
        self.api(client,"sessions/revoke-others")
        self.assertEqual(second.get(root+"/settings").status_code,401)
        client.delete(avatar); self.assertEqual(client.get(avatar).status_code,404)
        self.assertEqual(client.delete(root+"/settings/activity/all").status_code,200)
        self.assertEqual(client.get(root+"/settings/export").json()["queries"],[])
        self.assertEqual(client.patch(root+"/settings",json={"revision":cfg()["revision"],"reset":True,"changes":{}}).json()["values"]["theme"],"system")

    def test_preference_browser(self):
        with sync_playwright() as driver:
            browser=launch_browser(driver)
            try:
                p=browser.new_page(viewport={"width":1500,"height":900},color_scheme="dark")
                p.add_init_script("""window.SpeechRecognition=class {
                    start(){window.fixtureSpeech=this}
                    stop(){this.onend()}
                    abort(){this.onend?.()}
                };""")
                p.goto(self.url)
                p.get_by_role("button",name="Continue as Guest").click()
                click=lambda title:p.get_by_role("button",name=title,exact=True).click()
                click("Settings")
                section=lambda name:p.locator('[data-section="'+name+'"]').click()
                section("Appearance")
                p.get_by_label("Theme",exact=True).select_option("light")
                expect(p.locator("html")).to_have_attribute("data-theme","light")
                p.get_by_label("Theme",exact=True).select_option("system")
                expect(p.locator("html")).to_have_attribute("data-theme","dark")
                p.emulate_media(color_scheme="light")
                expect(p.locator("html")).to_have_attribute("data-theme","light")
                section("Language")
                p.get_by_label("Interface language").select_option("te")
                expect(p.locator("html")).to_have_attribute("lang","te")
                section("Voice input")
                p.get_by_role("checkbox").click()
                expect(p.get_by_role("checkbox")).to_be_checked()
                section("Language")
                p.locator('main select').nth(1).select_option("en")
                click("Return to workspace")
                click("Natural Language")
                click("Start listening")
                p.evaluate("fixtureSpeech.onresult({results:[[{transcript:'fixture words'}]]})")
                click("Stop listening")
                box=p.get_by_placeholder("Ask anything",exact=False)
                expect(box).to_have_value("fixture words")
                click("Start listening");click("Cancel")
                expect(box).to_have_value("fixture words")
                click("Start listening")
                p.evaluate("fixtureSpeech.onerror({error:'not-allowed'});fixtureSpeech.onend()")
                expect(p.get_by_text("Microphone permission denied.",exact=False)).to_be_visible()
                p.evaluate("window.SpeechRecognition=undefined;window.webkitSpeechRecognition=undefined")
                box.fill("edited")
                expect(p.get_by_text("This browser lacks speech recognition.",exact=False)).to_be_visible()
                handle=p.locator('[role="separator"][data-panel-group-direction="vertical"]')
                handle.focus();handle.press("ArrowUp")
                size=handle.get_attribute("aria-valuenow")
                p.reload()
                expect(handle).to_have_attribute("aria-valuenow",size)
                click("Expand results");click("Restore layout")
            finally:
                browser.close()

    def test_member_settings_browser(self):
        email="settings-browser@example.org"
        password,_=self.register_member(self.client(),email)
        with sync_playwright() as driver:
            browser=launch_browser(driver)
            try:
                for first in (True,False):
                    ctx=browser.new_context(viewport={"width":1500,"height":900})
                    p=ctx.new_page()
                    p.add_init_script("""window.Notification=class {
                      static permission='default';
                      static async requestPermission(){window.asked=(window.asked||0)+1;return this.permission='granted'}
                      constructor(){window.delivered=(window.delivered||0)+1}
                    };""")
                    p.goto(self.url)
                    p.get_by_label("Email or international phone").fill(email)
                    p.get_by_label("Password",exact=True).fill(password)
                    click=lambda name:p.get_by_role("button",name=name,exact=True).click()
                    click("Sign in");click("Settings")
                    section=lambda name:p.locator('[data-section="'+name+'"]').click()
                    section("Profile")
                    if first:
                        raw=io.BytesIO();Image.new("RGB",(24,16)).save(raw,"PNG")
                        p.locator('input[type=file]').set_input_files({"name":"fixture.png","mimeType":"image/png","buffer":raw.getvalue()})
                    expect(p.get_by_alt_text("Profile",exact=True)).to_be_visible()
                    section("Appearance")
                    if first:p.get_by_label("Theme",exact=True).select_option("dark")
                    expect(p.get_by_label("Theme",exact=True)).to_have_value("dark")
                    section("Notifications")
                    if first:
                        self.assertIsNone(p.evaluate("window.asked"))
                        p.get_by_role("checkbox",name="Browser notifications").click()
                        expect(p.get_by_role("checkbox",name="Browser notifications")).to_be_checked()
                        self.assertEqual(p.evaluate("window.asked"),1)
                        click("Mark all as read")
                        expect(p.get_by_role("button",name="Mark as read",exact=True)).to_have_count(0)
                        p.request.patch(self.url+"/api/auth/profile",headers={"X-Workspace-Request":"1"},data={"name":"Updated member"})
                        p.evaluate("window.dispatchEvent(new Event('history-changed'))")
                        expect(p.get_by_text("profile changed",exact=True)).to_be_visible()
                        self.assertEqual(p.evaluate("window.delivered"),1)
                    else:
                        expect(p.get_by_role("checkbox",name="Browser notifications")).to_be_checked()
                        section("Privacy and data controls")
                        with p.expect_download() as download:
                            click("Export personal data")
                        self.assertEqual(download.value.suggested_filename,"sqlagent-data.json")
                        section("Account");click("Sign out")
                        expect(p.get_by_role("heading",name="Sign in")).to_be_visible()
                        self.assertIsNone(p.evaluate("sessionStorage.getItem('workspace-appearance')"))
                    ctx.close()
            finally:
                browser.close()

    def test_ai_preference_language(self):
        c=self.client()
        self.register_member(c,"preferred-language@example.org")
        root=self.url+"/api"
        for lang in ("hi","te"):
            current=c.get(root+"/settings").json()
            changes={"language":lang,"detail":"concise","expertise":"beginner","formatting":"uppercase"}
            self.assertEqual(c.patch(root+"/settings",json={"revision":current["revision"],"changes":changes}).status_code,200)
            prompt={"message":"Explain this query in one sentence.","context_sql":"SELECT 12 AS fixture_value"}
            if self.live:
                reply=c.post(root+"/chat/send",json=prompt,timeout=125)
                self.assertEqual(reply.status_code,200)
                script=r"[\u0900-\u097F]" if lang=="hi" else r"[\u0C00-\u0C7F]"
                self.assertTrue(re.search(script,reply.json()["reply"]))
                result=c.post(root+"/query/run",json={"sql":prompt["context_sql"],"full":True},timeout=125).json()
                self.assertTrue(re.search(script,result["analysis"]))
                self.assertEqual(result["rows"],[{"fixture_value":12}])
                agent=c.post(root+"/agent/run",json={"mode":"nl_to_sql","message":"Return integer 12 as a single column named fixture_value. Explain the result briefly."},timeout=125)
                self.assertEqual(agent.status_code,200)
                final=agent.json()
                self.assertEqual(final["status"],"completed")
                self.assertEqual(final["query_result"]["rows"],[{"fixture_value":12}])
                self.assertTrue(re.search(script,final["report"]))

            else:
                from routes import chat
                from langchain_core.messages import AIMessage
                from unittest.mock import AsyncMock
                invoke=AsyncMock(return_value=AIMessage(content="Fixture reply"))
                with patch.object(chat,"chat_llm",type("Provider",(),{"ainvoke":invoke})()):
                    self.assertEqual(c.post(root+"/chat/send",json=prompt).status_code,200)
                system=invoke.await_args.args[0][0].content
                for expected in (("Hindi" if lang=="hi" else "Telugu"),"beginner","concise","uppercase"):
                    self.assertIn(expected,system)
