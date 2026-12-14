"""Run against a fixture build via SQLAGENT_TEST_DIST with Playwright and Edge installed."""
import functools
import os
import threading
import unittest
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from browser_engine import launch_browser
from playwright.sync_api import expect, sync_playwright


class BrowserTests(unittest.TestCase):
    def setUp(self):
        handler = functools.partial(SimpleHTTPRequestHandler, directory=os.environ["SQLAGENT_TEST_DIST"])
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        driver = sync_playwright().start()
        self.addCleanup(driver.stop)
        browser = launch_browser(driver)
        self.addCleanup(browser.close)
        self.page = browser.new_page(viewport={"width": 1400, "height": 900})
        self.page.set_default_timeout(5000)
        self.fail_agent = False
        self.calls = []
        self.errors = []
        self.page.on("pageerror", lambda exc: self.errors.append(str(exc)))
        self.page.add_init_script("""Object.defineProperty(navigator, 'clipboard', {
          value: { writeText: async text => { window.fixtureCopy = text; } } });
          """)
        self.records = [{"id":"seed","preview":"SELECT 1","timestamp":"2026-12-12","mode":"sql",
                         "activeMode":"query","sql":"SELECT 1","status":"success"}]
        self.page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(
            f"http://127.0.0.1:{server.server_port}/") else route.abort())
        self.page.route("**/api/**", self.respond)
        self.page.goto(f"http://127.0.0.1:{server.server_port}/")
        self.page.get_by_text("SELECT 1", exact=True).click()

    def respond(self, route):
        path = route.request.url.split("/api/")[-1].split("?")[0]
        body = route.request.post_data_json or {}
        self.calls.append((path, body))
        rows = {"columns": ["n"], "rows": [{"n": 12}], "row_count": 1}
        plan = [{"Plan": {"Node Type": "Result"}, "Execution Time": 1.5}]
        if path == "auth/me":
            data = {"session_id":"fixture","guest":True}
        elif path=="settings":
            data={"revision":0,"values":{}}
        elif path=="settings/notifications":
            data=[]
        elif path == "history":
            data = {"items":self.records,"more":False}
        elif path == "history/delete":
            self.records.clear()
            data = {"deleted":1}
        elif path.startswith("history/"):
            data = next(row for row in self.records if row["id"]==path.split("/")[-1])
        elif path == "query/run":
            data = {**rows,"plan":plan,"analysis":"Fixture analysis"}
        elif path == "query/analyze":
            data = {"analysis": "Fixture analysis"}
        elif path == "query/explain":
            data = {"plan": plan}
        elif path == "chat/send":
            data = {"reply": "Fixture reply"}
        elif self.fail_agent:
            data = {"status": "validation_failed", "report": "Verification failed", "final_sql": None,
                    "steps": [{"tool": "run_query", "status": "failed"}, {"tool": "run_query", "status": "skipped"}]}
        else:
            data = {"status": "completed", "final_sql": "SELECT 12", "query_result": rows,
                    "execution_plan": plan, "steps": [], "report": "## Final SQL\\n```sql\\nSELECT 12\\n```".replace("\\n", "\n")}
        if path in ("query/run","agent/run"):
            mode = body.get("mode","query")
            preview = body.get("message") if mode=="nl_to_sql" else body.get("sql")
            self.records.insert(0,{"id":str(len(self.calls)),"timestamp":"2026-12-12","preview":preview,
                "sql":data.get("final_sql") or preview,"nlQuery":preview if mode=="nl_to_sql" else "",
                "mode":"nl" if mode=="nl_to_sql" else "sql","activeMode":mode,"queryResult":rows,
                "executionPlan":plan,"status":"success","agentReport":data.get("report")})
        route.fulfill(json=data, headers={"Access-Control-Allow-Origin": "*"})

    def test_modes_history_copy_chat_and_clear(self):
        p = self.page
        button = p.get_by_role
        button("button", name="Run Query", exact=True).click()
        expect(p.get_by_role("cell", name="12")).to_be_visible()
        expect(p.get_by_text("Fixture analysis", exact=True)).to_be_visible()
        for mode in ("Debug", "Optimize", "Explain"):
            button("button", name=mode, exact=True).first.click()
            button("button", name=mode, exact=True).last.click()
            expect(p.get_by_role("cell", name="12")).to_be_visible()
            self.assertEqual([body for path,body in self.calls if path=="agent/run"][-1]["mode"], mode.lower())
        button("button", name="Natural Language", exact=True).click()
        p.get_by_placeholder("Ask anything", exact=False).fill("Return twelve")
        button("button", name="Convert", exact=True).click()
        expect(p.get_by_role("cell", name="12")).to_be_visible()
        self.assertEqual([body for path,body in self.calls if path=="agent/run"][-1]["mode"], "nl_to_sql")
        p.get_by_title("Copy SQL").click()
        self.assertEqual(p.evaluate("window.fixtureCopy.trim()"), "SELECT 12")
        p.reload()
        p.get_by_text("Return twelve", exact=True).click()
        expect(p.get_by_placeholder("Ask anything", exact=False)).to_have_value("Return twelve")
        expect(p.get_by_role("cell", name="12")).to_be_visible()
        button("button", name="Execution Plan", exact=True).click()
        expect(p.get_by_text("1.50ms", exact=True)).to_be_visible()
        button("button", name="Chat", exact=True).click()
        chat = p.get_by_placeholder("Ask a question", exact=False)
        chat.fill("Explain this")
        chat.press("Enter")
        expect(p.get_by_text("Fixture reply", exact=True)).to_be_visible()
        button("button", name="AI Report", exact=True).click()
        button("button", name="Chat", exact=True).click()
        chat.fill("Why?")
        chat.press("Enter")
        expect(p.get_by_text("Fixture reply", exact=True)).to_have_count(2)
        turns = [body for path,body in self.calls if path=="chat/send"]
        self.assertEqual(turns[0]["conversation_id"],turns[1]["conversation_id"])
        self.assertNotEqual(turns[0]["request_id"],turns[1]["request_id"])
        p.get_by_title("Clear all history").click()
        button("button", name="Cancel", exact=True).click()
        p.get_by_title("Clear all history").click()
        button("button", name="Clear history", exact=True).click()
        expect(p.get_by_text("No queries yet.", exact=False)).to_be_visible()
        self.assertEqual(self.errors, [])

    def test_failed_agent_clears_results_and_preserves_trace(self):
        p = self.page
        p.get_by_role("button", name="Run Query", exact=True).click()
        expect(p.get_by_role("cell", name="12")).to_be_visible()
        p.get_by_role("button", name="Debug", exact=True).first.click()
        self.fail_agent = True
        previous_count = len(self.calls)
        p.get_by_role("button", name="Debug", exact=True).last.click()
        expect(p.get_by_text("Executing query (failed)", exact=True)).to_be_visible()
        expect(p.get_by_text("Executing query (skipped)", exact=True)).to_be_visible()
        expect(p.get_by_role("cell", name="12")).to_have_count(0)
        self.assertEqual([path for path, _ in self.calls[previous_count:] if path not in ("history","settings/notifications")], ["agent/run"])
        self.assertEqual(self.errors, [])
