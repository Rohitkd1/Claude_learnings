# 07 — Exception Handling & Recovery Patterns

## What Interviewers Ask

- "What causes `StaleElementReferenceException` and how do you fix it?"
- "How do you implement a retry mechanism for flaky Selenium interactions?"
- "What is the exception hierarchy in Selenium?"
- "What's the difference between `NoSuchElementException` and `ElementNotVisibleException`?"

---

## Selenium Exception Hierarchy

```
WebDriverException
├── InvalidArgumentException
├── SessionNotCreatedException
├── NoSuchDriverException              # Selenium Manager failed
├── WebDriverException
│   ├── InvalidSelectorException       # Malformed locator
│   ├── NoSuchElementException         # Element not found in DOM
│   ├── NoSuchFrameException           # Frame doesn't exist
│   ├── NoSuchWindowException          # Window handle invalid
│   ├── ElementNotInteractableException
│   │   ├── ElementNotVisibleException # Element in DOM but display:none
│   │   └── ElementNotSelectableException
│   ├── StaleElementReferenceException # DOM node was replaced/destroyed
│   ├── ElementClickInterceptedException # Another element on top
│   ├── MoveTargetOutOfBoundsException # Coordinate outside viewport
│   ├── TimeoutException               # WebDriverWait timed out
│   ├── JavascriptException            # JS execution failed
│   └── UnexpectedAlertPresentException # Unexpected dialog appeared
└── InvalidCookieDomainException
```

---

## `StaleElementReferenceException` — The Most Common Interview Topic

### Why it happens
When you call `find_element()`, Selenium returns an element reference (a handle). If the DOM is modified between the `find_element()` and the subsequent interaction call, the original DOM node is gone — the reference is stale.

**Common triggers:**
1. AJAX response updates the section of the page containing the element
2. React/Vue/Angular re-renders the component (even if visually identical)
3. Page navigation (full reload) between find and use
4. A background interval timer updates the DOM
5. An animation replaces or removes elements

### Fix Pattern 1: Re-fetch on stale
```python
from selenium.common.exceptions import StaleElementReferenceException

def safe_click(driver, locator: tuple, max_attempts: int = 3):
    """Click an element, re-fetching if it goes stale."""
    for attempt in range(max_attempts):
        try:
            element = driver.find_element(*locator)
            element.click()
            return
        except StaleElementReferenceException:
            if attempt == max_attempts - 1:
                raise
            # Element went stale — re-fetch next iteration

safe_click(driver, (By.ID, "dynamic-button"))
```

### Fix Pattern 2: FluentWait with StaleElementReferenceException ignored
```python
from selenium.webdriver.support.wait import WebDriverWait
from selenium.common.exceptions import StaleElementReferenceException

wait = WebDriverWait(
    driver,
    timeout=10,
    poll_frequency=0.5,
    ignored_exceptions=[StaleElementReferenceException]
)
element = wait.until(EC.element_to_be_clickable((By.ID, "dynamic-button")))
element.click()
```

### Fix Pattern 3: Never store elements across page changes
```python
# WRONG — storing element across navigation
login_btn = driver.find_element(By.ID, "login-btn")
driver.find_element(By.ID, "username").send_keys("user")  # This might trigger a DOM update
login_btn.click()  # Stale if DOM was modified between storing and clicking

# CORRECT — find immediately before use
driver.find_element(By.ID, "username").send_keys("user")
driver.find_element(By.ID, "login-btn").click()  # Fresh find
```

---

## Retry Decorator Pattern

```python
import time
import functools
from selenium.common.exceptions import (
    StaleElementReferenceException,
    ElementClickInterceptedException,
    NoSuchElementException,
)

def retry_on_exception(
    max_attempts: int = 3,
    delay: float = 0.5,
    exceptions: tuple = (StaleElementReferenceException,)
):
    """Decorator to retry a function on specified exceptions."""
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None
            for attempt in range(max_attempts):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if attempt < max_attempts - 1:
                        time.sleep(delay * (attempt + 1))  # Exponential-ish backoff
            raise last_exception
        return wrapper
    return decorator


class BasePage:
    def __init__(self, driver):
        self.driver = driver

    @retry_on_exception(max_attempts=3, exceptions=(StaleElementReferenceException,))
    def click(self, locator: tuple):
        element = self.driver.find_element(*locator)
        element.click()

    @retry_on_exception(
        max_attempts=3,
        exceptions=(StaleElementReferenceException, ElementClickInterceptedException)
    )
    def safe_click(self, locator: tuple):
        wait = WebDriverWait(self.driver, 5)
        element = wait.until(EC.element_to_be_clickable(locator))
        element.click()
```

---

## `NoSuchElementException` vs `ElementNotInteractableException`

```python
# NoSuchElementException — element is NOT in the DOM at all
try:
    driver.find_element(By.ID, "missing-element")
except NoSuchElementException:
    print("Element not in DOM")

# ElementNotInteractableException — element IS in DOM but can't be interacted with
# (display:none, visibility:hidden, behind another element)
element = driver.find_element(By.ID, "hidden-input")
try:
    element.click()
except ElementNotInteractableException:
    print("Element exists but is hidden/disabled")

# To distinguish:
elements = driver.find_elements(By.ID, "target")
if not elements:
    print("Element not in DOM at all")
elif not elements[0].is_displayed():
    print("Element exists but is hidden")
elif not elements[0].is_enabled():
    print("Element exists and visible but is disabled")
```

---

## Handling `TimeoutException`

