"""Rendered production application, disposable account and workspace databases."""
import io
import os
from pathlib import Path

from PIL import Image, ImageChops, ImageStat
from browser_engine import launch_browser
from playwright.sync_api import expect, sync_playwright

DOCS=Path(__file__).resolve().parents[2]/"docs"/"screenshots"/"phase-5"


class DesignCases:
    def test_editorial_workspace(self):
        writing=os.environ.get("SQLAGENT_CAPTURE_DESIGN")=="1"
        if writing:
            DOCS.mkdir(parents=True,exist_ok=True)
        with sync_playwright() as driver:
            browser=launch_browser(driver)
            try:
                page=browser.new_page(viewport={"width":1440,"height":900},color_scheme="light",reduced_motion="reduce")
                page.clock.set_fixed_time("2026-12-12T09:00:00")
                page.goto(self.url)
                btn=lambda name:page.get_by_role("button",name=name,exact=True)
                findings=[]
                def capture(name):
                    page.evaluate("document.fonts.ready")
                    if name in {"01-welcome-light","04-guest-mobile","05-query-workspace","10-workspace-dark","12-settings","13-profile"}:
                        if not page.evaluate("typeof axe !== 'undefined'"):
                            page.add_script_tag(path=str(Path(__file__).resolve().parents[1]/"node_modules/axe-core/axe.min.js"))
                        violations=page.evaluate("""async()=> (await axe.run(document,{
                            runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']},
                            resultTypes:['violations']})).violations.map(v=>[v.id,v.nodes.map(n=>n.target)])""")
                        findings.extend((name,v) for v in violations)
                    self.assertTrue(page.evaluate("document.documentElement.scrollWidth<=innerWidth"),name)
                    image=page.screenshot(animations="disabled",type="png")
                    file=DOCS/(name+".png")
                    if writing:
                        file.write_bytes(image)
                    else:
                        self.assertTrue(file.is_file(),name)
                        # Compare coarse regional color and layout while tolerating minor text rasterization differences.
                        def thumbnail(data):
                            return Image.open(io.BytesIO(data)).convert("RGB").resize((72,45))
                        diff=ImageChops.difference(thumbnail(file.read_bytes()),thumbnail(image))
                        self.assertLess(sum(ImageStat.Stat(diff).mean)/3,8,name)
                expect(btn("Sign in")).to_be_visible()
                page.locator(".meridian").evaluate("el=>el.decode()")
                capture("01-welcome-light")
                page.emulate_media(color_scheme="dark");expect(page.locator("html")).to_have_attribute("data-theme","dark")
                capture("14-welcome-dark");page.emulate_media(color_scheme="light")
                page.keyboard.press("Tab")
                self.assertTrue(page.evaluate("document.activeElement.matches(':focus-visible')"))
                btn("Create account").click();expect(page.get_by_label("Full name")).to_be_visible()
                capture("02-registration");btn("Back").click()
                page.set_viewport_size({"width":390,"height":844});capture("03-welcome-mobile")
                btn("Continue as Guest").click()
                expect(btn("Guest account")).to_be_visible()
                expect(page.locator(".monaco-editor").first).to_be_visible()
                capture("04-guest-mobile")
                page.set_viewport_size({"width":1440,"height":900})
                # Restore a broad desktop sidebar after entering the mobile guest workspace.
                if not page.locator(".library").is_visible():btn("Toggle sidebar").click()
                headers={"X-Workspace-Request":"1"}
                sql="SELECT * FROM (VALUES ('Editorial', 18), ('Research', 12), ('Design', 9)) AS projects(team, open_projects)"
                def saved(path,body):
                    r=page.request.post(self.url+path,headers=headers,data=body)
                    self.assertEqual(r.status,200)
                    return r.json()
                result=saved("/api/query/run",{"sql":sql,"full":True})
                self.assertEqual(result["row_count"],3)
                def restore(preview):
                    page.evaluate("window.dispatchEvent(new Event('history-changed'))")
                    with page.expect_response(lambda r:"/api/history/" in r.url):
                        page.locator("aside").get_by_text(preview,exact=True).first.click()
                restore(sql)
                expect(page.get_by_role("cell",name="Editorial")).to_be_visible()
                capture("05-query-workspace")
                # Formatting uses Monaco edits and remains undoable without executing SQL.
                before=page.request.get(self.url+"/api/history").json()["items"]
                btn("Format SQL").click()
                page.wait_for_function("document.querySelectorAll('.monaco-editor .view-line').length>2")
                page.locator(".monaco-editor").first.click()
                page.keyboard.press("Control+z")
                self.assertEqual(len(page.request.get(self.url+"/api/history").json()["items"]),len(before))
                btn("Execution Plan").click()
                expect(page.locator(".plan-node").first).to_be_visible()
                capture("06-plan")
                for mode,query in (("debug","SELEC 12 AS n"),("optimize","SELECT count(*)>0 FROM fixture_rows")):
                    ans=saved("/api/agent/run",{"sql":query,"mode":mode,"message":mode})
                    self.assertEqual(ans["status"],"completed")
                    restore(query)
                    expect(page.locator(".step-item").first).to_be_visible()
                    capture("07-debug" if mode=="debug" else "08-optimize")
                btn("Chat").click()
                box=page.get_by_placeholder("Ask a question",exact=False)
                box.fill("Explain the current query.");box.press("Enter")
                expect(page.get_by_text("The query checks fixture rows.",exact=True)).to_be_visible()
                btn("Conversations").click();expect(page.locator("aside").get_by_text("Explain the current query.",exact=True)).to_be_visible();capture("09-conversation")
                page.emulate_media(color_scheme="dark")
                expect(page.locator("html")).to_have_attribute("data-theme","dark");capture("10-workspace-dark")
                page.set_viewport_size({"width":820,"height":1024});capture("11-tablet")
                page.set_viewport_size({"width":1440,"height":900})
                email="design-fixture@example.org"
                password,_=self.register_member(self.client(),email)
                saved("/api/auth/login",{"identity":email,"password":password})
                pending=page.request.get(self.url+"/api/auth/me").json()["pending_guest"]
                page.reload()
                if pending:
                    btn("Discard guest history").click()
                expect(btn("Account")).to_be_visible()
                page.emulate_media(color_scheme="light")
                btn("Settings").click();page.locator('[data-section="Appearance"]').click()
                capture("12-settings")
                page.locator('[data-section="Profile"]').click();capture("13-profile")
                page.locator('[data-section="Language"]').click()
                page.get_by_label("Interface language").select_option("hi")
                expect(page.locator("html")).to_have_attribute("lang","hi")
                capture("15-hindi-settings")
                page.locator(".settings-body select").nth(1).select_option("te")
                page.set_viewport_size({"width":390,"height":844})
                expect(page.locator("html")).to_have_attribute("lang","te")
                capture("16-telugu-settings-mobile")
                self.assertEqual(findings,[])
            finally:
                browser.close()
