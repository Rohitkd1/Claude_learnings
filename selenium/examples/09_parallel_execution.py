"""
Demonstrates: Parallel Selenium test execution with pytest-xdist.

Topics covered:
- Worker-aware fixtures that don't share state
- Unique test data generation per worker
- Screenshot naming that avoids conflicts in parallel runs
- Parametrized tests for cross-browser execution
- xdist worker ID detection

Run with:
    pytest 09_parallel_execution.py -n 4 -v
    pytest 09_parallel_execution.py -n auto --dist=loadfile -v

Expected behavior:
- 4 test instances run simultaneously, each with their own Chrome driver
- Each test generates unique identifiers so parallel writes don't conflict
- Screenshots are named with test node ID to avoid overwrites
"""

import os
import uuid
import pytest
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options


# ─── Worker Detection ─────────────────────────────────────────────────────────

def get_worker_id() -> str:
    """
    Get the current xdist worker ID.

    Returns 'gw0', 'gw1', etc. in parallel mode.
    Returns 'main' when running without -n flag (sequential).

    Use this to:
    - Log which worker is running which test
    - Configure per-worker resources (different ports, DB connections)
    - Generate unique test data per worker
    """
    return os.environ.get("PYTEST_XDIST_WORKER", "main")


# ─── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture(scope="function")
def driver(request):
    """
    Function-scoped driver — CRITICAL for parallel execution.

    With pytest-xdist and -n 4:
    - 4 Python processes run simultaneously
    - Each process runs its own subset of tests
    - Function scope means each test in each process gets a fresh driver
    - Drivers are isolated by process — no sharing possible

    If scope were 'session':
    - Still isolated per worker (each worker has its own session)
    - But tests within a worker would share the driver → potential conflicts
    """
    worker_id = get_worker_id()

    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1280,800")

    d = webdriver.Chrome(options=options)

    yield d

    # Screenshot on failure — include worker ID and full test path in name
    if hasattr(request.node, "rep_call") and request.node.rep_call.failed:
        os.makedirs("screenshots", exist_ok=True)
        # Use nodeid which is unique per test even across parallel workers
        safe_name = request.node.nodeid.replace("/", "_").replace(":", "_").replace("[", "_").replace("]", "")
        screenshot_path = f"screenshots/FAIL_{worker_id}_{safe_name}.png"
        try:
            d.save_screenshot(screenshot_path)
            print(f"\n[Worker {worker_id}] Screenshot: {screenshot_path}")
        except Exception:
            pass

    d.quit()


@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Attach test result to item for use in driver fixture teardown."""
    outcome = yield
    rep = outcome.get_result()
    setattr(item, f"rep_{rep.when}", rep)


@pytest.fixture(scope="function")
def unique_id() -> str:
    """
    Generate a unique identifier for each test run.

    In parallel execution, multiple tests run simultaneously.
    Any shared resource (database records, files, user accounts) must be
    unique per test to avoid conflicts.

    Example: two tests creating a user with email 'test@example.com'
    simultaneously will cause one to fail with 'duplicate email'.
    Fix: use unique_id to create 'test-{uuid}@example.com'.
    """
    return uuid.uuid4().hex[:8]  # Short enough to use in usernames, emails, etc.


@pytest.fixture(scope="function")
def worker_id() -> str:
    """Provide the current worker ID as a fixture."""
    return get_worker_id()


# ─── Tests ────────────────────────────────────────────────────────────────────

class TestParallelSafe:
    """
    Tests that are safe to run in parallel.

    Each test is fully independent:
    - Own driver instance (function scope)
    - Own unique data (unique_id fixture)
    - No shared state or resources
    """

    def test_page_title(self, driver, worker_id):
        """Simple parallel-safe test: read-only page interaction."""
        driver.get("https://example.com")
        assert "Example Domain" in driver.title
        print(f"\n[{worker_id}] test_page_title: {driver.title}")

    def test_element_count(self, driver, worker_id):
        """Count elements — parallel safe because it's read-only."""
        driver.get("https://books.toscrape.com")
        wait = WebDriverWait(driver, 10)
        books = wait.until(EC.presence_of_all_elements_located(
            (By.CSS_SELECTOR, "article.product_pod")
        ))
        print(f"\n[{worker_id}] Found {len(books)} books")
        assert len(books) == 20

    def test_url_navigation(self, driver, worker_id, unique_id):
        """Navigation test — unique_id prevents any shared state."""
        driver.get("https://httpbin.org/anything")

        # Log unique test identity for debugging parallel run issues
        print(f"\n[{worker_id}] Test instance ID: {unique_id}")

        wait = WebDriverWait(driver, 10)
        body = wait.until(EC.presence_of_element_located((By.TAG_NAME, "pre")))
        assert body is not None

    def test_multiple_pages(self, driver, worker_id):
        """Navigate through multiple pages in sequence."""
        urls = [
            "https://example.com",
            "https://httpbin.org/status/200",
            "https://books.toscrape.com",
        ]
        for url in urls:
            driver.get(url)
            assert driver.current_url is not None
            print(f"\n[{worker_id}] Visited: {driver.current_url}")


