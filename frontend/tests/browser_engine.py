"""Select a Playwright engine without changing the default Phase 5 baseline."""
import os


def launch_browser(driver):
    engine = os.environ.get("SQLAGENT_TEST_BROWSER", "msedge")
    if engine == "msedge":
        return driver.chromium.launch(channel="msedge", headless=True)
    if engine not in {"chromium", "firefox", "webkit"}:
        raise ValueError("Unsupported test browser.")
    return getattr(driver, engine).launch(headless=True)
