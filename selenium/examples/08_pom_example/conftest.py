"""
Pytest configuration for the POM mini-framework.

Provides:
- WebDriver fixture with screenshot-on-failure
- Base URL configuration from environment
- HTML report configuration
- Custom markers
"""

import os
import pytest
from selenium import webdriver
from selenium.webdriver.chrome.options import Options


# ─── Configuration ────────────────────────────────────────────────────────────

BASE_URL = os.getenv("BASE_URL", "https://staging.example.com")
HEADLESS = os.getenv("HEADLESS", "true").lower() == "true"
TIMEOUT = int(os.getenv("SELENIUM_TIMEOUT", "10"))
GRID_URL = os.getenv("SELENIUM_REMOTE_URL")  # Set this to run on Selenium Grid


# ─── Hooks ────────────────────────────────────────────────────────────────────

@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """
    Hook: capture test outcome so fixtures can use it.

    This is needed because pytest fixtures run before the test result is known.
    By attaching the report to the item, fixtures can access it during teardown.
    """
    outcome = yield
    rep = outcome.get_result()
    # Attach result to the test item (available as request.node.rep_call in fixtures)
    setattr(item, f"rep_{rep.when}", rep)


# ─── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture(scope="function")
def driver(request):
    """
    WebDriver fixture with:
    - Automatic screenshot on test failure
    - Grid support via SELENIUM_REMOTE_URL environment variable
    - Headless mode controlled by HEADLESS env var
    - Guaranteed cleanup via yield/quit pattern
    """
    options = Options()

    if HEADLESS:
        options.add_argument("--headless=new")

    # Required for Docker/CI environments
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--disable-extensions")

    if GRID_URL:
        # Remote execution on Selenium Grid
        d = webdriver.Remote(command_executor=GRID_URL, options=options)
    else:
        # Local execution — Selenium Manager handles driver download
        d = webdriver.Chrome(options=options)

    yield d

    # ─── Teardown ─────────────────────────────────────────────────────────
    # Take screenshot on failure (runs after test body completes)
    if hasattr(request.node, "rep_call") and request.node.rep_call.failed:
        # Create screenshots directory if it doesn't exist
        os.makedirs("screenshots", exist_ok=True)

        # Use test name as filename (sanitize for filesystem)
        test_name = request.node.name.replace("/", "_").replace(":", "_")
        screenshot_path = f"screenshots/{test_name}.png"

        try:
            d.save_screenshot(screenshot_path)
            print(f"\n[Screenshot] Failure screenshot: {screenshot_path}")
        except Exception as e:
            print(f"\n[Screenshot] Failed to capture: {e}")

    d.quit()


@pytest.fixture(scope="session")
def base_url():
    """Base URL for the application under test."""
    return BASE_URL


@pytest.fixture(scope="function")
def authenticated_driver(driver, base_url):
    """
    Driver with an already-authenticated session.

    Uses cookie injection instead of UI login:
    - 10-50x faster than UI login
    - Prevents auth UI bugs from blocking functional tests
    - Each test still gets a fresh driver (function scope)

    In a real project, call your auth API to get the session token.
    """
    # Example: Get session from API
    # import requests
    # response = requests.post(f"{base_url}/api/auth/login",
    #                          json={"username": "test@example.com", "password": "TestPass123"})
    # session_token = response.json()["token"]

    # Navigate to establish domain context (required before adding cookies)
    driver.get(base_url)

    # Inject session cookie
    # driver.add_cookie({
    #     "name": "session",
    #     "value": session_token,
    #     "domain": base_url.split("//")[1].split("/")[0],
    #     "path": "/",
    #     "secure": base_url.startswith("https"),
    # })
    # driver.refresh()

    return driver


# ─── Markers ──────────────────────────────────────────────────────────────────

def pytest_configure(config):
    """Register custom markers."""
    config.addinivalue_line("markers", "smoke: Fast smoke tests (< 5 minutes)")
    config.addinivalue_line("markers", "regression: Full regression suite")
    config.addinivalue_line("markers", "login: Login-related tests")
    config.addinivalue_line("markers", "dashboard: Dashboard-related tests")
    config.addinivalue_line("markers", "serial: Must not run in parallel")
