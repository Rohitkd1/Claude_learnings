# Selenium Framework & Scenario Solutions

Solutions for framework design and scenario-based questions.

---

## Framework Design Solution 1: Framework from Scratch

### Recommended Structure

```
tests/
├── conftest.py                  # Root: driver fixture, hooks, base config
├── pytest.ini                   # Markers, addopts, log settings
├── requirements.txt
├── README.md
│
├── pages/                       # Page Objects
│   ├── base_page.py
│   ├── login_page.py
│   ├── dashboard_page.py
│   └── components/              # Reusable component objects
│       ├── nav_bar.py
│       ├── data_table.py
│       └── modal_dialog.py
│
├── tests/
│   ├── auth/
│   │   ├── test_login.py
│   │   └── test_logout.py
│   ├── dashboard/
│   │   └── test_dashboard.py
│   └── settings/
│       └── test_profile.py
│
├── fixtures/                    # Test data factories
│   ├── users.py
│   └── products.py
│
├── utils/
│   ├── waits.py                 # Custom expected conditions
│   ├── screenshot.py            # Screenshot utilities
│   └── api_client.py            # API calls for fixture setup/teardown
│
└── reports/                     # Generated artifacts (gitignored)
    ├── screenshots/
    └── allure-results/
```

### Week 1 Priorities
1. `conftest.py` with driver fixture (headless, screenshot on failure)
2. `BasePage` with safe `find()`, `click()`, `type()` methods
3. 3–5 smoke tests for the critical path (login → dashboard → key feature)
4. CI pipeline running those 5 tests on every PR

### Week 4 Priorities
1. Full POM for all major pages
2. Parallel execution (pytest-xdist + function-scoped drivers)
3. Test data fixtures via API
4. Allure reporting with failure screenshots

### Measuring Success
- Defect escaped to production that automation would have caught → 0
- Flakiness rate < 2%
- Suite runtime < 15 minutes
- New developer can add a test within 30 minutes of onboarding

---

## Framework Design Solution 3: Flaky Test Mitigation

### Step 1: Measure First

```python
# Run suite 10 times, count pass/fail per test
# Mark tests with flakiness rate > 10% as @pytest.mark.flaky

# In pytest.ini:
# markers =
#     flaky: Known flaky test — under investigation
```

Tools: `pytest-rerunfailures` (auto-retry), `pytest-flakefinder` (runs each test N times).

### Common Root Causes

| Cause | Symptom | Fix |
|-------|---------|-----|
| `time.sleep()` too short | Passes fast machines, fails slow CI | Replace with explicit wait |
| `time.sleep()` too long | Slow, but still flaky under load | Replace with explicit wait |
| Shared test data | Passes alone, fails in parallel | UUID-unique test data per test |
| Implicit + explicit waits mixed | Random timeouts | Remove implicit waits |
| Animation not complete | Click misses, wrong element | Wait for CSS `transition` to end |
| Window/viewport size | Element off-screen in CI | Set `--window-size=1920,1080` |
| Race condition in setup | First run fails, retry passes | Polling wait in fixture |

### Auto-Retry Policy

```python
# pytest.ini — retry only if explicitly marked
# NOT: retries=3 globally (hides flakiness, slows suite)

@pytest.mark.flaky(reruns=2, reruns_delay=1)
def test_known_flaky_checkout():
    ...
```

**Never retry**: tests that write to a database (creates duplicates), tests that send emails.

### Quarantine Strategy
1. Mark with `@pytest.mark.quarantine` immediately when identified
2. Exclude from blocking CI: `pytest -m "not quarantine"`
3. Run quarantined tests separately, non-blocking
4. Fix within 2 sprints or delete the test

---

## Scenario Solution 1: Flaky Login Test

### Diagnosis Checklist (in order)

1. **Check CI screenshot**: Is the page loading at all? Is the login form visible?
2. **Headless window size**: Default headless Chrome is 800×600 — add `--window-size=1920,1080`
3. **Check if element is covered**: `ElementClickInterceptedException` at this phase? Cookie banner, overlay?
4. **CI CPU/memory**: `--no-sandbox`, `--disable-dev-shm-usage`, `shm_size: "2gb"` in Docker
5. **Timing**: Is the form interactive? Use `EC.element_to_be_clickable`, not `presence_of_element_located`
6. **Network latency**: CI network to staging is slower — increase timeouts in CI

### Fix (most common cause)

```python
# BAD: checks existence but not interactability
username = driver.find_element(By.ID, "username")

# GOOD: waits for element to be clickable
username = WebDriverWait(driver, 15).until(
    EC.element_to_be_clickable((By.ID, "username"))
)

# BAD: assumes button is immediately clickable after form fill
driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()

# GOOD: wait for button to be enabled (it may be disabled until form is valid)
submit = WebDriverWait(driver, 10).until(
    EC.element_to_be_clickable((By.CSS_SELECTOR, "button[type='submit']:not([disabled])"))
)
submit.click()
```

---

## Scenario Solution 4: File Upload

### Standard HTML Input

