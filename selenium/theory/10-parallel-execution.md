# 10 — Parallel Execution

## What Interviewers Ask

- "How do you run Selenium tests in parallel with pytest?"
- "What are the risks of parallel test execution and how do you mitigate them?"
- "How do you ensure each parallel worker gets its own browser instance?"
- "What is fixture scope and how does it affect parallel execution?"

---

## Why Parallel Execution Matters

A 100-test Selenium suite running sequentially at 30s/test = **50 minutes**.  
The same suite with 4 parallel workers = **~13 minutes**.  
With 10 workers (on Grid) = **~5 minutes**.

For CI pipelines, parallelism is the primary lever for fast feedback.

---

## pytest-xdist Basics

```bash
# Install
pip install pytest-xdist

# Run with N parallel workers (processes, not threads)
pytest -n 4                    # 4 workers
pytest -n auto                 # Workers = CPU count
pytest -n 2 --dist=loadfile   # Tests in same file run on same worker
```

### Distribution modes

```bash
# load (default) — distribute tests as workers become available
pytest -n 4 --dist=load

# loadfile — tests in the same file run on the same worker
# Use this when tests in a file share state (e.g., database)
pytest -n 4 --dist=loadfile

# loadscope — tests in the same module/class run on the same worker
pytest -n 4 --dist=loadscope

# no — disable distribution (run sequentially)
pytest -n 0
```

---

## The Critical Rule: Each Worker Must Have Its Own Driver

With `-n 4`, pytest-xdist spawns 4 separate Python processes. Each needs its own WebDriver instance.

```python
# conftest.py

import pytest
from selenium import webdriver

# WRONG — session-scoped driver with parallel tests
# session scope means ONE driver shared across all tests on ONE worker
# But with xdist, "session" = per worker process. This is ok.
# The danger is class or module scope:

@pytest.fixture(scope="class")
def driver():
    # If tests in the same class run on different workers (with load distribution),
    # this class-scoped driver will cause WebDriver errors.
    d = webdriver.Chrome()
    yield d
    d.quit()

# CORRECT — function scope: each test gets a fresh driver
@pytest.fixture(scope="function")
def driver(request):
    """Each test function gets its own Chrome instance."""
    options = webdriver.ChromeOptions()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    
    d = webdriver.Chrome(options=options)
    d.set_window_size(1920, 1080)
    
    yield d
    
    # Screenshot on failure
    if hasattr(request.node, "rep_call") and request.node.rep_call.failed:
        d.save_screenshot(f"screenshots/{request.node.name}.png")
    
    d.quit()  # Always quit in teardown

@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Hook to capture test result for screenshot on failure."""
    outcome = yield
    rep = outcome.get_result()
    setattr(item, f"rep_{rep.when}", rep)
```

---

## Thread Safety in Page Objects

With parallel processes (xdist uses processes, not threads), Python's GIL is not a concern. But shared **external** resources are:

```python
# DANGEROUS — sharing state across tests
class TestLoginFlow:
    logged_in_user = None  # Class-level state — shared across tests in same process
    
    def test_login(self):
        # This modifies class-level state — dangerous in parallel
        TestLoginFlow.logged_in_user = "admin"
    
    def test_dashboard(self):
        assert TestLoginFlow.logged_in_user == "admin"  # May fail if order changes

# SAFE — each test is self-contained
def test_login(driver, base_url):
    driver.get(f"{base_url}/login")
    # ... login and assert locally ...

def test_dashboard(driver, base_url, logged_in_session):
    driver.get(f"{base_url}/dashboard")
    # ... assert locally ...
```

### Shared External Resources

| Resource | Problem | Solution |
|----------|---------|---------|
| Test database | Tests pollute each other's data | Use unique data per test (faker), or transaction rollback |
| Test accounts | Two tests login as same user simultaneously | Create unique user per test, or use separate test accounts per worker |
| File system | Concurrent writes to same file | Use temp dirs with unique names (`tmp_path` pytest fixture) |
| Ports | Multiple test servers on same port | Use random available ports |
| Screenshots | Same filename | Include `request.node.nodeid` in filename |

---

## Unique Test Data with Parallel Execution

```python
import uuid
from faker import Faker

fake = Faker()

@pytest.fixture
def unique_user():
    """Generate a unique user for each test — avoids conflicts in parallel runs."""
    worker_id = os.environ.get("PYTEST_XDIST_WORKER", "main")
    return {
        "email": f"test-{uuid.uuid4().hex[:8]}@example.com",
        "username": f"user_{uuid.uuid4().hex[:8]}",
        "password": "TestPass123!",
        "worker": worker_id
    }
```

