# 04 — WebDriver API Deep Dive

## What Interviewers Ask

- "How do you execute JavaScript in Selenium? When would you use it over native commands?"
- "How do you handle file downloads and uploads in Selenium?"
- "How do you manage cookies and local storage?"
- "What's the difference between `driver.get()` and `driver.navigate().to()`?"

---

## Navigation Commands

```python
# Load a URL — waits for page load strategy (default: document.readyState == "complete")
driver.get("https://example.com")

# Navigation history
driver.back()    # equivalent to browser Back button
driver.forward() # equivalent to browser Forward button
driver.refresh() # equivalent to F5

# Current URL and title
print(driver.current_url)  # "https://example.com/page"
print(driver.title)         # "Page Title"

# Page source (HTML)
html = driver.page_source
```

---

## JavaScript Execution

`execute_script` is the escape hatch — use it when WebDriver's native API is insufficient.

```python
# Return a value from the page
title = driver.execute_script("return document.title")
scroll_y = driver.execute_script("return window.scrollY")

# Scroll to element (when element is outside viewport)
element = driver.find_element(By.ID, "footer-section")
driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'})", element)

# Scroll to page bottom
driver.execute_script("window.scrollTo(0, document.body.scrollHeight)")

# Click via JS (use sparingly — bypasses interactability checks)
driver.execute_script("arguments[0].click()", element)

# Set input value directly (for inputs that block typing)
driver.execute_script("arguments[0].value = arguments[1]", element, "new value")

# Dispatch a change event after setting value programmatically
driver.execute_script("""
    arguments[0].value = arguments[1];
    arguments[0].dispatchEvent(new Event('input', {bubbles: true}));
    arguments[0].dispatchEvent(new Event('change', {bubbles: true}));
""", element, "new value")

# Wait for Angular to finish rendering
driver.execute_script("""
    var callback = arguments[arguments.length - 1];
    if (window.getAllAngularTestabilities) {
        var testability = window.getAllAngularTestabilities()[0];
        testability.whenStable(callback);
    } else {
        callback();
    }
""")
```

### Async JavaScript Execution
```python
# execute_async_script — for operations that use callbacks
# Selenium waits for the callback to be invoked
result = driver.execute_async_script("""
    var callback = arguments[arguments.length - 1];
    fetch('/api/data')
        .then(r => r.json())
        .then(data => callback(data));
""")
```

---

## Window Management

```python
# Current window handle (opaque string)
current = driver.current_window_handle

# All open window handles
all_windows = driver.window_handles  # Returns a list

# Open new tab and switch to it
driver.switch_to.new_window("tab")   # Selenium 4+
driver.switch_to.new_window("window")  # Opens a new browser window

# Switch to a specific window
driver.switch_to.window(all_windows[-1])  # Switch to last opened

# Switch by finding it (when you open a link in a new tab)
before_click = set(driver.window_handles)
link.click()  # Opens new tab
WebDriverWait(driver, 5).until(EC.number_of_windows_to_be(2))
new_window = set(driver.window_handles) - before_click
driver.switch_to.window(new_window.pop())

# Close current window (does NOT quit driver)
driver.close()
driver.switch_to.window(current)  # Must switch back after closing

# Quit the entire browser session
driver.quit()
```

---

## Frames and iFrames

```python
# Switch by frame name or id attribute
driver.switch_to.frame("payment-iframe")

# Switch by index (0-based, fragile — avoid)
driver.switch_to.frame(0)

# Switch by WebElement (most reliable)
frame = driver.find_element(By.CSS_SELECTOR, "iframe[title='Payment Form']")
driver.switch_to.frame(frame)

# After switching, all find_element calls happen inside the frame
card_number = driver.find_element(By.NAME, "cardNumber")

# Return to main document
driver.switch_to.default_content()

# Return to parent frame (for nested iFrames)
driver.switch_to.parent_frame()

# Nested iFrames — must switch step by step
driver.switch_to.frame("outer-frame")
driver.switch_to.frame("inner-frame")  # Switch into nested frame
# ... do work ...
driver.switch_to.default_content()    # Returns to main, not outer
```

---

## Cookie Management

```python
# Get all cookies
all_cookies = driver.get_cookies()
# Returns: [{"name": "session_id", "value": "abc123", "domain": "example.com", ...}]

# Get specific cookie
session = driver.get_cookie("session_id")

# Add a cookie (domain must match current page's domain)
driver.add_cookie({
    "name": "auth_token",
    "value": "Bearer xyz123",
    "domain": "example.com",
    "path": "/",
    "secure": True,
    "httpOnly": False,
    "expiry": 1735689600  # Unix timestamp
})

# Delete specific cookie
driver.delete_cookie("auth_token")

# Delete all cookies
driver.delete_all_cookies()

# Cookie injection for auth (login without UI)
driver.get("https://example.com")  # Must navigate first so domain matches
driver.add_cookie({"name": "session", "value": get_session_from_api()})
driver.refresh()  # Apply cookie to current session
# Now you're logged in without going through the login form
```

---

## Local Storage and Session Storage

Selenium has no native API for web storage. Use JavaScript.

