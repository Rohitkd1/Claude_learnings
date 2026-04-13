# Selenium Coding Solutions

Detailed solutions with explanations. Read questions first — attempt before looking here.

---

## Solution 1: Basic Element Interaction

```python
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

def fill_login_form(driver, username: str, password: str) -> bool:
    original_url = driver.current_url

    # Wait for fields to be present before interacting
    wait = WebDriverWait(driver, 10)

    username_field = wait.until(EC.element_to_be_clickable((By.ID, "username")))
    username_field.clear()
    username_field.send_keys(username)

    password_field = driver.find_element(By.ID, "password")
    password_field.clear()
    password_field.send_keys(password)

    submit_button = driver.find_element(By.CSS_SELECTOR, "button[type='submit']")
    submit_button.click()

    # Wait briefly for navigation — use URL change as proxy for success
    try:
        WebDriverWait(driver, 5).until(EC.url_changes(original_url))
        return True
    except:
        return False
```

**Key points**:
- Use `EC.element_to_be_clickable` for interactive elements, not just `presence_of_element_located`
- Always `clear()` before `send_keys()` — field may have pre-filled content
- `EC.url_changes` is the clean way to detect navigation

---

## Solution 2: Wait for Element to Appear

```python
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException

def wait_for_element(driver, locator: tuple, timeout: int = 10):
    """Returns element or None — never raises."""
    try:
        return WebDriverWait(driver, timeout).until(
            EC.presence_of_element_located(locator)
        )
    except TimeoutException:
        return None
```

**Why return None instead of raising?**
Sometimes absence of an element IS the expected result (e.g., verifying an error message is gone). Returning None makes the caller handle the semantics.

**When to use `presence_of_element_located` vs `visibility_of_element_located`**:
- `presence_of_element_located`: element exists in DOM (may be hidden)
- `visibility_of_element_located`: element is visible AND non-zero size
- Use visibility for elements you'll interact with

---

## Solution 3: Navigate and Get Title

```python
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

def navigate_and_get_title(driver, url: str) -> str:
    driver.get(url)
    # Wait until title is not empty (some SPAs set title asynchronously)
    WebDriverWait(driver, 10).until(EC.title_is_not(""))
    # EC.title_contains("") always matches — use title_is_not or a specific title
    return driver.title
```

**Alternative** — wait for a specific title fragment:
```python
WebDriverWait(driver, 10).until(EC.title_contains("Dashboard"))
```

---

## Solution 4: Find All Links on a Page

```python
from selenium.webdriver.common.by import By

def get_all_links(driver) -> list[str]:
    links = []
    for element in driver.find_elements(By.TAG_NAME, "a"):
        href = element.get_attribute("href")
        if href and href != "#" and href.strip():
            links.append(href)
    return links
```

**Gotcha**: `get_attribute("href")` returns the fully resolved URL (with domain), not the raw `href` value. Use `get_attribute("getAttribute('href')")` via JS if you need the raw value.

---

## Solution 5: Screenshot of an Element

```python
def screenshot_element(driver, locator: tuple, filepath: str) -> None:
    from selenium.webdriver.common.by import By
    
    element = driver.find_element(*locator)
    
    # Scroll into view first — screenshot of element outside viewport gets wrong coords
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", element)
    
    # Selenium 4: element has its own screenshot method
    element.screenshot(filepath)
```

**Selenium 4 only**: `element.screenshot()` was added in Selenium 4. For Selenium 3:
```python
# Crop the full-page screenshot to element bounds
from PIL import Image
import io

full_screenshot = driver.get_screenshot_as_png()
img = Image.open(io.BytesIO(full_screenshot))
location = element.location
size = element.size
left, top = location['x'], location['y']
right, bottom = left + size['width'], top + size['height']
img.crop((left, top, right, bottom)).save(filepath)
```

---

## Solution 6: Select Dropdown Option

```python
from selenium.webdriver.support.ui import Select

def select_by_visible_text(driver, select_locator: tuple, option_text: str) -> str:
    select_element = driver.find_element(*select_locator)
    select = Select(select_element)
    select.select_by_visible_text(option_text)
    return select.first_selected_option.get_attribute("value")
```

**Other Select methods**:
```python
select.select_by_value("admin")             # By value attribute
select.select_by_index(2)                   # By 0-based index
select.deselect_all()                       # For multi-select
options = select.options                    # All option elements
selected = select.all_selected_options      # Currently selected
```

**Gotcha**: `Select` only works with native `<select>` HTML elements. Custom dropdowns (React Select, Material UI Select) require clicking and waiting for dropdown menus.

---

## Solution 7: Handle JavaScript Alert

```python
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException

def accept_alert(driver, timeout: int = 5) -> str:
    try:
        alert = WebDriverWait(driver, timeout).until(EC.alert_is_present())
        text = alert.text
        alert.accept()  # Click OK
        return text
    except TimeoutException:
        return ""

# For dismiss (Cancel): alert.dismiss()
# For input (prompt): alert.send_keys("input"); alert.accept()
```

---

## Solution 8: Get All Cookies as Dict

