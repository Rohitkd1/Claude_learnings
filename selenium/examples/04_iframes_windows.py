"""
Demonstrates: iFrame switching, multiple window/tab handling, and alert dialogs.

Topics covered:
- switch_to.frame() by name, id, index, and WebElement
- Nested iFrame navigation (step-by-step)
- Context manager pattern for safe frame switching
- Multiple windows: capturing handles before/after open
- switch_to.new_window() — Selenium 4 API
- JavaScript alerts, confirm, and prompt dialogs

Expected behavior:
- Uses publicly accessible pages that contain iframes and demonstrable patterns
- Some demos use JavaScript to inject test scenarios
"""

import pytest
from contextlib import contextmanager
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.alert import Alert
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import NoAlertPresentException, TimeoutException
from selenium.webdriver.chrome.options import Options


@pytest.fixture(scope="module")
def driver():
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    d = webdriver.Chrome(options=options)
    yield d
    d.quit()


# ─── Context Manager for iFrame Safety ────────────────────────────────────────

@contextmanager
def in_frame(driver, locator_or_name):
    """
    Safe iFrame context manager.

    Guarantees switch back to default content, even if an exception occurs
    inside the 'with' block. Without this, a failed test mid-frame leaves
    the driver's context inside the frame — breaking all subsequent tests.
    """
    if isinstance(locator_or_name, tuple):
        # Locator tuple — wait for frame and switch
        WebDriverWait(driver, 10).until(
            EC.frame_to_be_available_and_switch_to_it(locator_or_name)
        )
    else:
        # String (name or id)
        driver.switch_to.frame(locator_or_name)
    try:
        yield
    finally:
        # Always return to main document — even on exception
        driver.switch_to.default_content()


# ─── 1. Basic iFrame Switching ────────────────────────────────────────────────

def test_iframe_switching_by_element(driver):
    """
    Switch to an iFrame by finding it as a WebElement first.

    This is the most robust approach because:
    - It waits for the frame to be present (via WebDriverWait)
    - It uses a proper locator (CSS/XPath) rather than fragile index or name
    - It works even if the frame's name/id attribute changes
    """
    # Use W3Schools iframe demo page
    driver.get("https://www.w3schools.com/tags/tryit.asp?filename=tryhtml_iframe")

    wait = WebDriverWait(driver, 10)

    # Wait for the frame to be available and switch into it
    wait.until(EC.frame_to_be_available_and_switch_to_it(
        (By.CSS_SELECTOR, "iframe#iframeResult")
    ))

    # Now we are inside the iframe context
    # All find_element calls from here search within the iframe's DOM
    body = driver.find_element(By.TAG_NAME, "body")
    assert body is not None

    # Return to main document
    driver.switch_to.default_content()

    # Verify we're back — find element that's in main page, not iframe
    editor = driver.find_element(By.CSS_SELECTOR, ".trytopcontainer")
    assert editor is not None


def test_iframe_context_manager(driver):
    """
    Using the context manager for cleaner, safer iFrame interactions.
    """
    driver.get("https://www.w3schools.com/tags/tryit.asp?filename=tryhtml_iframe")

    with in_frame(driver, (By.CSS_SELECTOR, "iframe#iframeResult")):
        # Inside the frame context
        # Any exception here still triggers the finally block in __exit__
        body_text = driver.find_element(By.TAG_NAME, "body").text
        # Expected: text from the iframe content

    # We're back in main context
    main_content = driver.find_element(By.CSS_SELECTOR, ".trytopcontainer")
    assert main_content is not None


