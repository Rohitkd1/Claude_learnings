# Selenium Coding Challenges

25 hands-on coding problems. Write working Python code for each.
Solutions in: `solutions/coding-solutions.md`

---

## Easy [1–8]

### 1. [Easy] [locators] Basic Element Interaction
**Companies**: Amazon, Walmart

Write a function `fill_login_form(driver, username, password)` that:
- Locates username field by `id="username"`
- Locates password field by `id="password"`
- Locates submit button by `type="submit"`
- Clears each field before typing
- Submits the form
- Returns `True` if the current URL changes after submit

```python
def fill_login_form(driver, username: str, password: str) -> bool:
    # Your code here
    pass
```

---

### 2. [Easy] [waits] Wait for Element to Appear
**Companies**: Microsoft, Spotify

Write a function `wait_for_element(driver, locator, timeout=10)` that:
- Uses `WebDriverWait` and `EC.presence_of_element_located`
- Returns the element if found
- Returns `None` (not raises) if not found within timeout

```python
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

def wait_for_element(driver, locator: tuple, timeout: int = 10):
    # Your code here
    pass
```

---

### 3. [Easy] [navigation] Navigate and Get Title
**Companies**: Various

Write a function `navigate_and_get_title(driver, url: str) -> str` that:
- Navigates to the URL
- Waits until the page title is non-empty (explicit wait)
- Returns the page title

---

### 4. [Easy] [elements] Find All Links on a Page
**Companies**: Various

Write a function `get_all_links(driver) -> list[str]` that:
- Finds all `<a>` elements on the page
- Returns a list of their `href` attribute values
- Skips anchors where `href` is `None` or `"#"` or empty

---

### 5. [Easy] [screenshots] Take a Screenshot of an Element
**Companies**: Various

Write a function `screenshot_element(driver, locator: tuple, filepath: str)` that:
- Finds the element
- Scrolls it into view using JavaScript
- Takes a screenshot of just that element (not the full page)
- Saves to `filepath`

---

### 6. [Easy] [dropdowns] Select Dropdown Option
**Companies**: Various

Write a function `select_by_visible_text(driver, select_locator: tuple, option_text: str)` that:
- Uses `Select` class from `selenium.webdriver.support.ui`
- Selects the option matching `option_text`
- Returns the selected option's value attribute

```python
from selenium.webdriver.support.ui import Select

def select_by_visible_text(driver, select_locator: tuple, option_text: str) -> str:
    # Your code here
    pass
```

---

### 7. [Easy] [alerts] Handle JavaScript Alert
**Companies**: Various

Write a function `accept_alert(driver, timeout: int = 5) -> str` that:
- Waits for an alert to appear (use `EC.alert_is_present()`)
- Gets the alert text
- Accepts (clicks OK)
- Returns the alert text

---

### 8. [Easy] [cookies] Get All Cookies as Dict
**Companies**: Various

Write a function `get_cookies_as_dict(driver) -> dict[str, str]` that:
- Gets all cookies from the current driver session
- Returns a dictionary of `{name: value}`

---

## Medium [9–19]

### 9. [Medium] [stale] Retry on StaleElementReferenceException
**Companies**: Amazon, Shopify

Implement a `retry_find_and_click(driver, locator, max_attempts=3)` function that:
- Tries to find and click the element
- If `StaleElementReferenceException` is raised, waits 0.5s and retries
- Raises the exception if all attempts are exhausted
- Does NOT use `time.sleep` — use explicit waits between attempts

---

### 10. [Medium] [iframes] Handle Nested iFrames
**Companies**: Various

Write a function `click_inside_nested_iframe(driver, outer_frame_locator, inner_frame_locator, button_locator)`:
- Switches to the outer iframe
- Switches to the inner iframe (nested inside outer)
- Clicks the button
- Switches back to the main document (default content)

---

### 11. [Medium] [waits] Custom Expected Condition
**Companies**: Google, Meta

Implement a custom ExpectedCondition `element_text_matches(locator, pattern)` that:
- Finds the element
- Returns the element if its text matches the given regex pattern
- Returns `False` otherwise
- Can be used with `WebDriverWait(driver, 10).until(element_text_matches(...))`

```python
import re

def element_text_matches(locator: tuple, pattern: str):
    # Your code here — returns a callable suitable for WebDriverWait.until()
    pass
```

---

### 12. [Medium] [windows] Handle Multiple Windows
**Companies**: Microsoft, Various

Write a function `switch_to_new_window_and_get_title(driver) -> str`:
- Records the current window handle
- Performs an action that opens a new window (you can assume the new window opens)
- Waits until there are exactly 2 window handles
- Switches to the new (non-current) window
- Returns the new window's title
- Does NOT close the new window

```python
def switch_to_new_window_and_get_title(driver) -> str:
    # Your code here
    pass
```

---

### 13. [Medium] [actions] Drag and Drop
**Companies**: Shopify, Various

Implement `drag_and_drop_by_offset(driver, source_locator, x_offset, y_offset)`:
- Uses ActionChains
- Clicks and holds source element
- Moves by the given offset (not to a target element)
- Releases
- Verifies the element moved (check its location changed)

Also implement a fallback `drag_and_drop_js(driver, source_locator, target_locator)` using JavaScript for when the native method fails.

---

### 14. [Medium] [POM] Page Object for Login Page

Create a `LoginPage` class for a page with:
- `#username` input field
- `#password` input field  
- `button[type="submit"]` — submit button
- `.error-message` — error message displayed on failure

