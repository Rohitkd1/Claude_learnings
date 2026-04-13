"""
Demonstrates: Selenium driver lifecycle, navigation, page info, screenshots.

Topics covered:
- Creating and quitting WebDriver (Selenium Manager — no manual driver download)
- Navigation commands: get, back, forward, refresh
- Reading page state: title, URL, page source
- Taking screenshots: full page and element-level
- Best practices: function-scoped fixtures, headless mode, teardown

Expected behavior:
- Opens example.com, captures title and URL
- Navigates to another page and back
- Takes a screenshot to /tmp/screenshot.png
"""

import os
import pytest
from selenium import webdriver
from selenium.webdriver.chrome.options import Options


# ─── Driver Factory ───────────────────────────────────────────────────────────

def create_driver(headless: bool = True) -> webdriver.Chrome:
    """
    Create a Chrome WebDriver instance.

    Selenium Manager (4.6+) automatically downloads the correct chromedriver.
    No manual setup needed — just 'pip install selenium'.
    """
    options = Options()

    if headless:
        # '--headless=new' uses the same rendering engine as headed mode.
        # Old '--headless' (without '=new') used a different rendering pipeline.
        options.add_argument("--headless=new")

    # Required in Docker/CI environments
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")

    # Set a consistent window size for screenshots
    options.add_argument("--window-size=1920,1080")

    # Suppress browser logs in output
    options.add_experimental_option("excludeSwitches", ["enable-logging"])

    return webdriver.Chrome(options=options)


# ─── pytest Fixture ───────────────────────────────────────────────────────────

@pytest.fixture(scope="function")
def driver():
    """
    Function-scoped fixture: each test gets a fresh driver.

    Why function scope (not session)?
    - Tests are isolated — no shared browser state (cookies, cache, history)
    - Easier to debug: each test starts from a clean slate
    - Safer for parallel execution
    """
    d = create_driver(headless=True)
    yield d
    # Teardown: always runs, even if the test fails
    d.quit()


# ─── Tests ────────────────────────────────────────────────────────────────────

def test_basic_navigation(driver):
    """Demonstrate: get, title, current_url."""
    driver.get("https://example.com")

    # driver.title reads the <title> tag
    assert "Example Domain" in driver.title

    # current_url reflects the final URL after any redirects
    assert driver.current_url == "https://example.com/"

    print(f"Title: {driver.title}")
    print(f"URL: {driver.current_url}")


def test_back_and_forward(driver):
    """
    Demonstrate: back(), forward() navigation.

    Important: back/forward require actual navigation history.
    driver.get() replaces the current history entry by default.
    """
    driver.get("https://example.com")
    original_url = driver.current_url  # "https://example.com/"

    # Click the "More information..." link to navigate to IANA
    driver.find_element("css selector", "a").click()

    # We're now on a different page
    assert driver.current_url != original_url

    # Navigate back
    driver.back()
    assert driver.current_url == original_url, "back() should return to example.com"

    # Navigate forward again
    driver.forward()
    assert driver.current_url != original_url, "forward() should go to the linked page"


def test_refresh(driver):
    """
    Demonstrate: refresh() — equivalent to pressing F5.

    Use case: Verify that page state persists across refresh (e.g., logged-in session via cookies).
    """
    driver.get("https://example.com")
    title_before = driver.title

    driver.refresh()

    # After refresh, title should be the same (this is a static page)
    assert driver.title == title_before


def test_page_source(driver):
    """
    Demonstrate: driver.page_source for HTML inspection.

    Use cases:
    - Verify meta tags
    - Check for content that isn't visible in DOM (e.g., structured data)
    - Debug when find_element fails unexpectedly
    """
    driver.get("https://example.com")

    source = driver.page_source  # Full HTML of the page

    assert "<html" in source.lower()
    assert "Example Domain" in source


def test_screenshot_full_page(driver, tmp_path):
    """
    Demonstrate: Full page screenshot.

    tmp_path is a pytest built-in fixture that provides a unique temp directory per test.
    This is better than hardcoding /tmp — avoids conflicts in parallel runs.
    """
    driver.get("https://example.com")

    screenshot_path = tmp_path / "full_page.png"

    # save_screenshot saves a PNG to the given path
    driver.save_screenshot(str(screenshot_path))

    # Verify the file was created and has content
    assert screenshot_path.exists()
    assert screenshot_path.stat().st_size > 0

    print(f"Screenshot saved to: {screenshot_path}")


def test_screenshot_as_bytes(driver):
    """
    Demonstrate: Screenshot as binary/base64 for embedding in reports.

    Allure and pytest-html can embed base64 screenshots directly in the report
    without writing to disk.
    """
    driver.get("https://example.com")

    # Binary PNG bytes — can be written to file or embedded in report
    png_bytes = driver.get_screenshot_as_png()
    assert isinstance(png_bytes, bytes)
    assert len(png_bytes) > 1000  # A real screenshot is never this small

    # Base64 string — for embedding in HTML reports
    b64_string = driver.get_screenshot_as_base64()
    assert isinstance(b64_string, str)
    # In an HTML report: <img src="data:image/png;base64,{b64_string}">


def test_element_screenshot(driver, tmp_path):
    """
    Demonstrate: Selenium 4 element-level screenshot.

    Crops just the element from the viewport — no manual PIL/Pillow needed.
    Useful for visual regression testing of specific components.
    """
    driver.get("https://example.com")

    heading = driver.find_element("css selector", "h1")

    element_path = tmp_path / "heading_element.png"
    heading.screenshot(str(element_path))

    assert element_path.exists()
    print(f"Element screenshot: {element_path}")


# ─── Standalone run (without pytest) ─────────────────────────────────────────

if __name__ == "__main__":
    """
    Run this file directly to see the driver in action.
    $ python 01_basic_navigation.py
    """
    d = create_driver(headless=False)  # Headed mode so you can see the browser
    try:
        d.get("https://example.com")
        print(f"Title: {d.title}")
        print(f"URL:   {d.current_url}")

        d.save_screenshot("/tmp/example_com.png")
        print("Screenshot saved to /tmp/example_com.png")

    finally:
        d.quit()  # Always quit in finally — prevents zombie chromedriver processes
