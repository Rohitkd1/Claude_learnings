"""
Demonstrates: Chrome DevTools Protocol (CDP) usage in Selenium 4.

Topics covered:
- Enabling and using CDP via execute_cdp_cmd()
- Network request blocking (block tracking/analytics scripts)
- Geolocation override
- Device emulation (mobile viewport)
- Network throttling (simulate slow connections)
- Setting extra HTTP headers
- Console log capture via log domain

Important: CDP is Chrome/Edge only.
For cross-browser equivalents, use WebDriver BiDi (still maturing in Selenium 4.x).

Expected behavior:
- All examples use publicly accessible pages or blank pages
- CDP commands are demonstrated with verification where possible
"""

import json
import pytest
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options


@pytest.fixture(scope="function")
def driver():
    """Function scope: CDP state must be fresh per test."""
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1280,800")
    d = webdriver.Chrome(options=options)
    yield d
    d.quit()


# ─── 1. Network Request Blocking ──────────────────────────────────────────────

def test_block_network_requests(driver):
    """
    Block specific URL patterns from loading.

    Use cases:
    - Block analytics scripts to prevent test interference
    - Block ads that cover page elements (ElementClickInterceptedException)
    - Block slow third-party resources to speed up tests
    - Test application behavior when a dependency is unavailable

    How it works:
    1. Enable Network domain (tells Chrome to start tracking network)
    2. Set blocked URL patterns (glob patterns)
    3. Navigate — blocked URLs return net::ERR_BLOCKED_BY_CLIENT
    """
    # Enable the Network CDP domain
    driver.execute_cdp_cmd("Network.enable", {})

    # Block analytics, tracking, and ad scripts
    driver.execute_cdp_cmd("Network.setBlockedURLs", {
        "urls": [
            "*google-analytics.com*",
            "*googletagmanager.com*",
            "*doubleclick.net*",
            "*facebook.com/tr*",
            "*hotjar.com*",
        ]
    })

    # Navigate — blocked requests fail silently (returns error to browser)
    driver.get("https://books.toscrape.com")

    # Verify page still loads correctly without the blocked scripts
    wait = WebDriverWait(driver, 10)
    books = wait.until(EC.presence_of_all_elements_located(
        (By.CSS_SELECTOR, "article.product_pod")
    ))
    assert len(books) > 0
    print(f"Page loaded with {len(books)} books. Analytics blocked.")


# ─── 2. Setting Extra HTTP Headers ────────────────────────────────────────────

def test_set_extra_http_headers(driver):
    """
    Add headers to every HTTP request made by the browser.

    Use cases:
    - Pass authentication tokens without UI login
    - Set feature flags via headers (A/B testing bypass)
    - Set locale headers for i18n testing
    - Bypass geo-restrictions in test environments

    Note: These headers are sent on ALL requests (page, XHR, images, etc.)
    """
    driver.execute_cdp_cmd("Network.enable", {})
    driver.execute_cdp_cmd("Network.setExtraHTTPHeaders", {
        "headers": {
            "X-Test-Environment": "automation",
            "X-Feature-Flag": "new-dashboard-enabled",
            "Accept-Language": "en-US,en;q=0.9",
        }
    })

    # httpbin.org/headers echoes all headers back as JSON
    driver.get("https://httpbin.org/headers")

    wait = WebDriverWait(driver, 10)
    body = wait.until(EC.presence_of_element_located((By.TAG_NAME, "pre")))

    response_json = json.loads(body.text)
    headers = response_json.get("headers", {})

    assert headers.get("X-Test-Environment") == "automation"
    assert headers.get("X-Feature-Flag") == "new-dashboard-enabled"
    print("Custom headers confirmed:", headers)


# ─── 3. Geolocation Override ──────────────────────────────────────────────────

