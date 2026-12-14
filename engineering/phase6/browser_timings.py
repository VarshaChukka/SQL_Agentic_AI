"""Measure a production fixture build using fresh Chromium contexts and a local server."""
import json
import statistics
import sys
import os
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"frontend"/"tests"))
from test_stack_browser import StackBrowserTests
from playwright.sync_api import sync_playwright


class BrowserTimings(StackBrowserTests):
    def test_timings(self):
        samples = []
        with sync_playwright() as driver, driver.chromium.launch() as browser:
            for run in range(6):
                with browser.new_context(viewport={"width":1440,"height":900}) as context:
                    page = context.new_page()
                    page.goto(self.url)
                    entry = page.get_by_role("button",name="Continue as Guest")
                    entry.wait_for()
                    entry_ms = page.evaluate("performance.now()")
                    page.evaluate("performance.mark('entry-click')")
                    entry.click()
                    page.locator(".monaco-editor .view-line").first.wait_for()
                    editor_ms = page.evaluate("performance.measure('editor','entry-click').duration")
                    page.evaluate("performance.mark('mode-click')")
                    page.get_by_role("button",name="Natural Language",exact=True).click()
                    page.get_by_placeholder("Ask anything",exact=False).wait_for()
                    switch_ms = page.evaluate("performance.measure('mode-switch','mode-click').duration")
                    heap = context.new_cdp_session(page).send("Runtime.getHeapUsage")["usedSize"]
                    if run:
                        samples.append(dict(entry_ready_ms=entry_ms,guest_to_editor_ms=editor_ms,
                                            mode_switch_ms=switch_ms,used_js_heap_bytes=heap))
        data = {"browser":"Chromium","warmup":1,"samples":samples,
                "medians":{key:statistics.median(r[key] for r in samples) for key in samples[0]}}
        filename = "browser-eager.json" if os.environ.get("SQLAGENT_EAGER_CONTROL")=="1" else "browser-timings.json"
        (HERE/filename).write_text(json.dumps(data,indent=2)+"\n","utf8")


if __name__ == "__main__":
    unittest.main(defaultTest="BrowserTimings.test_timings")
