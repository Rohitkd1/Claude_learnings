# 05 — Handling Complex Elements: iFrames, Windows, Alerts, Dropdowns

## What Interviewers Ask

- "How do you handle a dropdown that is NOT a `<select>` element?"
- "A `click()` works locally but throws `ElementClickInterceptedException` in CI — why?"
- "How do you handle browser authentication dialogs?"
- "How do you interact with a date picker?"

---

## iFrames — Deep Dive

An `<iframe>` creates an isolated browsing context. Selenium's WebDriver context must be switched to interact with its contents.

```python
# Pattern 1: Frame by name or id attribute
driver.switch_to.frame("checkout-frame")

# Pattern 2: Frame by WebElement (most robust)
frame = WebDriverWait(driver, 10).until(
    EC.presence_of_element_located((By.CSS_SELECTOR, "iframe.payment"))
)
driver.switch_to.frame(frame)

# Pattern 3: Nested iframes — step by step
driver.switch_to.frame("outer")        # Enter outer frame
driver.switch_to.frame("inner")        # Enter nested inner frame from outer frame's context
# ... interact inside inner ...
driver.switch_to.parent_frame()        # Back to outer frame
driver.switch_to.default_content()     # Back to main document

# Pattern 4: Wait for frame AND switch in one step
WebDriverWait(driver, 10).until(
    EC.frame_to_be_available_and_switch_to_it((By.ID, "dynamic-iframe"))
)
```

**iFrame context manager (clean pattern):**
```python
from contextlib import contextmanager

@contextmanager
def in_frame(driver, locator):
    """Safely switch into a frame and back out, even on exception."""
    WebDriverWait(driver, 10).until(
        EC.frame_to_be_available_and_switch_to_it(locator)
    )
    try:
        yield
    finally:
        driver.switch_to.default_content()

# Usage
with in_frame(driver, (By.CSS_SELECTOR, "iframe.payment")):
    card_input = driver.find_element(By.NAME, "cardnumber")
    card_input.send_keys("4111111111111111")
```

---

## Multiple Windows and Tabs

```python
# Complete pattern for opening a new tab
def open_and_switch_to_new_tab(driver, link_locator):
    original_window = driver.current_window_handle
    original_windows = set(driver.window_handles)
    
    driver.find_element(*link_locator).click()
    
    # Wait for new window to appear
    WebDriverWait(driver, 10).until(EC.number_of_windows_to_be(len(original_windows) + 1))
    
    new_window = set(driver.window_handles) - original_windows
    driver.switch_to.window(new_window.pop())
    return original_window  # Return original so caller can switch back

# Usage
original = open_and_switch_to_new_tab(driver, (By.LINK_TEXT, "Open in new tab"))
# ... do work in new tab ...
driver.close()
driver.switch_to.window(original)

# Selenium 4: Open new window/tab programmatically
driver.switch_to.new_window("tab")    # New empty tab
driver.switch_to.new_window("window") # New browser window
driver.get("https://target.url")
```

---

## Alerts and Dialogs

JavaScript `alert()`, `confirm()`, and `prompt()` create modal dialogs that block the page.

```python
from selenium.webdriver.common.alert import Alert

# Simple alert — has only an OK button
WebDriverWait(driver, 5).until(EC.alert_is_present())
alert = driver.switch_to.alert
print(alert.text)  # Read alert message
alert.accept()     # Click OK

# Confirm dialog — has OK and Cancel
alert = driver.switch_to.alert
if "delete" in alert.text.lower():
    alert.accept()   # OK / Confirm
else:
    alert.dismiss()  # Cancel

# Prompt dialog — has text input + OK/Cancel
alert = driver.switch_to.alert
alert.send_keys("my input text")
alert.accept()   # Confirm with the input
# alert.dismiss()  # Cancels, ignores the input

# Authentication dialogs (HTTP Basic Auth)
# These are OS-level or browser-level — NOT JavaScript alerts
# Method 1: Embed credentials in URL
driver.get("https://username:password@example.com/protected")

# Method 2: Chrome DevTools Protocol (Selenium 4+)
driver.execute_cdp_cmd("Network.enable", {})
driver.execute_cdp_cmd("Network.setExtraHTTPHeaders", {
    "headers": {"Authorization": "Basic dXNlcjpwYXNz"}
})
```

---

## Select Dropdowns — Native `<select>` Element

```python
from selenium.webdriver.support.ui import Select

select_element = driver.find_element(By.ID, "country-dropdown")
select = Select(select_element)

# Select by visible text
select.select_by_visible_text("United States")

# Select by value attribute
select.select_by_value("us")

# Select by index (0-based, fragile)
select.select_by_index(2)

# Deselect (only for multi-select)
select.deselect_by_value("us")
select.deselect_all()

# Get currently selected option
selected = select.first_selected_option
print(selected.text, selected.get_attribute("value"))

# Get all options
for option in select.options:
    print(option.text, option.get_attribute("value"))

# Multi-select dropdown
for value in ["ca", "us", "uk"]:
    select.select_by_value(value)
```

---

## Custom Dropdowns (NOT `<select>`)

Modern UI frameworks (Material UI, Ant Design, React Select) use `<div>` and `<ul>` elements, not `<select>`.