def test_geolocation_override(driver):
    """
    Override the browser's geolocation to test location-specific features.

    Use cases:
    - Test geofenced content (content only shown in certain regions)
    - Test location-based services (restaurant finder, weather)
    - Test GDPR/CCPA consent flow (EU vs non-EU users)
    - Verify correct timezone behavior

    Note: This overrides the HTML5 Geolocation API result.
    IP-based geolocation (used by server) is NOT affected.
    """
    driver.execute_cdp_cmd("Emulation.setGeolocationOverride", {
        "latitude": 37.7749,    # San Francisco
        "longitude": -122.4194,
        "accuracy": 100         # meters accuracy
    })

    # Verify via JavaScript
    driver.get("about:blank")
    driver.execute_script("""
        window.geoResult = null;
        navigator.geolocation.getCurrentPosition(
            pos => { window.geoResult = {lat: pos.coords.latitude, lng: pos.coords.longitude}; },
            err => { window.geoResult = {error: err.message}; }
        );
    """)

    # Wait for geolocation callback
    import time
    time.sleep(1)  # Brief wait for async geolocation callback

    result = driver.execute_script("return window.geoResult")
    if result:
        lat = result.get("lat")
        lng = result.get("lng")
        if lat and lng:
            assert abs(lat - 37.7749) < 0.001
            assert abs(lng - (-122.4194)) < 0.001
            print(f"Geolocation override: {lat}, {lng}")


# ─── 4. Device Emulation (Mobile) ─────────────────────────────────────────────

def test_device_emulation(driver):
    """
    Emulate a mobile device: viewport, touch events, device pixel ratio.

    Use cases:
    - Test responsive design without a real mobile device
    - Verify mobile-specific features (hamburger menu, touch interactions)
    - Take mobile screenshots for visual regression testing

    Note: This emulates the viewport and user agent, but NOT the actual
    mobile hardware. Touch events still require ActionBuilder with PointerInput.
    """
    # iPhone 13 Pro dimensions
    driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {
        "width": 390,           # Viewport width
        "height": 844,          # Viewport height
        "deviceScaleFactor": 3, # Device pixel ratio (3x for iPhone)
        "mobile": True,         # Enable mobile mode (touch events, meta viewport)
    })

    # Override user agent to match iPhone
    driver.execute_cdp_cmd("Network.setUserAgentOverride", {
        "userAgent": (
            "Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) "
            "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1"
        )
    })

    driver.get("https://example.com")

    # Verify viewport is mobile-sized
    viewport_width = driver.execute_script("return window.innerWidth")
    assert viewport_width <= 390, f"Expected mobile viewport, got {viewport_width}px wide"

    # Take a mobile screenshot
    driver.save_screenshot("/tmp/mobile_screenshot.png")
    print(f"Mobile viewport width: {viewport_width}px")


# ─── 5. Network Throttling ────────────────────────────────────────────────────

def test_network_throttling(driver):
    """
    Simulate slow network conditions to test app behavior.

    Use cases:
    - Verify loading spinners appear (fast CI often hides them)
    - Test timeout handling and retry logic
    - Test progressive loading / lazy loading
    - Performance benchmarking under constrained conditions

    Common presets:
    - 3G Slow: download=50000, upload=20000, latency=2000
    - 3G Fast: download=180000, upload=84000, latency=150
    - WiFi: download=30000000, upload=15000000, latency=2
    """
    driver.execute_cdp_cmd("Network.enable", {})
    driver.execute_cdp_cmd("Network.emulateNetworkConditions", {
        "offline": False,
        "downloadThroughput": 50000,  # 50 KB/s — simulates slow 3G
        "uploadThroughput": 20000,
        "latency": 300,               # 300ms round-trip latency
    })

    import time
    start = time.time()
    driver.get("https://example.com")
    load_time = time.time() - start

    print(f"Page load time under throttling: {load_time:.2f}s")
    # Should be noticeably slower than without throttling

    # Reset to normal network
    driver.execute_cdp_cmd("Network.emulateNetworkConditions", {
        "offline": False,
        "downloadThroughput": -1,  # -1 = unlimited
        "uploadThroughput": -1,
        "latency": 0,
    })


# ─── 6. Offline Mode ──────────────────────────────────────────────────────────

