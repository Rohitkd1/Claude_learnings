# 12 — Best Practices & Anti-Patterns

## What Interviewers Ask

- "What makes a Selenium test suite maintainable?"
- "You inherit a test suite with 40% flakiness. How do you approach fixing it?"
- "What is the test pyramid and where do Selenium tests fit?"
- "What are the top 5 anti-patterns you've seen in Selenium test suites?"

---

## The Test Pyramid and Selenium's Place

```
         ▲
        /E2E\           Selenium lives here — expensive, slow, brittle
       /─────\          Use sparingly: critical user journeys only
      /Integration\     API tests — faster, more stable
     /─────────────\
    /   Unit Tests   \  Fast, numerous, cheap — the foundation
   /─────────────────\
```

**Guideline:** If a behavior can be tested at a lower level, test it there.  
Selenium tests should cover **user journeys**, not individual functions.

---

## Top 10 Anti-Patterns

### 1. `time.sleep()` Everywhere
```python
# BAD
driver.click("#submit")
time.sleep(3)  # Hope for the best
assert driver.find_element(By.ID, "result").text == "Success"

# GOOD
driver.click("#submit")
WebDriverWait(driver, 10).until(
    EC.text_to_be_present_in_element((By.ID, "result"), "Success")
)
```

### 2. Storing Elements Across Operations
```python
# BAD — element may go stale
submit = driver.find_element(By.ID, "submit")
fill_in_form()  # May trigger DOM update
submit.click()  # StaleElementReferenceException

# GOOD — find immediately before use
fill_in_form()
driver.find_element(By.ID, "submit").click()
```

### 3. Hardcoded Waits Based on Hope
```python
# BAD
WebDriverWait(driver, 30).until(...)  # Why 30? Nobody knows. Slows CI.

# GOOD — environment-aware timeouts
TIMEOUT = int(os.getenv("SELENIUM_TIMEOUT", "10"))
WebDriverWait(driver, TIMEOUT).until(...)
```

### 4. Test Interdependence
```python
# BAD — tests must run in order
def test_1_create_user():    # Other tests depend on user created here
def test_2_update_user():    # Fails if test_1 didn't run
def test_3_delete_user():    # Fails if test_2 didn't run

# GOOD — each test is independent
def test_update_user(driver, created_user):  # Fixture creates its own user
def test_delete_user(driver, created_user):  # Same fixture — independent
```

### 5. No Driver Cleanup
```python
# BAD — chromedriver processes accumulate
def test_login():
    driver = webdriver.Chrome()
    driver.get(url)
    # ... test ...
    # Forgot driver.quit() — process leaks on failure

# GOOD — always use fixtures with teardown
@pytest.fixture
def driver():
    d = webdriver.Chrome()
    yield d
    d.quit()  # Runs even if test fails
```

### 6. Locators in Tests (Not Page Objects)
```python
# BAD — locator in test
def test_login(driver):
    driver.find_element(By.XPATH, "//input[@id='user']").send_keys("admin")
    driver.find_element(By.XPATH, "//input[@id='pass']").send_keys("pass")
    driver.find_element(By.XPATH, "//button[@type='submit']").click()

# GOOD — locators in page object
def test_login(driver, login_page):
    login_page.login("admin", "pass")
```

### 7. Brittle Locators
```python
# BAD — fragile locators
driver.find_element(By.XPATH, "//div[3]/div[2]/span/button")  # Position-based
driver.find_element(By.CSS_SELECTOR, ".btn.btn-primary.ml-3")  # Styling-dependent
driver.find_element(By.ID, "react-select-3-input")  # Auto-generated

# GOOD — stable locators
driver.find_element(By.CSS_SELECTOR, "[data-testid='login-btn']")
driver.find_element(By.ID, "stable-semantic-id")
```

### 8. Not Handling Popups/Banners
```python
# BAD — test fails because cookie banner covers button
def test_checkout(driver):
    driver.find_element(By.ID, "add-to-cart").click()  # ElementClickInterceptedException

# GOOD — dismiss known banners in setup
@pytest.fixture(autouse=True)
def dismiss_cookie_banner(driver):
    """Dismiss cookie consent banner if present."""
    try:
        banner = WebDriverWait(driver, 3).until(
            EC.element_to_be_clickable((By.ID, "accept-cookies"))
        )
        banner.click()
    except TimeoutException:
        pass  # No banner — that's fine
```

### 9. No Screenshots on Failure
```python
# In conftest.py — add screenshot capture
@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    setattr(item, f"rep_{rep.when}", rep)

@pytest.fixture(autouse=True)
def screenshot_on_failure(request, driver):
    yield
    if request.node.rep_call.failed:
        test_name = request.node.name.replace("/", "_")
        driver.save_screenshot(f"screenshots/{test_name}.png")
```

### 10. Hardcoded Environment URLs
```python
# BAD
driver.get("https://staging.example.com/login")  # Fails in prod, local, CI

# GOOD — environment-configurable
@pytest.fixture(scope="session")
def base_url():
    return os.getenv("BASE_URL", "https://staging.example.com")

def test_login(driver, base_url):
    driver.get(f"{base_url}/login")
```

---

## Diagnosing Flaky Tests

### The Flakiness Investigation Framework

```
Step 1: Quantify — What % of the time does it fail? Is it consistent?
Step 2: Isolate — Does it fail in isolation, or only in suite?
Step 3: Categorize — Infrastructure, synchronization, data, or code bug?
Step 4: Reproduce — Make it fail deterministically
Step 5: Fix — Address root cause, not symptoms
```