The class should have:
- `login(username, password)` — fills form and submits, returns appropriate page object
- `get_error_message()` — returns error text (empty string if not visible)
- `is_error_displayed()` — boolean
- Locators as class-level constants

---

### 15. [Medium] [fixtures] pytest Driver Fixture
**Companies**: Various

Write a pytest fixture `driver` that:
- Uses `scope="function"` (one driver per test)
- Creates a headless Chrome driver with `--window-size=1920,1080`
- Yields the driver to the test
- Takes a screenshot on failure (using `request.node` to detect failure)
- Quits the driver in teardown

```python
import pytest

@pytest.fixture(scope="function")
def driver(request):
    # Your code here
    pass
```

---

### 16. [Medium] [CDP] Block Network Request with CDP
**Companies**: Google, Meta (advanced)

Write a function `block_analytics_requests(driver)` that:
- Uses Chrome DevTools Protocol
- Enables network interception
- Blocks requests to any URL containing `analytics`, `tracking`, or `telemetry`

```python
def block_analytics_requests(driver) -> None:
    # Your code here — use execute_cdp_cmd
    pass
```

---

### 17. [Medium] [waits] Wait for AJAX Request to Complete
**Companies**: Amazon, Various

Write a function `wait_for_ajax(driver, timeout=30)` that:
- Uses JavaScript to check if jQuery AJAX is complete (`jQuery.active == 0`)
- Falls back to checking `document.readyState == "complete"` if jQuery not present
- Polls with explicit wait until both conditions are met

---

### 18. [Medium] [parametrize] Parametrized Cross-Browser Test

Write a pytest test `test_homepage_title` that:
- Uses `@pytest.mark.parametrize` to run in Chrome and Firefox
- Uses a `browser` fixture that returns the appropriate driver
- Asserts the page title is not empty
- Each parametrized case is independent (separate driver instances)

---

### 19. [Medium] [assertions] Assert Table Data
**Companies**: Various enterprise tools

Write a function `get_table_data(driver, table_locator) -> list[dict]`:
- Finds a `<table>` element
- Reads the header row (`<th>` elements) as column names
- Reads each data row (`<tr>` → `<td>`) as a dictionary with column names as keys
- Returns a list of row dicts

Example output:
```python
[
    {"Name": "Alice", "Age": "30", "Role": "Admin"},
    {"Name": "Bob", "Age": "25", "Role": "User"},
]
```

---

## Hard [20–25]

### 20. [Hard] [parallel] Thread-Safe Driver Factory
**Companies**: Amazon, Large orgs with parallel CI

Implement a `DriverFactory` class that:
- Creates drivers safely in a multi-threaded environment (pytest-xdist)
- Stores a driver per thread (using `threading.local()`)
- Has `get_driver(browser="chrome")` — creates or returns existing
- Has `quit_all()` — quits all drivers for the current thread
- Drivers are not shared between threads

---

### 21. [Hard] [shadow-dom] Find Element in Shadow DOM
**Companies**: Various modern SPA companies

Write a function `find_in_shadow_root(driver, host_locator: tuple, inner_css: str)`:
- Finds the shadow host element
- Accesses its `shadowRoot` via JavaScript
- Finds `inner_css` within the shadow root
- Returns the found WebElement (or raises NoSuchElementException)

```python
def find_in_shadow_root(driver, host_locator: tuple, inner_css: str):
    # Your code here — use execute_script for shadow DOM access
    pass
```

---

### 22. [Hard] [waits] FluentWait with Custom Polling
**Companies**: Various

Implement a `poll_until` function that:
- Accepts a callable `condition` that returns truthy/falsy
- Polls every `interval` seconds
- Stops after `timeout` seconds
- Ignores exceptions listed in `ignored_exceptions`
- Returns the truthy value from `condition`
- Raises `TimeoutException` with a descriptive message on timeout

This reimplements the core of FluentWait from scratch.

```python
def poll_until(condition, timeout=30, interval=0.5, ignored_exceptions=()):
    # Your code here
    pass
```

---

### 23. [Hard] [performance] Measure Page Load Time with CDP
**Companies**: Google, Stripe

Write a function `measure_page_load_metrics(driver, url: str) -> dict` that:
- Navigates to `url`
- Uses CDP `Performance.getMetrics` 
- Returns a dict with at least:
  - `DomContentLoaded`: time in ms
  - `FirstMeaningfulPaint`: time in ms  
  - `NavigationStart`: reference timestamp

---

### 24. [Hard] [framework] Implement a Screenshot-on-Failure Hook

Write a `conftest.py` snippet that:
- Hooks into pytest's report generation (`pytest_runtest_makereport`)
- Takes a screenshot when a test fails (not when it passes or errors in setup)
- Saves the screenshot with a name derived from the test node ID (safe filename)
- Attaches the screenshot to the pytest HTML report (if `pytest-html` is installed)
- Does NOT break tests that don't use a `driver` fixture

---

### 25. [Hard] [design] Component Object Model
**Companies**: Stripe, Shopify

Implement a `DataTable` component class that represents a generic `<table>` widget. The class should:
- Accept the table's root locator in `__init__`
- Have `get_row_count()` returning the number of data rows (excluding header)
- Have `get_cell(row: int, col: int) -> str` — 1-indexed
- Have `get_column(col_name: str) -> list[str]` — all values in a named column
- Have `find_row(col_name: str, value: str) -> int | None` — row index of matching row
- Have `click_action_button(row: int, button_text: str)` — clicks action button in a row
- Be instantiatable from any page object: `self.users_table = DataTable(driver, (By.ID, "users-table"))`