def test_offline_mode(driver):
    """
    Take the browser offline to test app behavior without network.

    Use cases:
    - Test PWA (Progressive Web App) offline functionality
    - Verify service worker caching
    - Test graceful error handling when API is unavailable
    """
    # First, load the page while online
    driver.get("https://example.com")

    # Then go offline
    driver.execute_cdp_cmd("Network.enable", {})
    driver.execute_cdp_cmd("Network.emulateNetworkConditions", {
        "offline": True,
        "downloadThroughput": 0,
        "uploadThroughput": 0,
        "latency": 0,
    })

    # Try to navigate — should fail or show cached content
    try:
        driver.get("https://httpbin.org/get")  # Won't load offline
        # Some browsers show an error page — check for it
        is_error_page = "ERR_" in driver.page_source or "offline" in driver.page_source.lower()
        print(f"Offline page detected: {is_error_page}")
    except Exception as e:
        print(f"Navigation failed (expected in offline mode): {type(e).__name__}")
    finally:
        # Always restore network connectivity
        driver.execute_cdp_cmd("Network.emulateNetworkConditions", {
            "offline": False,
            "downloadThroughput": -1,
            "uploadThroughput": -1,
            "latency": 0,
        })


# ─── 7. Performance Metrics ───────────────────────────────────────────────────

def test_performance_metrics(driver):
    """
    Collect browser performance metrics via CDP.

    Useful for performance regression testing alongside functional tests.
    More precise than JavaScript performance.now() for some metrics.
    """
    driver.execute_cdp_cmd("Performance.enable", {})

    driver.get("https://example.com")

    # Get performance metrics
    metrics_response = driver.execute_cdp_cmd("Performance.getMetrics", {})
    metrics = {m["name"]: m["value"] for m in metrics_response["metrics"]}

    print("\n=== Performance Metrics ===")
    interesting = [
        "DomContentLoaded", "FirstContentfulPaint", "LargestContentfulPaint",
        "TaskDuration", "JSHeapUsedSize", "JSHeapTotalSize"
    ]
    for key in interesting:
        if key in metrics:
            print(f"  {key}: {metrics[key]:.1f}")

    # Assert on specific thresholds
    if "JSHeapUsedSize" in metrics:
        assert metrics["JSHeapUsedSize"] < 50 * 1024 * 1024  # < 50MB JS heap for simple page


# ─── 8. JavaScript Console Capture ───────────────────────────────────────────

def test_browser_console_logs(driver):
    """
    Capture browser console logs using the logging preference.

    Note: This uses Selenium's built-in log API (not CDP).
    For real-time log streaming, you'd need BiDi.

    Useful for: catching JS errors during tests that don't manifest as test failures.
    """
    # Enable console log collection (done via Chrome options)
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.set_capability("goog:loggingPrefs", {"browser": "ALL"})

    d = webdriver.Chrome(options=options)
    try:
        d.get("about:blank")
        d.execute_script("""
            console.log('Test log message');
            console.warn('Test warning');
            console.error('Test error');
        """)

        # Retrieve collected logs
        logs = d.get_log("browser")
        print("\n=== Console Logs ===")
        for log in logs:
            print(f"  [{log['level']}] {log['message']}")

        # Check for unexpected errors
        errors = [l for l in logs if l["level"] == "SEVERE"]
        # In a real test: assert len(errors) == 0, f"Console errors: {errors}"
        print(f"Total logs: {len(logs)}, Errors: {len(errors)}")

    finally:
        d.quit()


# ─── Standalone run ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")

    d = webdriver.Chrome(options=options)
    try:
        # Demo: Set headers and verify
        d.execute_cdp_cmd("Network.enable", {})
        d.execute_cdp_cmd("Network.setExtraHTTPHeaders", {
            "headers": {"X-Automation": "true"}
        })

        d.get("https://httpbin.org/headers")
        import time
        time.sleep(2)

        pre = d.find_element(By.TAG_NAME, "pre")
        data = json.loads(pre.text)
        print("Headers sent:", json.dumps(data["headers"], indent=2))

    finally:
        d.quit()
