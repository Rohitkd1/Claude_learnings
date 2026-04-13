# 01 — Selenium Architecture

## What Interviewers Ask

- "How does Selenium communicate with the browser?"
- "What is the W3C WebDriver protocol? How is it different from the old JSON Wire Protocol?"
- "What happens between `driver.find_element()` and the element being returned?"
- "What is BiDi / WebDriver BiDi and why does it matter?"

---

## The Communication Stack

Selenium is **not** a browser plugin or a script injected into the page. It is a client-server system that drives the browser via HTTP.

```
Your Python Test Code
        │  (HTTP REST calls, JSON body)
        ▼
selenium Python library (client)
        │
        ▼ HTTP POST /session
Browser Driver (chromedriver / geckodriver / msedgedriver)
        │
        ▼ (native browser automation protocol)
Browser (Chrome / Firefox / Edge)
```

Every WebDriver command becomes an **HTTP request**:

```
POST /session/{sessionId}/element          → find_element()
POST /session/{sessionId}/element/{id}/click  → element.click()
GET  /session/{sessionId}/url             → driver.current_url
```

---

## JSON Wire Protocol vs W3C WebDriver Protocol

### JSON Wire Protocol (legacy — before Selenium 3.8)
- Selenium-specific, unofficial protocol
- Varied implementations between browser vendors
- `desired_capabilities` dict (old style)
- **Dead** — browsers stopped supporting it

### W3C WebDriver Protocol (current standard — RFC 7807)
- Official W3C specification, browsers implement it natively
- Consistent behavior across Chrome, Firefox, Edge, Safari
- Uses `Options` objects instead of raw capability dicts
- Strict command structure, better error responses
- Supported since: Chrome 75+, Firefox 60+, Edge 79+

```python
# OLD — JSON Wire Protocol style (don't use this)
from selenium import webdriver
caps = {"browserName": "chrome", "version": "80"}
driver = webdriver.Remote(command_executor=url, desired_capabilities=caps)

# NEW — W3C style (always use this)
from selenium.webdriver.chrome.options import Options
options = Options()
options.add_argument("--headless=new")
driver = webdriver.Chrome(options=options)
```

---

## What Happens During `driver.find_element()`

1. Python constructs JSON: `{"using": "css selector", "value": "#login-btn"}`
2. HTTP POST to `http://localhost:9515/session/{id}/element`
3. ChromeDriver receives request, translates to Chrome DevTools Protocol
4. Chrome DOM is queried
5. Element reference (opaque handle like `{"element-6066...": "abc123"}`) returned
6. Python wraps it in a `WebElement` object
7. Subsequent calls (`.click()`, `.text`) use the stored element handle

**The element handle goes stale if** the DOM is modified between steps 6 and 7. This is the root cause of `StaleElementReferenceException`.

---

## Selenium Manager (Selenium 4.6+)

Starting with Selenium 4.6, **you no longer need to manually download browser drivers**.

```python
# Before Selenium 4.6 — manual driver management
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()))

# After Selenium 4.6 — Selenium Manager handles it automatically
from selenium import webdriver
driver = webdriver.Chrome()  # That's it. Selenium Manager downloads the correct driver.
```

Selenium Manager:
- Ships as a binary inside the `selenium` package
- Downloads and caches the correct driver version for the installed browser
- Works behind corporate proxies with `--proxy` flag
- Can also download browsers themselves (useful for CI)

---

## WebDriver BiDi (Bidirectional Protocol)

The W3C WebDriver protocol is **request-response only** — your code sends a command and waits.  
WebDriver BiDi adds a **bidirectional channel** (WebSockets) so the browser can push events to your test.

Enabled use cases:
- Console log monitoring in real time
- Network request interception without CDP (cross-browser)
- DOM mutation listeners
- Script execution monitoring

```python
# BiDi — subscribe to console events (Selenium 4.x with BiDi support)
from selenium import webdriver
from selenium.webdriver.common.bidi.cdp import import_cdp

options = webdriver.ChromeOptions()
driver = webdriver.Chrome(options=options)

# Enable BiDi
driver.bidi_connection()  # Opens WebSocket connection
```

> **Interview note:** BiDi is still maturing. Know it exists and what problem it solves, but CDP (Chrome-only) is more commonly used today for network interception.

---

## How Selenium Grid Fits In

```
Tests (multiple machines or threads)
        │
        ▼ HTTP to Grid Hub
Selenium Grid Hub (Router + Sessions)
        │               │
        ▼               ▼
Grid Node 1         Grid Node 2
(Chrome)            (Firefox)
```

Grid routes sessions based on capabilities. Selenium Grid 4 introduced:
- **Standalone mode** — hub + node in one process
- **Docker mode** — nodes as containers with auto-scaling
- **Kubernetes mode** — cloud-native scaling
- **Distributed mode** — fully decoupled components for large scale

---

## Gotchas & Common Mistakes

| Mistake | Why It's Wrong | Correct Approach |
|---------|---------------|-----------------|
| Using `desired_capabilities` dict | Legacy API, deprecated in Selenium 4 | Use browser `Options` objects |
| Hardcoding `chromedriver` path | Breaks on driver updates, CI | Use Selenium Manager (no path needed) |
| Assuming same driver version = same behavior | Browser auto-updates break driver pinning | Always pair driver with browser version or use Selenium Manager |
| Using `webdriver.Remote` locally | Unnecessary overhead for local tests | Only use `Remote` when targeting Grid or cloud providers |

---

## Interview Questions on This Topic

**Q1: What is the W3C WebDriver protocol and why did it replace JSON Wire Protocol?**  
A: W3C WebDriver is a standardized browser automation protocol. JSON Wire Protocol was Selenium-specific, leading to inconsistent implementations. W3C provides a formal specification all browser vendors implement, giving consistent behavior and better error handling across Chrome, Firefox, Edge, and Safari.

**Q2: Why does `StaleElementReferenceException` occur?**  
A: When you call `find_element()`, Selenium returns an opaque handle to the DOM node. If the page re-renders (AJAX update, React re-render, page navigation), the original DOM node is destroyed and replaced. The old handle now points to a dead reference — that's a stale element. Fix it by re-fetching the element when the exception occurs.

**Q3: What does Selenium Manager do and why is it useful?**  
A: Selenium Manager (bundled since Selenium 4.6) automatically downloads and caches the correct browser driver for your installed browser version. Eliminates manual driver management, removes `webdriver-manager` as a dependency, and works in CI without browser driver setup steps.

**Q4: What is WebDriver BiDi and how does it differ from the current protocol?**  
A: Standard WebDriver is a request-response protocol — you send a command, you get a response. BiDi adds a WebSocket channel so the browser can proactively push events (console logs, network events, DOM mutations). This enables real-time event monitoring that was previously only possible through CDP (Chrome-only).

**Q5: What happens at the network level when you call `driver.click()`?**  
A: Python sends `POST /session/{id}/element/{elementId}/click` with an empty JSON body to the browser driver's local HTTP server (e.g., `localhost:9515`). ChromeDriver translates this to the native Chrome DevTools Protocol command, executes the click in the browser, and returns `{"value": null}` on success.
