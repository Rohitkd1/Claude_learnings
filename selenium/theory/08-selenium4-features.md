# 08 — Selenium 4.x Features

## What Interviewers Ask

- "What new features did Selenium 4 introduce?"
- "What are relative locators and when would you use them?"
- "How do you use the Chrome DevTools Protocol (CDP) in Selenium?"
- "What is Selenium Manager and what problem does it solve?"

---

## Overview of Selenium 4 Changes

| Feature | Old Behavior | Selenium 4 Behavior |
|---------|-------------|---------------------|
| Protocol | JSON Wire Protocol | W3C WebDriver Protocol |
| Driver management | Manual download required | Selenium Manager auto-downloads |
| Grid | Hub + Nodes (v3) | Distributed, Docker-native (v4) |
| New tab/window | Workarounds only | `switch_to.new_window()` |
| Relative locators | Not available | `locate_with()` API |
| CDP access | Not available | `execute_cdp_cmd()` |
| BiDi | Not available | Experimental support |
| Element screenshots | Not available | `element.screenshot()` |

---

## Relative Locators

Locate elements based on their position relative to other elements. Useful when an element has no good unique attributes.

```python
from selenium.webdriver.support.relative_locator import locate_with
from selenium.webdriver.common.by import By

# Find password field that is BELOW the email field
email_field = driver.find_element(By.ID, "email")
password_field = driver.find_element(
    locate_with(By.TAG_NAME, "input").below(email_field)
)

# Find submit button that is to the RIGHT OF the cancel button
cancel_btn = driver.find_element(By.ID, "cancel")
submit_btn = driver.find_element(
    locate_with(By.TAG_NAME, "button").to_right_of(cancel_btn)
)

# Find label ABOVE the submit button
submit = driver.find_element(By.ID, "submit")
label = driver.find_element(
    locate_with(By.TAG_NAME, "label").above(submit)
)

# Find element NEAR another (within ~50px)
help_icon = driver.find_element(By.CSS_SELECTOR, ".help-icon")
tooltip_trigger = driver.find_element(
    locate_with(By.CSS_SELECTOR, "[data-testid='info']").near(help_icon)
)

# Chaining relative locators
password = driver.find_element(
    locate_with(By.CSS_SELECTOR, "input[type='password']")
    .below(email_field)
    .to_right_of(label)
)
```

**When to use:** When the target element has no stable unique selector, but its position relative to a known anchor is consistent. Use sparingly — layout changes break relative locators.

---

## Chrome DevTools Protocol (CDP)

CDP gives you direct access to the Chrome DevTools API from your tests. Enables:
- Network request/response interception and modification
- Console log monitoring
- Performance metrics
- Geolocation spoofing
- Setting device emulation

```python
# Enable CDP logging
driver.execute_cdp_cmd("Network.enable", {})

# Intercept and block specific URLs
driver.execute_cdp_cmd("Network.setBlockedURLs", {
    "urls": ["*google-analytics*", "*tracking.example.com*"]
})

# Override geolocation
driver.execute_cdp_cmd("Emulation.setGeolocationOverride", {
    "latitude": 37.7749,
    "longitude": -122.4194,
    "accuracy": 100
})

# Set timezone
driver.execute_cdp_cmd("Emulation.setTimezoneOverride", {
    "timezoneId": "America/Los_Angeles"
})

# Capture console logs via CDP
logs = []
driver.execute_cdp_cmd("Log.enable", {})
# Note: Continuous CDP event capture requires BiDi or DevTools protocol session

# Throttle network (simulate slow 3G)
driver.execute_cdp_cmd("Network.emulateNetworkConditions", {
    "offline": False,
    "downloadThroughput": 50000,   # bytes/s (~400 kbps)
    "uploadThroughput": 20000,
    "latency": 300                  # ms RTT
})

# Performance metrics
driver.execute_cdp_cmd("Performance.enable", {})
metrics = driver.execute_cdp_cmd("Performance.getMetrics", {})
# Returns: [{"name": "DomContentLoaded", "value": 523.2}, ...]
```

### Network Request Interception (Full Example)
```python
from selenium import webdriver

options = webdriver.ChromeOptions()
driver = webdriver.Chrome(options=options)

intercepted_requests = []

# Enable network interception
driver.execute_cdp_cmd("Network.enable", {})

# Set up request interception (requires Fetch domain)
driver.execute_cdp_cmd("Fetch.enable", {
    "patterns": [{"urlPattern": "*/api/*", "requestStage": "Request"}]
})

# CDP events require BiDi for real-time capture
# For Selenium 4.x, use the DevTools class (experimental)
from selenium.webdriver.common.devtools.v119 import fetch  # version-specific

# In practice, use requests-mock or responses library for API mocking
# CDP network interception is better suited for monitoring, not full mocking
```

---

## Selenium Manager

```python
# Before Selenium 4.6 — you managed this yourself
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.chrome.service import Service
driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()))

# Selenium 4.6+ — Selenium Manager handles everything
driver = webdriver.Chrome()   # Selenium Manager runs automatically in the background

# What Selenium Manager does:
# 1. Detects installed Chrome/Firefox/Edge version
# 2. Downloads matching driver if not cached
# 3. Caches in ~/.cache/selenium/
# 4. Can also download the browser itself (for CI without browser pre-installed)

# Proxy support for corporate environments
# Set via environment variable:
# SE_MANAGER_PATH — path to selenium-manager binary
# https_proxy / http_proxy — proxy for downloading

# Cache location
# Linux/Mac: ~/.cache/selenium/
# Windows: %USERPROFILE%\.cache\selenium\
```