### Common Root Causes

| Symptom | Root Cause | Fix |
|---------|-----------|-----|
| Fails only in CI | Different browser size, missing data | Set window size; fix test data setup |
| Fails when suite runs fast | Missing waits | Add explicit waits |
| Fails after other tests | Shared state / test order dependency | Make tests independent |
| `StaleElementReferenceException` | DOM re-renders between find and use | Re-fetch on stale; FluentWait |
| `ElementClickInterceptedException` | Overlay covering target | Wait for overlay to disappear |
| Fails at night (CI scheduled runs) | Time-based data, session expiry | Use fixed test data; refresh sessions |
| Fails for specific data only | Edge case not handled | Add data-driven test for that case |

---

## Test Design Principles

### 1. Each Test Should Have One Reason to Fail

```python
# BAD — tests multiple things, unclear failure
def test_user_flow(driver):
    login(driver)            # Could fail
    create_item(driver)      # Could fail
    edit_item(driver)        # Could fail
    delete_item(driver)      # Could fail
    logout(driver)           # Could fail

# GOOD — focused tests (but still realistic journeys)
def test_login_success(driver): ...
def test_create_item(authenticated_driver): ...
def test_delete_item(authenticated_driver, created_item): ...
```

### 2. Test Data Independence

```python
# Each test creates its own data, never assumes prior state
@pytest.fixture
def created_item(api_client, authenticated_user):
    """Create a test item via API (faster than UI), yield its ID, clean up after."""
    item = api_client.create_item({"name": f"item-{uuid.uuid4().hex[:6]}"})
    yield item
    api_client.delete_item(item["id"])  # Always clean up
```

### 3. Use the API for Setup, UI for Testing

```python
# Slow: Create user via UI (5-10 clicks)
# Fast: Create user via API (1 POST request)
# Test: Only the UI behavior you need to verify

@pytest.fixture
def logged_in_driver(driver, base_url):
    """Log in via API to get cookie, inject into driver — skip login UI."""
    session_cookie = api_login("admin@example.com", "password")
    driver.get(base_url)
    driver.add_cookie({"name": "session", "value": session_cookie})
    driver.refresh()
    return driver
```

---

## CI/CD Integration Checklist

```
□ Headless mode enabled by default in CI (HEADLESS=true env var)
□ Window size explicitly set (--window-size=1920,1080)
□ Screenshots saved as CI artifacts on failure
□ Test timeouts configured (pytest timeout plugin)
□ Parallel execution configured (-n auto or -n 4)
□ Retry on failure for known infrastructure issues (--reruns 2)
□ Grid or standalone Docker for cross-browser
□ Test report generated (pytest-html or allure)
□ Tests fail fast on setup errors (don't run 100 tests if app is down)
□ Separate smoke suite for quick validation
```

---

## Gotchas & Common Mistakes (Meta Level)

| Mistake | Impact | Fix |
|---------|--------|-----|
| Testing implementation, not behavior | Tests break on refactors | Test what the user sees and does |
| 100% UI test coverage | Extremely slow, expensive | Use test pyramid; unit/integration for most coverage |
| No review process for new tests | Anti-patterns accumulate | PR reviews include test quality |
| Treating flaky tests as "just flaky" | Masks real bugs | Investigate every flaky test; add to known-flaky registry |
| No tagging/marking | Can't run subset of tests | Use markers: `smoke`, `regression`, `slow` |

---

## Interview Questions on This Topic

**Q1: You inherit a test suite where 40% of tests are flaky. How do you approach it?**  
A: Systematic triage: (1) Run the suite 5 times and categorize failures as consistently-failing vs intermittent. (2) Group intermittent failures by error type — `StaleElement`, `Timeout`, `ClickIntercepted`, etc. (3) Fix the most common error type first (likely missing waits). (4) Isolate tests that fail only when run in suite — these have test interdependencies. (5) Check if CI-specific failures differ from local — often environment differences (window size, performance). (6) Quarantine truly flaky tests with `@pytest.mark.flaky` temporarily, but file tickets and fix within the sprint.

**Q2: What is the test pyramid and how does it guide Selenium test coverage?**  
A: The test pyramid says: write many unit tests (fast, cheap), fewer integration tests (slower, more realistic), and even fewer E2E tests (slow, expensive, brittle). Selenium sits at the E2E layer. Use it only for critical user journeys that can't be tested at lower levels — checkout flow, login, critical integrations. Everything else (business logic, API contracts, component behavior) should live in faster, more reliable layers below.

**Q3: What are the top 5 Selenium anti-patterns you've encountered?**  
A: (1) `time.sleep()` — use explicit waits. (2) Tests that depend on other tests running first — make each test independent. (3) Locators in test methods — move to page objects. (4) No driver cleanup — always use fixtures with `yield/quit`. (5) Hardcoded URLs and timeouts — use environment variables. These five account for the vast majority of maintenance burden in Selenium suites.

**Q4: How do you ensure your Selenium tests integrate well with CI/CD?**  
A: (1) Headless by default (controlled by env var). (2) Fixed window size for consistent rendering. (3) Screenshots on failure saved as CI artifacts. (4) Parallel execution to stay under a time budget. (5) Smoke tests as a fast gate (<5 min) for every PR. (6) Full regression only on merge or scheduled. (7) Test reports published to a dashboard. (8) Notifications on failure to the team, not just the PR author.