# ─── Cross-Browser Parallel Tests ─────────────────────────────────────────────

@pytest.fixture(params=["chrome"])  # Add "firefox" for real cross-browser
def cross_browser_driver(request):
    """
    Parametrized driver fixture for cross-browser testing.

    With `params=["chrome", "firefox"]` and `-n 4`:
    - pytest generates 2 test variants for each test (chrome, firefox)
    - xdist distributes all variants across 4 workers
    - Result: chrome and firefox tests run in parallel

    Remove comment from firefox param to enable (requires geckodriver/Firefox).
    """
    browser = request.param

    match browser:
        case "chrome":
            options = Options()
            options.add_argument("--headless=new")
            options.add_argument("--no-sandbox")
            options.add_argument("--disable-dev-shm-usage")
            d = webdriver.Chrome(options=options)
        case "firefox":
            from selenium.webdriver.firefox.options import Options as FFOptions
            ff_options = FFOptions()
            ff_options.add_argument("--headless")
            d = webdriver.Firefox(options=ff_options)
        case _:
            raise ValueError(f"Unknown browser: {browser}")

    yield d
    d.quit()


def test_cross_browser_title(cross_browser_driver):
    """
    This test runs on every browser in the params list.

    With cross_browser_driver parametrized with ["chrome", "firefox"],
    and 4 xdist workers: both browser variants run simultaneously.
    """
    cross_browser_driver.get("https://example.com")
    assert "Example" in cross_browser_driver.title


# ─── Demonstrating Unsafe Patterns to Avoid ───────────────────────────────────

class SharedStateExample:
    """
    ANTI-PATTERN: class-level state shared across test instances.

    With xdist, each worker is a separate Python process, so class-level
    variables are isolated per process. BUT within a single worker, class-level
    state IS shared across tests in the same process.

    This creates order-dependent failures when tests assume shared state.
    """

    # WRONG: class-level state
    logged_in_user = None  # Multiple tests might read/write this simultaneously

    def test_login_sets_state(self, driver):
        """WRONG: sets class-level state that other tests depend on."""
        # SharedStateExample.logged_in_user = "admin"  # Don't do this

    def test_uses_state_from_other_test(self, driver):
        """WRONG: depends on state set by test_login_sets_state."""
        # assert SharedStateExample.logged_in_user == "admin"  # Breaks in parallel
        pass


class CorrectPattern:
    """CORRECT: each test creates its own data via fixtures."""

    def test_independent(self, driver, unique_id):
        """Each test is self-contained — safe in any order, safe in parallel."""
        # Use unique_id to create isolated test data
        test_email = f"test-{unique_id}@example.com"
        # ... test logic using test_email ...
        assert "@" in test_email  # Trivial assertion to make test runnable


# ─── pytest.ini config for parallel runs ─────────────────────────────────────

# Place this in pytest.ini or pyproject.toml:
PYTEST_INI_CONTENT = """
[pytest]
# Run 4 parallel workers by default
# addopts = -n 4 --dist=loadfile

# Group related tests together on same worker
# markers must be declared here:
markers =
    smoke: Fast tests, < 5 minutes total
    regression: Full regression suite
    serial: MUST run sequentially (use -n0 for these)
    parallel_safe: Verified safe for parallel execution

# Timeout per test (prevents hung tests blocking workers)
timeout = 60
"""


# ─── Standalone run ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("Run with: pytest 09_parallel_execution.py -n 4 -v")
    print()
    print("xdist distribution modes:")
    print("  -n 4 --dist=load      (default, round-robin)")
    print("  -n 4 --dist=loadfile  (same file → same worker)")
    print("  -n 4 --dist=loadscope (same class → same worker)")
    print()
    print(f"Current worker: {get_worker_id()}")
    print(f"Unique test ID: {uuid.uuid4().hex[:8]}")