```python
def get_cookies_as_dict(driver) -> dict[str, str]:
    return {cookie["name"]: cookie["value"] for cookie in driver.get_cookies()}
```

**Full cookie info**: `driver.get_cookies()` returns a list of dicts with `name`, `value`, `domain`, `path`, `secure`, `httpOnly`, `expiry`.

**Setting cookies**:
```python
driver.add_cookie({"name": "session_id", "value": "abc123", "domain": ".example.com"})
```

---

## Solution 9: Retry on StaleElementReferenceException

```python
import time
from selenium.common.exceptions import StaleElementReferenceException
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

def retry_find_and_click(driver, locator, max_attempts=3) -> None:
    last_exception = None
    
    for attempt in range(max_attempts):
        try:
            # Re-find the element on every attempt — don't cache stale element
            element = WebDriverWait(driver, 5).until(
                EC.element_to_be_clickable(locator)
            )
            element.click()
            return  # Success
        except StaleElementReferenceException as e:
            last_exception = e
            if attempt < max_attempts - 1:
                # Wait for DOM to stabilize before retrying
                time.sleep(0.5)
    
    raise last_exception
```

**Why re-find on each attempt?** The element reference becomes stale after a DOM update. Storing the element in a variable and retrying `.click()` won't help — you need a fresh `find_element` call.

---

## Solution 10: Handle Nested iFrames

```python
def click_inside_nested_iframe(driver, outer_frame_locator, inner_frame_locator, button_locator):
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC

    wait = WebDriverWait(driver, 10)

    # 1. Switch to outer iframe
    outer_frame = wait.until(EC.frame_to_be_available_and_switch_to_it(outer_frame_locator))

    # 2. Switch to inner iframe (relative to current frame context)
    wait.until(EC.frame_to_be_available_and_switch_to_it(inner_frame_locator))

    # 3. Interact with element inside inner iframe
    button = wait.until(EC.element_to_be_clickable(button_locator))
    button.click()

    # 4. Return to main document — always clean up
    driver.switch_to.default_content()
```

**Context manager version**:
```python
from contextlib import contextmanager

@contextmanager
def in_frame(driver, frame_locator):
    WebDriverWait(driver, 10).until(
        EC.frame_to_be_available_and_switch_to_it(frame_locator)
    )
    try:
        yield driver
    finally:
        driver.switch_to.parent_frame()  # Go up one level (not default_content)
```

---

## Solution 11: Custom Expected Condition

```python
import re
from selenium.common.exceptions import NoSuchElementException, StaleElementReferenceException

def element_text_matches(locator: tuple, pattern: str):
    """
    Custom EC: returns element if its text matches the regex pattern.
    
    Usage:
        element = WebDriverWait(driver, 10).until(
            element_text_matches((By.ID, "status"), r"Order #\d+ confirmed")
        )
    """
    compiled = re.compile(pattern)
    
    def condition(driver):
        try:
            element = driver.find_element(*locator)
            text = element.text or element.get_attribute("textContent") or ""
            if compiled.search(text):
                return element
            return False
        except (NoSuchElementException, StaleElementReferenceException):
            return False
    
    return condition
```

**Why `textContent` fallback?** `.text` returns empty string for hidden elements. `textContent` via attribute gives the content regardless of visibility.

---

## Solution 12: Handle Multiple Windows

```python
def switch_to_new_window_and_get_title(driver) -> str:
    original_handle = driver.current_window_handle
    original_handles = set(driver.window_handles)

    # Wait for new window to appear
    from selenium.webdriver.support.ui import WebDriverWait
    WebDriverWait(driver, 10).until(
        lambda d: len(d.window_handles) > len(original_handles)
    )

    # Find the new handle
    new_handles = set(driver.window_handles) - original_handles
    new_handle = new_handles.pop()

    driver.switch_to.window(new_handle)
    title = driver.title
    # Don't switch back — caller handles that
    return title
```

---

## Solution 13: Drag and Drop

```python
from selenium.webdriver.common.action_chains import ActionChains

def drag_and_drop_by_offset(driver, source_locator, x_offset, y_offset):
    source = driver.find_element(*source_locator)
    original_location = source.location.copy()
    
    ActionChains(driver)\
        .click_and_hold(source)\
        .move_by_offset(x_offset, y_offset)\
        .release()\
        .perform()
    
    # Verify element moved
    new_location = driver.find_element(*source_locator).location
    assert new_location != original_location, "Element did not move"


def drag_and_drop_js(driver, source_locator, target_locator):
    """JavaScript fallback for HTML5 drag-and-drop."""
    source = driver.find_element(*source_locator)
    target = driver.find_element(*target_locator)
    
    js = """
    function simulateDragDrop(sourceNode, destinationNode) {
        var EVENT_TYPES = ['dragstart', 'dragenter', 'dragover', 'drop', 'dragend'];
        function createEvent(type) {
            var event = document.createEvent('DragEvent');
            event.initMouseEvent(type, true, true, window, 0, 0, 0, 0, 0, false, false, false, false, 0, null);
            return event;
        }
        EVENT_TYPES.slice(0, 3).forEach(function(type) {
            sourceNode.dispatchEvent(createEvent(type));
        });
        EVENT_TYPES.slice(2).forEach(function(type) {
            destinationNode.dispatchEvent(createEvent(type));
        });
    }
    simulateDragDrop(arguments[0], arguments[1]);
    """
    driver.execute_script(js, source, target)
```