```python
def set_local_storage(driver, key: str, value: str):
    driver.execute_script(f"window.localStorage.setItem('{key}', '{value}')")

def get_local_storage(driver, key: str) -> str:
    return driver.execute_script(f"return window.localStorage.getItem('{key}')")

def clear_local_storage(driver):
    driver.execute_script("window.localStorage.clear()")

def get_all_local_storage(driver) -> dict:
    return driver.execute_script("""
        var items = {};
        for (var i = 0; i < localStorage.length; i++) {
            var key = localStorage.key(i);
            items[key] = localStorage.getItem(key);
        }
        return items;
    """)

# Session storage — same approach, different object
def get_session_storage(driver, key: str) -> str:
    return driver.execute_script(f"return window.sessionStorage.getItem('{key}')")
```

---

## File Upload

```python
# For <input type="file"> elements — send_keys with absolute path
file_input = driver.find_element(By.CSS_SELECTOR, "input[type='file']")
file_input.send_keys("/absolute/path/to/file.pdf")

# For hidden file inputs (display:none)
driver.execute_script("arguments[0].style.display = 'block'", file_input)
file_input.send_keys("/absolute/path/to/file.pdf")

# Multiple file upload
file_input.send_keys("/path/to/file1.pdf\n/path/to/file2.pdf")
```

---

## Screenshots

```python
# Screenshot to file
driver.save_screenshot("/path/to/screenshot.png")

# Screenshot as base64 (for embedding in reports)
screenshot_base64 = driver.get_screenshot_as_base64()

# Screenshot as binary
screenshot_bytes = driver.get_screenshot_as_png()

# Element-level screenshot (Selenium 4+)
element = driver.find_element(By.ID, "product-card")
element.screenshot("/path/to/element.png")

# Screenshot on test failure — hook in conftest.py
@pytest.fixture
def driver(request):
    d = webdriver.Chrome()
    yield d
    if request.node.rep_call.failed:  # After test body runs
        d.save_screenshot(f"screenshots/{request.node.name}.png")
    d.quit()
```

---

## Browser Options & Capabilities

```python
from selenium.webdriver.chrome.options import Options

options = Options()

# Headless mode (new headless — same rendering engine as headed)
options.add_argument("--headless=new")

# Disable GPU (required for headless on some Linux servers)
options.add_argument("--disable-gpu")

# Set window size for consistent screenshots
options.add_argument("--window-size=1920,1080")

# No sandbox (required in some Docker environments)
options.add_argument("--no-sandbox")

# Disable shared memory (prevents crashes in Docker)
options.add_argument("--disable-dev-shm-usage")

# Suppress logs
options.add_experimental_option("excludeSwitches", ["enable-logging"])
options.add_experimental_option("useAutomationExtension", False)

# Set download directory
prefs = {
    "download.default_directory": "/tmp/downloads",
    "download.prompt_for_download": False,
    "plugins.always_open_pdf_externally": True
}
options.add_experimental_option("prefs", prefs)

driver = webdriver.Chrome(options=options)
```

---

## Gotchas & Common Mistakes

| Mistake | Impact | Fix |
|---------|--------|-----|
| `driver.close()` without switching back | Next command fails — no window active | After `close()`, always `switch_to.window()` |
| Hardcoded `window_handles[1]` | Fails if multiple windows open in wrong order | Capture handles before clicking, compute difference |
| `execute_script("click")` to bypass checks | Hides real user-facing interaction bugs | Only use JS click when element is truly unreachable via native API |
| Cookies added before `driver.get()` | Cookies require a domain, which requires a page load | Always navigate to a page on the domain first |
| `driver.quit()` in teardown without handling exceptions | If teardown throws, driver process leaks | Wrap in `try/finally`: `try: yield driver finally: driver.quit()` |

---

## Interview Questions on This Topic

**Q1: When would you use `execute_script` instead of native WebDriver commands?**  
A: When the native API is insufficient or unreliable for specific cases: (1) Scrolling to an element — no native scroll-into-view in WebDriver. (2) Interacting with elements that are covered by overlays (carefully). (3) Reading/writing web storage (localStorage/sessionStorage). (4) Triggering synthetic events on React/Vue inputs that don't respond to `send_keys`. (5) Checking application state via JavaScript variables. Avoid using `execute_script` to click elements just because they're hard to reach — that bypasses real interactability checks.

**Q2: How do you handle authentication cookies to bypass the login UI?**  
A: Navigate to the base URL first (establishes domain context), then use `add_cookie()` to inject the session/auth cookie directly, then refresh the page. Get the cookie value from your backend's test API or by recording it from a one-time login. This skips the UI login flow and dramatically speeds up tests that require authentication.

**Q3: How do you handle a file download in Selenium?**  
A: Configure Chrome preferences to set the download directory to a known temp path and disable the download prompt. Then trigger the download action, and wait/poll for the file to appear in that directory. Do NOT use Selenium to click `OK` on an OS-level file save dialog — those are outside the browser and unreachable by WebDriver.

**Q4: What's the safest way to switch to a newly opened window/tab?**  
A: Capture `set(driver.window_handles)` before triggering the action, trigger it, wait for `number_of_windows_to_be(n)`, then compute the set difference to find the new handle. This is more reliable than using list indices because it handles cases where other windows may already be open.