```python
import os
from selenium.webdriver.common.by import By

def upload_file(driver, input_locator, file_path: str) -> None:
    """
    For <input type="file"> elements.
    
    DO NOT click the input — it opens OS file picker.
    DO use send_keys() with the absolute file path.
    """
    file_input = driver.find_element(*input_locator)
    
    # Make visible if hidden (common for styled file inputs)
    driver.execute_script("arguments[0].style.display = 'block';", file_input)
    
    file_input.send_keys(os.path.abspath(file_path))
    # No need to press Enter or click — send_keys triggers the upload
```

### Dropzone / Drag-and-Drop Upload (no input element)

```python
def upload_via_dropzone(driver, dropzone_locator, file_path: str) -> None:
    """
    For custom dropzone components that don't use <input type="file">.
    Creates a file input, attaches it to the DOM, and simulates drop.
    """
    absolute_path = os.path.abspath(file_path)
    
    # JavaScript: create a hidden file input, trigger file selection
    js = """
    var input = document.createElement('input');
    input.type = 'file';
    input.style.display = 'none';
    document.body.appendChild(input);
    return input;
    """
    file_input = driver.execute_script(js)
    file_input.send_keys(absolute_path)
    
    # Then trigger drop event on the dropzone with the file
    dropzone = driver.find_element(*dropzone_locator)
    js_drop = """
    var dt = new DataTransfer();
    dt.items.add(arguments[1].files[0]);
    var event = new DragEvent('drop', {dataTransfer: dt, bubbles: true});
    arguments[0].dispatchEvent(event);
    """
    driver.execute_script(js_drop, dropzone, file_input)
```

---

## Scenario Solution 5: Testing Behind Authentication

### Cookie Injection (fastest approach)

```python
@pytest.fixture(scope="session")
def auth_cookies(api_client):
    """Get auth cookies once via API — reuse across all tests."""
    response = api_client.post("/auth/login", json={
        "username": "test@example.com",
        "password": os.environ["TEST_PASSWORD"]
    })
    return response.cookies.get_dict()


@pytest.fixture
def authenticated_driver(driver, auth_cookies):
    """Driver pre-authenticated via cookie injection."""
    # Must navigate first — cookies are domain-scoped
    driver.get("https://app.example.com")
    
    for name, value in auth_cookies.items():
        driver.add_cookie({"name": name, "value": value, "domain": ".example.com"})
    
    driver.refresh()  # Force the app to read the new cookies
    return driver
```

**When to use real login**: Tests specifically about the login flow, MFA, session expiry, logout.

### localStorage Injection

```python
def inject_auth_token(driver, token: str) -> None:
    """Inject JWT into localStorage — for SPA apps that use localStorage."""
    driver.get("https://app.example.com")
    driver.execute_script(f"localStorage.setItem('auth_token', '{token}');")
    driver.refresh()
```

---

## Scenario Solution 7: Dynamic CSS Class Names

### Immediate Actions

```python
# FRAGILE: generated class names
driver.find_element(By.CSS_SELECTOR, ".abc123__button")

# RESILIENT: semantic attributes
driver.find_element(By.CSS_SELECTOR, "[data-testid='submit-button']")
driver.find_element(By.XPATH, "//button[normalize-space(text())='Submit Order']")
driver.find_element(By.XPATH, "//button[@aria-label='Submit your order']")
```

### Conversation with Frontend Team

Request:
1. Add `data-testid` attributes to interactive elements
2. Convention: `data-testid="[component]-[action]"` (e.g., `data-testid="login-submit"`)
3. These attributes NEVER change for styling/refactoring
4. Add to component library as a standard

Short-term workaround (XPath text matching):
```python
# Find by visible text — more resilient than generated class names
button = driver.find_element(
    By.XPATH, 
    "//button[normalize-space(.)='Submit Order']"
)
```

---

## Scenario Solution 13: Drag and Drop (Kanban)

### Root Cause: HTML5 DnD vs. Mouse Events

Selenium's `ActionChains.drag_and_drop()` synthesizes mouse events (mousedown, mousemove, mouseup). Modern DnD libraries (react-beautiful-dnd, Sortable) use HTML5 DnD events (dragstart, dragenter, dragover, drop, dragend). These are different event systems.

### Solution: Simulate Keyboard (Accessibility Alternative)

Many DnD implementations support keyboard: Space to grab, Arrow keys to move, Space to drop. This is often MORE reliable than mouse simulation:

```python
from selenium.webdriver.common.keys import Keys

def drag_with_keyboard(driver, item_locator, direction="right", steps=1):
    """Use keyboard accessibility controls for DnD."""
    item = driver.find_element(*item_locator)
    item.send_keys(Keys.SPACE)  # Grab
    for _ in range(steps):
        item.send_keys(Keys.ARROW_RIGHT if direction == "right" else Keys.ARROW_LEFT)
    item.send_keys(Keys.SPACE)  # Drop
```

### Verification

```python
def verify_card_in_column(driver, card_id: str, expected_column: str) -> None:
    column = driver.find_element(By.CSS_SELECTOR, f"[data-column='{expected_column}']")
    cards = column.find_elements(By.CSS_SELECTOR, "[data-card-id]")
    card_ids = [card.get_attribute("data-card-id") for card in cards]
    assert card_id in card_ids, f"Card {card_id} not found in column '{expected_column}'"
```