---

## Solution 15: pytest Driver Fixture

```python
import pytest
from selenium import webdriver
from selenium.webdriver.chrome.options import Options

@pytest.fixture(scope="function")
def driver(request):
    options = Options()
    options.add_argument("--headless=new")   # Selenium 4.x headless flag
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")  # Required in Docker
    
    driver = webdriver.Chrome(options=options)
    driver.implicitly_wait(0)  # Disable implicit waits — use explicit only
    
    yield driver
    
    # Teardown: take screenshot on failure
    if request.node.rep_call.failed if hasattr(request.node, "rep_call") else False:
        screenshot_path = f"screenshots/{request.node.nodeid.replace('/', '_').replace('::', '_')}.png"
        driver.save_screenshot(screenshot_path)
    
    driver.quit()


@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Store test outcome so the fixture can access it."""
    outcome = yield
    rep = outcome.get_result()
    setattr(item, f"rep_{rep.when}", rep)
```

---

## Solution 16: Block Network Requests with CDP

```python
def block_analytics_requests(driver) -> None:
    driver.execute_cdp_cmd("Network.enable", {})
    driver.execute_cdp_cmd("Network.setBlockedURLs", {
        "urls": [
            "*analytics*",
            "*tracking*",
            "*telemetry*",
            "*metrics*",
            "*segment.io*",
            "*google-analytics.com*",
        ]
    })
```

**Note**: CDP commands are Chrome-only. For cross-browser: use the `responses` library at the HTTP client level, or use browser proxy (BrowserMob Proxy).

---

## Solution 22: FluentWait from Scratch

```python
import time
from selenium.common.exceptions import TimeoutException

def poll_until(condition, timeout=30, interval=0.5, ignored_exceptions=()):
    """
    Poll condition() until it returns truthy or timeout is reached.
    
    Returns the truthy value from condition().
    Raises TimeoutException on timeout.
    """
    end_time = time.monotonic() + timeout
    last_exception = None
    
    while time.monotonic() < end_time:
        try:
            result = condition()
            if result:
                return result
        except ignored_exceptions as e:
            last_exception = e
        
        time.sleep(interval)
    
    message = f"Condition not met after {timeout}s"
    if last_exception:
        message += f" (last exception: {last_exception})"
    raise TimeoutException(message)

# Usage:
# poll_until(
#     lambda: driver.find_element(By.ID, "success-msg").is_displayed(),
#     timeout=15,
#     interval=0.5,
#     ignored_exceptions=(NoSuchElementException,)
# )
```

---

## Solution 25: DataTable Component Object

```python
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from typing import Optional

class DataTable:
    """
    Reusable component for HTML <table> elements.
    
    Usage:
        table = DataTable(driver, (By.ID, "users-table"))
        count = table.get_row_count()
        name = table.get_cell(1, 2)
        names = table.get_column("Name")
    """

    def __init__(self, driver, root_locator: tuple):
        self._driver = driver
        self._locator = root_locator

    @property
    def _table(self):
        return WebDriverWait(self._driver, 10).until(
            EC.presence_of_element_located(self._locator)
        )

    def _get_headers(self) -> list[str]:
        return [th.text.strip() for th in self._table.find_elements(By.TAG_NAME, "th")]

    def _get_rows(self):
        return self._table.find_elements(By.CSS_SELECTOR, "tbody tr")

    def get_row_count(self) -> int:
        return len(self._get_rows())

    def get_cell(self, row: int, col: int) -> str:
        """1-indexed row and column."""
        rows = self._get_rows()
        if row < 1 or row > len(rows):
            raise IndexError(f"Row {row} out of range (table has {len(rows)} rows)")
        cells = rows[row - 1].find_elements(By.TAG_NAME, "td")
        if col < 1 or col > len(cells):
            raise IndexError(f"Column {col} out of range")
        return cells[col - 1].text.strip()

    def get_column(self, col_name: str) -> list[str]:
        headers = self._get_headers()
        if col_name not in headers:
            raise ValueError(f"Column '{col_name}' not found. Available: {headers}")
        col_idx = headers.index(col_name)
        return [
            row.find_elements(By.TAG_NAME, "td")[col_idx].text.strip()
            for row in self._get_rows()
        ]

    def find_row(self, col_name: str, value: str) -> Optional[int]:
        """Return 1-indexed row number of first row where col_name == value."""
        col_values = self.get_column(col_name)
        for i, cell_value in enumerate(col_values, start=1):
            if cell_value == value:
                return i
        return None

    def click_action_button(self, row: int, button_text: str) -> None:
        rows = self._get_rows()
        target_row = rows[row - 1]
        buttons = target_row.find_elements(By.TAG_NAME, "button")
        for btn in buttons:
            if btn.text.strip() == button_text:
                btn.click()
                return
        raise ValueError(f"Button '{button_text}' not found in row {row}")
```