```python
# Generic pattern for custom dropdowns
def select_custom_dropdown(driver, trigger_locator, option_text):
    """Click trigger, wait for options, click matching option."""
    # 1. Open the dropdown
    trigger = WebDriverWait(driver, 10).until(
        EC.element_to_be_clickable(trigger_locator)
    )
    trigger.click()
    
    # 2. Wait for options to appear
    options = WebDriverWait(driver, 5).until(
        EC.presence_of_all_elements_located((By.CSS_SELECTOR, "[role='option']"))
    )
    
    # 3. Click matching option
    for option in options:
        if option.text.strip() == option_text:
            option.click()
            return
    raise ValueError(f"Option '{option_text}' not found in dropdown")

# React Select specific pattern
def select_react_select(driver, select_container_locator, option_text):
    container = driver.find_element(*select_container_locator)
    # Click the control to open
    container.find_element(By.CSS_SELECTOR, ".react-select__control").click()
    
    # Wait for menu to open
    menu = WebDriverWait(driver, 5).until(
        EC.visibility_of_element_located((By.CSS_SELECTOR, ".react-select__menu"))
    )
    
    # Find and click option
    options = menu.find_elements(By.CSS_SELECTOR, ".react-select__option")
    for opt in options:
        if opt.text == option_text:
            opt.click()
            return
    raise ValueError(f"Option '{option_text}' not found")
```

---

## Date Pickers

Date pickers are usually custom widgets — no native Selenium support.

```python
# Strategy 1: Clear and type directly (works for input-style date pickers)
date_input = driver.find_element(By.CSS_SELECTOR, "input[type='date']")
date_input.clear()
date_input.send_keys("2024-12-25")  # Format: YYYY-MM-DD for type="date"

# Strategy 2: For custom calendar widgets
def select_date_from_calendar(driver, target_date: str):
    """Navigate calendar widget and click target date."""
    # Open calendar
    driver.find_element(By.CSS_SELECTOR, ".date-picker-trigger").click()
    
    target = datetime.strptime(target_date, "%Y-%m-%d")
    
    # Navigate to correct month
    while True:
        current_month = driver.find_element(By.CSS_SELECTOR, ".calendar-header").text
        if current_month == target.strftime("%B %Y"):
            break
        driver.find_element(By.CSS_SELECTOR, ".next-month").click()
    
    # Click the target day
    days = driver.find_elements(By.CSS_SELECTOR, ".calendar-day:not(.disabled)")
    for day in days:
        if day.text == str(target.day):
            day.click()
            return

# Strategy 3: Set value via JavaScript (bypass the UI)
date_input = driver.find_element(By.ID, "datepicker")
driver.execute_script("arguments[0].value = '2024-12-25'", date_input)
driver.execute_script(
    "arguments[0].dispatchEvent(new Event('change', {bubbles: true}))",
    date_input
)
```

---

## `ElementClickInterceptedException`

Happens when another element is on top of the target. Common causes:

1. **Cookie consent banner**
2. **Sticky header covering the element**
3. **Loading overlay still visible**
4. **Element not in viewport**

```python
# Fix 1: Wait for intercepting element to disappear
WebDriverWait(driver, 10).until(
    EC.invisibility_of_element_located((By.ID, "cookie-banner"))
)
button.click()

# Fix 2: Scroll element into view
driver.execute_script("arguments[0].scrollIntoView({block: 'center'})", button)
WebDriverWait(driver, 3).until(EC.element_to_be_clickable(button))
button.click()

# Fix 3: Dismiss the intercepting element
driver.find_element(By.CSS_SELECTOR, "#cookie-accept").click()

# Fix 4 (last resort): JavaScript click bypasses interception
driver.execute_script("arguments[0].click()", button)
# Warning: use only when you've verified the element should be clickable
```

---

## Gotchas & Common Mistakes

| Mistake | Impact | Fix |
|---------|--------|-----|
| Forgetting `default_content()` after frame work | All subsequent finds fail | Use context manager pattern; put `default_content()` in `finally` |
| Selecting dropdowns by index | Breaks if options reordered | Select by text or value |
| Using `Select` on custom dropdowns | `UnexpectedTagNameException` | Check tag name; use custom dropdown helper for non-`<select>` |
| Accepting alert that isn't present | `NoAlertPresentException` | Always wait with `EC.alert_is_present()` first |
| `send_keys()` on type="date" without clearing | Appends to existing value | `clear()` first, or use JS to set value |

---

## Interview Questions on This Topic

**Q1: How do you handle a dropdown that isn't a native `<select>` element?**  
A: Click the trigger to open it, wait for the options container to appear (using explicit wait on the menu element or `[role='option']` elements), iterate through options to find the matching text, and click it. This pattern works for most component libraries. For specific frameworks like React Select, there are known CSS class patterns to target.

**Q2: A test passes locally but throws `ElementClickInterceptedException` in CI. Why and how do you fix it?**  
A: In CI, the browser window might be a different size, causing elements to render differently, or the viewport might be smaller causing a sticky header or banner to cover the target. Fix: (1) Set an explicit window size in options. (2) Wait for any overlays/banners to disappear. (3) Scroll the element into the center of viewport before clicking. (4) Check if there's a cookie consent or session expiry modal in CI.

**Q3: What's the correct way to handle nested iframes?**  
A: Switch step-by-step — you cannot switch directly to a deeply nested frame. From the main document, switch to the outer frame, then from that context, switch to the inner frame. To go back, use `switch_to.parent_frame()` (goes up one level) or `switch_to.default_content()` (jumps back to top-level). Always use a context manager or `try/finally` to ensure you return to the default context even on failure.

**Q4: How do you deal with browser authentication dialogs (not JS alerts)?**  
A: Native browser authentication popups cannot be handled with `driver.switch_to.alert`. Two approaches: (1) Embed credentials in the URL `https://user:pass@host/path` — works in most browsers but is being deprecated in Chrome. (2) Pre-set the `Authorization` header using Chrome DevTools Protocol before navigation, so the browser automatically answers the auth challenge.
