# 03 — Waits & Synchronization

## What Interviewers Ask

- "What is the difference between implicit wait, explicit wait, and fluent wait?"
- "Why is mixing implicit and explicit waits dangerous?"
- "How do you write a custom `ExpectedCondition`?"
- "A test is intermittently failing with `ElementNotInteractableException` — how do you fix it?"

---

## Why Synchronization is the #1 Source of Test Flakiness

Modern web apps are asynchronous. When you click a button:
- JavaScript fires an event
- AJAX/fetch calls the server
- DOM updates asynchronously (React, Vue, Angular re-render)
- Animations run
- New elements appear, existing ones go stale

Your test code is **synchronous by default**. If you try to interact with an element before the browser finishes all of the above, you get intermittent failures — the root cause of most "flaky" tests.

---

## The Three Wait Types

### 1. Implicit Wait

Set once, applies to **every** `find_element` call for the life of the driver.

```python
driver.implicitly_wait(10)  # Wait up to 10s on every find_element call
```

**How it works:** Before raising `NoSuchElementException`, WebDriver polls the DOM for up to N seconds.

**The problem with implicit wait:**
- It applies to ALL finds, including intentional "element should NOT exist" checks — slowing them down
- It interacts badly with explicit waits (see mixing section below)
- **You cannot tune it per-element** — 10s for a fast spinner AND a slow API call is wrong
- The polling interval is browser-dependent and not configurable

```python
# ANTI-PATTERN — setting implicit wait and then also using explicit wait
driver.implicitly_wait(10)
WebDriverWait(driver, 20).until(EC.presence_of_element_located((By.ID, "result")))
# This does NOT wait up to 20s. Behaviour is undefined (see mixing section).
```

### 2. Explicit Wait (use this)

Wait for a **specific condition** on a **specific element** for a **specific duration**.

```python
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.by import By

wait = WebDriverWait(driver, timeout=10)

# Wait for element to be present in DOM
element = wait.until(EC.presence_of_element_located((By.ID, "result")))

# Wait for element to be visible AND interactable
element = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "[data-testid='submit']")))

# Wait for element to disappear
wait.until(EC.invisibility_of_element_located((By.CSS_SELECTOR, ".loading-spinner")))

# Wait for URL to change
wait.until(EC.url_contains("/dashboard"))

# Wait for text to appear
wait.until(EC.text_to_be_present_in_element((By.ID, "status"), "Success"))
```

**Polling interval:** Default is 500ms. `WebDriverWait` polls every 500ms until the condition is True or timeout expires.

### 3. Fluent Wait

`WebDriverWait` is actually a subclass of `FluentWait` but exposes fewer knobs. Use `FluentWait` when you need:
- Custom polling interval (not 500ms)
- Ignore specific exceptions during polling
- Custom message on timeout

```python
from selenium.webdriver.support.wait import WebDriverWait

wait = WebDriverWait(
    driver,
    timeout=30,
    poll_frequency=0.5,          # Poll every 500ms (default)
    ignored_exceptions=[StaleElementReferenceException]  # Retry on stale
)

element = wait.until(EC.element_to_be_clickable((By.ID, "dynamic-btn")))
```

---

## Custom ExpectedConditions

The built-in `EC` conditions cover 80% of cases. For the other 20%, write your own:

```python
from typing import Callable
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.remote.webelement import WebElement

def element_has_css_class(locator: tuple, css_class: str) -> Callable:
    """Custom EC: wait until element has a specific CSS class."""
    def condition(driver: WebDriver) -> WebElement | bool:
        element = driver.find_element(*locator)
        if css_class in element.get_attribute("class").split():
            return element
        return False
    return condition


def element_count_equals(locator: tuple, count: int) -> Callable:
    """Custom EC: wait until exactly N elements match the locator."""
    def condition(driver: WebDriver) -> list[WebElement] | bool:
        elements = driver.find_elements(*locator)
        if len(elements) == count:
            return elements
        return False
    return condition


def ajax_complete() -> Callable:
    """Custom EC: wait until all jQuery AJAX calls are done."""
    def condition(driver: WebDriver) -> bool:
        return driver.execute_script("return jQuery.active === 0")
    return condition


# Usage
wait = WebDriverWait(driver, 10)
active_tab = wait.until(element_has_css_class((By.CSS_SELECTOR, ".tab"), "active"))
rows = wait.until(element_count_equals((By.CSS_SELECTOR, "tr.data-row"), 5))
wait.until(ajax_complete())
```

---

## The Danger of Mixing Implicit and Explicit Waits

This is a favorite interview question because it's counterintuitive.

```python
driver.implicitly_wait(10)  # Global: wait up to 10s on every find_element

# Now use explicit wait for 20 seconds
wait = WebDriverWait(driver, 20)
element = wait.until(EC.presence_of_element_located((By.ID, "slow-element")))
# PROBLEM: WebDriverWait calls find_element internally.
# With implicit wait=10, find_element blocks for up to 10s before returning.
# WebDriverWait then checks if the result is truthy and moves on.
# If element appears at t=7s: implicit wait finds it (correct)
# If element appears at t=13s: implicit wait times out at 10s → exception
#   The explicit wait of 20s is NEVER reached because the inner find_element fails first.
```