def test_iframe_created_dynamically(driver):
    """
    Handle iFrames injected into the page dynamically (e.g., by ad scripts or payment SDKs).

    The key: wait for the frame to be available before switching.
    EC.frame_to_be_available_and_switch_to_it handles this.
    """
    # Create a page with a dynamically-injected iframe
    driver.get("about:blank")
    driver.execute_script("""
        // Simulate a payment SDK injecting an iframe after a delay
        setTimeout(() => {
            var iframe = document.createElement('iframe');
            iframe.id = 'dynamic-payment-frame';
            iframe.srcdoc = '<p id="card-number-field">Card input here</p>';
            document.body.appendChild(iframe);
        }, 500);
    """)

    wait = WebDriverWait(driver, 5)

    # Wait for dynamically created frame to appear and switch
    wait.until(EC.frame_to_be_available_and_switch_to_it(
        (By.ID, "dynamic-payment-frame")
    ))

    # Now inside the iframe
    field = wait.until(EC.presence_of_element_located((By.ID, "card-number-field")))
    assert field.text == "Card input here"

    driver.switch_to.default_content()


def test_nested_iframes(driver):
    """
    Navigating nested iFrames — must switch step by step.

    You CANNOT jump directly to a deeply nested frame.
    Path: default_content → outer_frame → inner_frame

    To go back, either:
    - switch_to.parent_frame() — one level up
    - switch_to.default_content() — all the way to top
    """
    driver.get("about:blank")

    # Create nested iframe structure via JavaScript
    driver.execute_script("""
        document.body.innerHTML = `
            <iframe id="outer" srcdoc="
                <iframe id='inner' srcdoc='<p id=target>Deep content</p>'></iframe>
            "></iframe>
        `;
    """)

    wait = WebDriverWait(driver, 5)

    # Step 1: Enter outer frame
    wait.until(EC.frame_to_be_available_and_switch_to_it((By.ID, "outer")))

    # Step 2: From outer frame, enter inner frame
    wait.until(EC.frame_to_be_available_and_switch_to_it((By.ID, "inner")))

    # Step 3: Interact with deep content
    target = wait.until(EC.presence_of_element_located((By.ID, "target")))
    assert target.text == "Deep content"

    # Go up one level (to outer frame)
    driver.switch_to.parent_frame()
    # Now in outer frame context — can interact with outer frame elements

    # Return all the way to main document
    driver.switch_to.default_content()


# ─── 2. Multiple Windows / Tabs ───────────────────────────────────────────────

def test_open_new_window_selenium4(driver):
    """
    Selenium 4: Open a new tab/window programmatically.

    switch_to.new_window("tab") — opens a new empty tab
    switch_to.new_window("window") — opens a new browser window
    """
    driver.get("https://example.com")
    original_handle = driver.current_window_handle

    # Open a new tab (Selenium 4 API)
    driver.switch_to.new_window("tab")

    # Now in the new tab — no URL loaded yet
    driver.get("https://httpbin.org/get")

    assert driver.current_url == "https://httpbin.org/get"
    assert driver.current_window_handle != original_handle

    # Close this tab and switch back to original
    driver.close()
    driver.switch_to.window(original_handle)

    # Back to original tab
    assert "example.com" in driver.current_url


def test_link_opens_new_tab(driver):
    """
    Handle links that open in a new tab (target="_blank").

    Pattern: capture handles before clicking, click, compute difference,
    switch to the new window.

    This is more reliable than driver.window_handles[-1] because:
    - The new window might not be the last in the list
    - Other windows might already be open
    """
    driver.get("https://example.com")

    # Capture all current window handles before the click
    handles_before = set(driver.window_handles)

    # Open a new tab by navigating (simulating target=_blank behavior)
    driver.execute_script("window.open('https://httpbin.org/status/200', '_blank')")

    # Wait for the new window to appear
    WebDriverWait(driver, 5).until(EC.number_of_windows_to_be(len(handles_before) + 1))

    # Find the new window handle
    handles_after = set(driver.window_handles)
    new_handle = (handles_after - handles_before).pop()

    # Switch to the new window
    driver.switch_to.window(new_handle)
    assert "httpbin.org" in driver.current_url

    # Close new window and return
    driver.close()

    # Must switch back — close() closes the window but doesn't auto-switch
    remaining_handle = (handles_before - {driver.current_window_handle}).pop() \
        if handles_before - {driver.current_window_handle} else list(handles_before)[0]
    driver.switch_to.window(list(handles_before)[0])