---

## Worker-Based Configuration

```python
# conftest.py
import os

@pytest.fixture(scope="session")
def worker_id():
    """Returns the xdist worker ID (e.g., 'gw0', 'gw1') or 'main' if not parallel."""
    return os.environ.get("PYTEST_XDIST_WORKER", "main")

@pytest.fixture(scope="session")
def base_url(worker_id):
    """Different workers can target different environments or ports."""
    base = os.getenv("BASE_URL", "http://localhost:8000")
    # If running multiple app instances for isolation:
    port_map = {"gw0": 8001, "gw1": 8002, "gw2": 8003, "gw3": 8004}
    if worker_id in port_map:
        return f"http://localhost:{port_map[worker_id]}"
    return base
```

---

## pytest.ini Configuration for Parallel Runs

```ini
[pytest]
# Default to 4 parallel workers
addopts = -n auto --dist=loadfile

# Markers
markers =
    smoke: Fast smoke tests (run in every build)
    regression: Full regression suite
    serial: Must not run in parallel (use with -n0)

# Timeout per test (prevents hung tests blocking a worker)
timeout = 60
```

```python
# Mark tests that CANNOT run in parallel
import pytest

@pytest.mark.serial
def test_database_migration():
    """This test modifies the schema — must run alone."""
    ...

# In conftest.py, handle the serial marker
def pytest_collection_modifyitems(items):
    for item in items:
        if "serial" in item.keywords:
            item.add_marker(pytest.mark.xdist_group("serial"))
```

---

## Parallel Execution on Selenium Grid

```python
# conftest.py — Grid-based parallel execution
import pytest
from selenium import webdriver
from selenium.webdriver.common.desired_capabilities import DesiredCapabilities

GRID_URL = "http://selenium-hub:4444"

@pytest.fixture(params=["chrome", "firefox"])
def driver(request):
    """Cross-browser parallel execution via Grid."""
    browser = request.param
    
    match browser:
        case "chrome":
            options = webdriver.ChromeOptions()
        case "firefox":
            options = webdriver.FirefoxOptions()
        case _:
            raise ValueError(f"Unsupported browser: {browser}")
    
    d = webdriver.Remote(command_executor=GRID_URL, options=options)
    yield d
    d.quit()
```

---

## Gotchas & Common Mistakes

| Mistake | Impact | Fix |
|---------|--------|-----|
| Session-scoped driver with `--dist=load` | Tests on different workers can't share driver | Use function scope; session scope per worker is safe with xdist |
| Shared test user accounts | Login conflicts between parallel tests | Create unique users per test with UUID-based emails |
| Hardcoded screenshot filenames | Files overwritten by parallel workers | Use `request.node.nodeid` in filename (unique per test) |
| Shared ports for test servers | `Address already in use` | Dynamic port allocation per worker |
| `--dist=load` with ordered test dependencies | Test B runs before Test A it depends on | Use `--dist=loadfile` or better: make tests independent |

---

## Interview Questions on This Topic

**Q1: How do you safely run Selenium tests in parallel?**  
A: Use pytest-xdist with `-n auto`. Each worker is a separate Python process, so WebDriver instances are naturally isolated if you use function-scoped `driver` fixtures. The risks are external shared resources: (1) Use unique test data per test (UUID-based emails/usernames). (2) Use temp directories for file operations. (3) Avoid class-level state. (4) Be careful with database state — use transactions or cleanup hooks.

**Q2: What is the difference between xdist's distribution modes?**  
A: `load` distributes tests round-robin as workers become free — maximizes throughput but tests from the same file/class may run on different workers. `loadfile` keeps tests from the same file on the same worker — useful when tests in a file share setup. `loadscope` keeps tests in the same class/module on the same worker — useful for class-scoped fixtures. Choose based on your fixture scope and inter-test dependencies.

**Q3: Can you use session-scoped fixtures with pytest-xdist?**  
A: With xdist, `scope="session"` means "per worker session", not "entire test run". Each worker creates its own session-scoped fixtures independently. If you need truly global setup (e.g., start a test server once for all workers), use `pytest-xdist`'s `xdist_group` marker or scope workarounds. For most Selenium tests, function scope is the right choice.

**Q4: How do you debug a test that passes sequentially but fails in parallel?**  
A: First, check for shared state: class-level variables, global objects, shared test accounts. Then check for race conditions on external resources: database records, file system, ports. Run with `--dist=loadfile` to narrow down if tests in the same file interfere. Add `time.sleep(0)` is not the answer — find the actual shared resource and isolate it per test.