**The rule:** Never set `implicitly_wait` if you use `WebDriverWait`. Pick one strategy.

---

## `time.sleep()` — The Nuclear Option

```python
# NEVER do this in production test code
time.sleep(5)
element = driver.find_element(By.ID, "result")
```

Problems:
1. **Too short** — test still fails if network is slow
2. **Too long** — wastes 5s on every run, CI pipeline slows down 
3. **No feedback** — you don't know WHY the test waited
4. **Non-deterministic** — different machines have different speeds

**The only legitimate use of sleep:**
- Rate limiting external API calls in your test setup (not production code)
- Waiting for a non-DOM side effect (e.g., file system, email delivery) with a cap

---

## Waiting for Non-Element Conditions

```python
# Wait for page title
wait.until(EC.title_is("Dashboard - MyApp"))
wait.until(EC.title_contains("Dashboard"))

# Wait for alert
wait.until(EC.alert_is_present())

# Wait for frame
wait.until(EC.frame_to_be_available_and_switch_to_it((By.NAME, "iframe1")))

# Wait for number of windows
wait.until(EC.number_of_windows_to_be(2))

# Wait for URL
wait.until(EC.url_to_be("https://example.com/success"))
wait.until(EC.url_matches(r".*\/dashboard\/\d+"))  # regex

# Custom: wait for JavaScript condition
wait.until(lambda driver: driver.execute_script("return document.readyState") == "complete")
```

---

## Page Load Strategy

Controls how Selenium handles page loading after navigation commands.

```python
from selenium.webdriver.chrome.options import Options

options = Options()

# normal (default) — wait until document.readyState == "complete"
options.page_load_strategy = "normal"

# eager — wait until "interactive" (DOM ready, images may not be loaded)
options.page_load_strategy = "eager"

# none — return immediately after navigation starts
options.page_load_strategy = "none"

# Use "none" with explicit waits for SPAs that never fully "complete":
options.page_load_strategy = "none"
driver = webdriver.Chrome(options=options)
driver.get("https://app.example.com")
WebDriverWait(driver, 10).until(
    EC.presence_of_element_located((By.CSS_SELECTOR, "[data-testid='app-loaded']"))
)
```

---

## Gotchas & Common Mistakes

| Mistake | Impact | Fix |
|---------|--------|-----|
| `time.sleep()` everywhere | Slow, unreliable tests | Use explicit waits with proper conditions |
| Mixing implicit + explicit | Undefined wait behavior, hard-to-debug timeouts | Pick one strategy per test suite |
| `presence_of_element_located` for clicks | Element in DOM but not visible/clickable | Use `element_to_be_clickable` |
| Not waiting for spinners to disappear | Clicks intercepted by loading overlay | Wait for overlay `invisibility_of_element` |
| Default 500ms poll for fast operations | Unnecessary 500ms delay | Use `poll_frequency=0.1` for fast-loading elements |
| Short global timeout | Random failures in slow CI | Tune timeout per operation, not globally |

---

## Interview Questions on This Topic

**Q1: What's the difference between implicit and explicit wait?**  
A: Implicit wait is a global setting applied to every `find_element` call — it tells WebDriver to poll the DOM for up to N seconds before raising `NoSuchElementException`. Explicit wait (`WebDriverWait`) waits for a specific condition on a specific element with a specific timeout. Explicit waits are preferred because they're targeted, configurable per scenario, and support complex conditions like "element must be clickable" or "text must contain X".

**Q2: Why is mixing implicit and explicit waits dangerous?**  
A: `WebDriverWait` internally calls `find_element`. If implicit wait is set, `find_element` blocks until its own timeout before returning. This means your explicit wait timeout is effectively overridden by the implicit timeout — if the implicit wait expires first, the explicit wait never gets to retry. This creates unpredictable wait durations and is documented as undefined behavior in the Selenium spec.

**Q3: How do you write a custom `ExpectedCondition`?**  
A: An `ExpectedCondition` is just a callable that takes a WebDriver and returns a truthy value (element, list, True) when the condition is met, or falsy (False, None) when not yet met. `WebDriverWait.until()` calls it repeatedly. You create one as a closure: an outer function takes parameters, returns an inner function (closure) that takes `driver` and does the actual check.

**Q4: A test fails intermittently with `ElementNotInteractableException`. How do you diagnose it?**  
A: This usually means the element exists in DOM but is hidden, behind a loading overlay, or being animated. Steps: (1) Add a wait for the loading overlay to disappear. (2) Use `element_to_be_clickable` instead of `presence_of_element_located`. (3) Check if an animation (CSS transition) is running. (4) Scroll the element into view first. (5) If still failing, check if a modal or tooltip is intercepting clicks.

**Q5: When is `time.sleep()` acceptable in tests?**  
A: Almost never. The only defensible cases are: waiting for non-browser side effects with no observable DOM signal (e.g., email delivery, async background jobs — and even then, poll with a retry loop instead of sleeping). Never use it as a substitute for proper synchronization. If you find yourself reaching for `sleep`, it's a signal to write a more specific `ExpectedCondition`.