---

## New Window/Tab API

```python
# Before Selenium 4 — workaround
driver.execute_script("window.open('', '_blank')")
driver.switch_to.window(driver.window_handles[-1])

# Selenium 4 — native API
driver.switch_to.new_window("tab")     # Open new tab (same browser window)
driver.switch_to.new_window("window")  # Open new browser window
driver.get("https://target.url")
```

---

## Element Screenshot (Selenium 4)

```python
# Before Selenium 4 — take full page screenshot, crop manually
full_screenshot = driver.get_screenshot_as_png()
# ... complex PIL/Pillow cropping code ...

# Selenium 4 — screenshot just the element
element = driver.find_element(By.ID, "product-card")
element.screenshot("/path/to/element.png")   # Saves to file
element_png_bytes = element.screenshot_as_png  # Returns bytes
element_b64 = element.screenshot_as_base64   # Returns base64 string
```

---

## WebDriver BiDi (Bidirectional) — Experimental in 4.x

```python
# BiDi enables push events from browser to test
# Available in Selenium 4 but still evolving

# Example: Console log capture (when fully supported)
import asyncio
from selenium.webdriver.common.bidi.cdp import import_cdp

async def capture_console_logs(driver):
    async with driver.bidi_connection() as conn:
        cdp_session = conn.session
        await cdp_session.execute(import_cdp("Log").enable())
        # Subscribe to log events
        async for event in cdp_session.listen(import_cdp("Log").EntryAdded):
            print(f"Console {event.entry.level}: {event.entry.text}")

# Current practical approach for console logs (non-BiDi):
driver.get_log("browser")  # Requires loggingPrefs in capabilities
```

---

## Upgrading from Selenium 3 to 4

### Breaking Changes
```python
# 1. Options replace DesiredCapabilities
# OLD (Selenium 3)
caps = webdriver.DesiredCapabilities.CHROME.copy()
caps["goog:chromeOptions"] = {"args": ["--headless"]}
driver = webdriver.Remote(command_executor=hub_url, desired_capabilities=caps)

# NEW (Selenium 4)
options = webdriver.ChromeOptions()
options.add_argument("--headless=new")
driver = webdriver.Remote(command_executor=hub_url, options=options)

# 2. find_element_by_* methods removed
# OLD
driver.find_element_by_id("submit")          # Removed
driver.find_element_by_css_selector(".btn")  # Removed

# NEW
driver.find_element(By.ID, "submit")
driver.find_element(By.CSS_SELECTOR, ".btn")

# 3. ActionChains — execute_script instead of actions for some mouse operations
# No breaking changes to ActionChains API surface, but W3C Actions under the hood
```

---

## Gotchas & Common Mistakes

| Mistake | Impact | Fix |
|---------|--------|-----|
| Relative locators on layouts that change | Brittle tests | Only use for structurally stable UI relationships |
| CDP commands on non-Chrome | Exception or silent failure | CDP is Chrome/Edge only; use WebDriver BiDi for cross-browser |
| Pinning Chrome version to avoid Selenium Manager | Defeats the purpose | Let Selenium Manager match browser version automatically |
| Using `find_element_by_id()` style | `AttributeError` in Selenium 4 | Migrate to `find_element(By.ID, ...)` |

---

## Interview Questions on This Topic

**Q1: What are the most significant changes in Selenium 4?**  
A: (1) W3C WebDriver protocol replaces JSON Wire Protocol — better standard compliance. (2) Selenium Manager eliminates manual driver management. (3) Relative locators for proximity-based element finding. (4) Chrome DevTools Protocol access via `execute_cdp_cmd`. (5) `switch_to.new_window()` native API. (6) Element-level screenshots. (7) Selenium Grid 4 with Docker/Kubernetes support. (8) WebDriver BiDi for bidirectional browser communication.

**Q2: When would you use relative locators?**  
A: When a target element has no stable unique attributes, but its position relative to a well-identified anchor element is consistent. Example: a text field next to a specific label when both lack IDs. Use sparingly because layout changes (responsive design, reordering) break relative locators. Data attributes (`data-testid`) are always preferred when available.

**Q3: What is the Chrome DevTools Protocol and what testing scenarios does it enable?**  
A: CDP is Google's protocol for programmatically controlling Chrome. It enables: network throttling and request blocking (test offline mode, slow connections), geolocation spoofing (test location-based features), console log monitoring, performance metric capture, device emulation, and security header injection. It's Chrome/Edge specific — for cross-browser equivalents, WebDriver BiDi is the path forward.

**Q4: How do you migrate a Selenium 3 test suite to Selenium 4?**  
A: (1) Replace all `find_element_by_*()` calls with `find_element(By.*, ...)`. (2) Replace `DesiredCapabilities` dicts with `Options` objects. (3) Remove manual ChromeDriver downloads — let Selenium Manager handle it. (4) Update `ActionChains` if using deprecated methods. (5) Update Grid nodes to Selenium Grid 4 format. Run the existing test suite and fix any remaining `AttributeError` exceptions.