# ─── 3. Alerts and Dialogs ────────────────────────────────────────────────────

def test_javascript_alert(driver):
    """
    Handle JavaScript alert() dialogs.

    Alerts block the browser — no other interaction possible until dismissed.
    Always wait for the alert before accessing it.
    """
    driver.get("about:blank")

    # Trigger a JavaScript alert
    driver.execute_script("alert('Test alert message');")

    # Wait for alert to be present
    WebDriverWait(driver, 3).until(EC.alert_is_present())

    # Switch to the alert
    alert = driver.switch_to.alert

    # Read the message
    assert alert.text == "Test alert message"

    # Dismiss (click OK for alerts)
    alert.accept()


def test_javascript_confirm(driver):
    """
    Handle JavaScript confirm() dialogs — OK or Cancel.

    accept() → clicks OK (returns True to JavaScript)
    dismiss() → clicks Cancel (returns False to JavaScript)
    """
    driver.get("about:blank")

    # Set up a listener to capture the confirm result
    driver.execute_script("""
        window.confirmResult = null;
        setTimeout(() => {
            window.confirmResult = confirm('Delete this item?');
        }, 100);
    """)

    WebDriverWait(driver, 3).until(EC.alert_is_present())
    alert = driver.switch_to.alert
    assert "Delete this item?" in alert.text

    alert.accept()  # Click OK → confirmResult = true

    result = driver.execute_script("return window.confirmResult")
    assert result is True


def test_javascript_prompt(driver):
    """
    Handle JavaScript prompt() dialogs — text input + OK/Cancel.

    send_keys() sets the input text in the prompt.
    accept() confirms; dismiss() cancels (ignores the input).
    """
    driver.get("about:blank")

    driver.execute_script("""
        window.promptResult = null;
        setTimeout(() => {
            window.promptResult = prompt('Enter your name:', 'default');
        }, 100);
    """)

    WebDriverWait(driver, 3).until(EC.alert_is_present())
    alert = driver.switch_to.alert

    # Type into the prompt
    alert.send_keys("Test User")
    alert.accept()

    result = driver.execute_script("return window.promptResult")
    assert result == "Test User"


def test_unexpected_alert_handling(driver):
    """
    Handle cases where an alert appears unexpectedly during normal interactions.

    This often happens with session expiry, server errors, or
    poorly-designed legacy apps that use alerts for notifications.
    """
    driver.get("about:blank")

    # Simulate an alert appearing during an action
    driver.execute_script("""
        // Alert will appear 100ms after any click
        document.body.addEventListener('click', () => {
            setTimeout(() => alert('Session expired!'), 100);
        });
        document.body.innerHTML = '<button id="action-btn">Click me</button>';
    """)

    # Click the button
    driver.find_element(By.ID, "action-btn").click()

    try:
        # Try to interact — but alert might appear
        WebDriverWait(driver, 2).until(EC.alert_is_present())
        alert = driver.switch_to.alert
        print(f"Unexpected alert: {alert.text}")
        alert.accept()
        # Optionally retry the action after dismissing
    except TimeoutException:
        pass  # No alert appeared — continue normally


# ─── Standalone run ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")

    d = webdriver.Chrome(options=options)
    try:
        # Demo: iFrame switching
        d.get("about:blank")
        d.execute_script("""
            document.body.innerHTML =
                '<iframe id="demo" srcdoc="<p id=msg>Hello from iframe!</p>"></iframe>';
        """)

        wait = WebDriverWait(d, 5)
        wait.until(EC.frame_to_be_available_and_switch_to_it((By.ID, "demo")))
        msg = wait.until(EC.presence_of_element_located((By.ID, "msg")))
        print(f"Message inside iframe: {msg.text}")

        d.switch_to.default_content()
        print("Back in main context")

    finally:
        d.quit()