```python
from selenium.common.exceptions import TimeoutException

try:
    element = WebDriverWait(driver, 10).until(
        EC.element_to_be_clickable((By.ID, "async-button"))
    )
except TimeoutException:
    # Log state for debugging
    driver.save_screenshot("timeout_state.png")
    print(f"Page source excerpt: {driver.page_source[:500]}")
    raise  # Re-raise with added context

# Custom timeout message (Selenium 4)
try:
    WebDriverWait(driver, 10, message="Submit button not clickable after 10s").until(
        EC.element_to_be_clickable((By.ID, "submit-btn"))
    )
except TimeoutException as e:
    print(e.msg)  # Shows custom message
```

---

## `UnexpectedAlertPresentException`

```python
# Triggered when a JavaScript alert appears during normal interaction
try:
    driver.find_element(By.ID, "some-button").click()
    result = driver.find_element(By.ID, "result").text
except UnexpectedAlertPresentException as e:
    alert_text = e.alert_text
    print(f"Unexpected alert appeared: {alert_text}")
    driver.switch_to.alert.accept()
    # Retry the original action

# Proactively handle apps known to show alerts
def click_and_dismiss_alerts(driver, locator):
    for _ in range(3):
        try:
            driver.find_element(*locator).click()
            return
        except UnexpectedAlertPresentException:
            driver.switch_to.alert.accept()
```

---

## Exception Handling in Page Objects (The Right Pattern)

```python
# WRONG — catching too broadly, hiding bugs
class LoginPage:
    def login(self, username, password):
        try:
            self.driver.find_element(By.ID, "user").send_keys(username)
            self.driver.find_element(By.ID, "pass").send_keys(password)
            self.driver.find_element(By.ID, "submit").click()
        except Exception:
            pass  # Never do this — swallows real failures

# CORRECT — let exceptions propagate unless you have a specific recovery
class LoginPage:
    def __init__(self, driver):
        self.driver = driver
        self.wait = WebDriverWait(driver, 10)

    def login(self, username: str, password: str) -> "DashboardPage":
        self.wait.until(EC.element_to_be_clickable((By.ID, "user"))).send_keys(username)
        self.wait.until(EC.element_to_be_clickable((By.ID, "pass"))).send_keys(password)
        self.wait.until(EC.element_to_be_clickable((By.ID, "submit"))).click()
        # Navigate to next page (Page Object returns new Page Object)
        return DashboardPage(self.driver)

    def get_error_message(self) -> str | None:
        """Return error message text, or None if not present."""
        errors = self.driver.find_elements(By.CSS_SELECTOR, ".error-msg")
        return errors[0].text if errors else None
```

---

## `pytest-rerunfailures` for Infrastructure Flakiness

```ini
# pytest.ini or pyproject.toml
[pytest]
addopts = --reruns 2 --reruns-delay 1

# Or per-test
```

```python
import pytest

@pytest.mark.flaky(reruns=3, reruns_delay=2)
def test_dynamic_page_loads():
    """This test interacts with a slow third-party widget — retry up to 3 times."""
    ...
```

> **Warning:** `pytest-rerunfailures` masks real bugs. Use it ONLY for known infrastructure issues (network, CI environment), not for test logic bugs. Always investigate why a test is flaky before adding reruns.

---

## Gotchas & Common Mistakes

| Mistake | Impact | Fix |
|---------|--------|-----|
| `except Exception: pass` in page objects | Hides real failures, false positives | Only catch specific, recoverable exceptions |
| Catching `StaleElementReferenceException` without re-fetching | Still stale on retry | Re-find the element inside the catch block |
| Treating every failure as "maybe flaky" | Hides bugs | Only retry on proven intermittent exceptions (stale, click intercepted) |
| No screenshot on failure | Hard to debug CI failures | Add screenshot in `conftest.py` fixture teardown |
| `driver.quit()` in test body (not teardown) | Leaves driver open if test fails before quit | Always quit in `finally` or pytest fixture teardown |

---

## Interview Questions on This Topic

**Q1: What is `StaleElementReferenceException` and how do you handle it?**  
A: It occurs when an element reference obtained from `find_element()` becomes invalid because the DOM node it pointed to was destroyed or replaced (by a re-render, AJAX update, or navigation). Fix: (1) Re-fetch the element inside the retry loop. (2) Use `FluentWait` with `StaleElementReferenceException` in `ignored_exceptions`. (3) Never store element references across operations that might modify the DOM.

**Q2: How do you implement a robust retry mechanism in a Page Object?**  
A: Write a decorator `@retry_on_exception(max_attempts=3, exceptions=(StaleElementReferenceException,))` that retries the decorated method on specified exceptions with exponential backoff. Apply it to interaction methods in `BasePage`. This way all page objects inherit retry behavior without duplicating logic.

**Q3: How do you distinguish between an element that doesn't exist vs. one that exists but is hidden?**  
A: Use `find_elements` (returns empty list for missing, not an exception). If the list is non-empty, check `element.is_displayed()` for visibility and `element.is_enabled()` for interactability. `NoSuchElementException` = not in DOM. `ElementNotInteractableException` = in DOM but hidden/covered. `ElementClickInterceptedException` = in DOM and visible, but another element is in front.

**Q4: When is it acceptable to catch `Exception` broadly in Selenium tests?**  
A: Almost never. The only valid case is at the test framework level (e.g., a `conftest.py` hook that takes a screenshot on any failure). In page objects and test code, always catch specific exceptions. Broad `except` clauses hide bugs and create false positives.
