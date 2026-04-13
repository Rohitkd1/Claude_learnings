"""
Demonstrates: Explicit waits, FluentWait, and custom ExpectedConditions.

Topics covered:
- WebDriverWait with built-in EC conditions
- FluentWait with custom poll interval and ignored exceptions
- Writing custom ExpectedConditions (callable pattern)
- The danger of mixing implicit + explicit waits
- Waiting for non-element conditions (URL, title, JS state)

Expected behavior:
- Tests run against publicly accessible pages
- Demonstrates all wait patterns with explanations
"""

import time
from typing import Callable
import pytest
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support.wait import WebDriverWait as FluentWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.remote.webelement import WebElement
from selenium.common.exceptions import (
    NoSuchElementException,
    StaleElementReferenceException,
    TimeoutException,
)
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


# ─── 1. Built-in ExpectedConditions ───────────────────────────────────────────

def test_presence_vs_visibility_vs_clickable(driver):
    """
    Three levels of element readiness — pick the right one for your use case.

    presence_of_element_located:
    - Element exists in DOM (may be display:none or behind another element)
    - Use for: reading text from a hidden element, checking element exists

    visibility_of_element_located:
    - Element is in DOM AND visible (display != none, opacity > 0, size > 0)
    - Use for: verifying element appears after animation completes

    element_to_be_clickable:
    - Element is visible AND enabled (not disabled attribute)
    - Use for: buttons, links, inputs before clicking/typing
    - This is the safest choice for most interactions
    """
    driver.get("https://books.toscrape.com")
    wait = WebDriverWait(driver, timeout=10)

    # presence — element just needs to be in DOM
    # Use for: non-interactive reads, existence checks
    nav = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "nav")))
    assert nav is not None

    # visibility — element must be visible
    # More strict than presence, less strict than clickable
    header = wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR, "header")))
    assert header.is_displayed()

    # clickable — most appropriate for buttons/links/inputs
    next_link = wait.until(EC.element_to_be_clickable(
        (By.CSS_SELECTOR, "li.next a")
    ))
    assert next_link.is_enabled()


def test_wait_for_url_and_title(driver):
    """
    Waiting for non-element conditions.

    Use these after navigation to verify you landed on the right page
    before attempting element interactions.
    """
    driver.get("https://books.toscrape.com")
    wait = WebDriverWait(driver, 10)

    # URL conditions
    wait.until(EC.url_contains("toscrape"))
    wait.until(EC.url_matches(r".*books\.toscrape\.com.*"))

    # Title conditions
    wait.until(EC.title_contains("Books"))
    wait.until(EC.title_is("All products | Books to Scrape - Sandbox"))


def test_wait_for_element_disappear(driver):
    """
    Waiting for elements to DISAPPEAR is as important as waiting for them to appear.

    Loading spinners, overlays, and modals must disappear before you interact.
    The pattern: wait for loading indicator invisibility, then interact.
    """
    driver.get("https://books.toscrape.com")
    wait = WebDriverWait(driver, 10)

    # invisibility_of_element_located: waits until element is gone or hidden
    # Returns True when element is invisible, False while visible
    # Very useful for loading spinners:
    # wait.until(EC.invisibility_of_element_located((By.CSS_SELECTOR, ".loading-spinner")))

    # For this demo: verify the cookiebar (if present) is not blocking
    # If no cookie bar exists, this returns True immediately
    is_blocked = driver.find_elements(By.CSS_SELECTOR, ".cookie-bar")
    if is_blocked:
        wait.until(EC.invisibility_of_element_located((By.CSS_SELECTOR, ".cookie-bar")))


def test_wait_for_multiple_elements(driver):
    """
    presence_of_all_elements_located: waits until AT LEAST ONE element exists.

    Despite the name, it waits for at least one match, not all.
    Use when you need to know the list is non-empty before iterating.
    """
    driver.get("https://books.toscrape.com")
    wait = WebDriverWait(driver, 10)

    # Returns list of all matching elements once at least one is present
    books = wait.until(EC.presence_of_all_elements_located(
        (By.CSS_SELECTOR, "article.product_pod")
    ))
    assert len(books) == 20  # 20 books per page


def test_wait_for_text_in_element(driver):
    """
    text_to_be_present_in_element: polls until element contains specific text.

    Use case: Verify that an async operation completed by checking the result text.
    """
    driver.get("https://books.toscrape.com")
    wait = WebDriverWait(driver, 10)

    # Wait until the header section contains "Books"
    wait.until(EC.text_to_be_present_in_element(
        (By.CSS_SELECTOR, ".page-header h1"),
        "Books"  # Substring match
    ))

    # text_to_be_present_in_element_value: for input field values
    # wait.until(EC.text_to_be_present_in_element_value((By.ID, "search"), "query"))


# ─── 2. Custom ExpectedConditions ─────────────────────────────────────────────

def element_has_css_class(locator: tuple, css_class: str) -> Callable:
    """
    Custom EC: wait until an element has a specific CSS class.

    Pattern: outer function takes parameters, returns a closure that takes `driver`.
    WebDriverWait calls the closure repeatedly until it returns truthy.

    Return truthy (element or True) to stop polling.
    Return falsy (False or None) to continue polling.
    """
    def condition(driver: WebDriver) -> WebElement | bool:
        try:
            element = driver.find_element(*locator)
            classes = element.get_attribute("class").split()
            if css_class in classes:
                return element  # Return element — truthy and useful to caller
            return False        # Not ready yet — keep polling
        except NoSuchElementException:
            return False        # Element not in DOM yet

    return condition


def element_count_at_least(locator: tuple, min_count: int) -> Callable:
    """Custom EC: wait until at least N elements match the locator."""
    def condition(driver: WebDriver) -> list[WebElement] | bool:
        elements = driver.find_elements(*locator)
        if len(elements) >= min_count:
            return elements
        return False
    return condition


def attribute_equals(locator: tuple, attribute: str, value: str) -> Callable:
    """Custom EC: wait until element's attribute equals a specific value."""
    def condition(driver: WebDriver) -> WebElement | bool:
        try:
            element = driver.find_element(*locator)
            if element.get_attribute(attribute) == value:
                return element
            return False
        except (NoSuchElementException, StaleElementReferenceException):
            return False
    return condition


def test_custom_expected_conditions(driver):
    """
    Demonstrate custom EC usage.
    """
    driver.get("https://books.toscrape.com")
    wait = WebDriverWait(driver, 10)

    # Wait for at least 20 book articles to be present
    books = wait.until(element_count_at_least(
        (By.CSS_SELECTOR, "article.product_pod"),
        min_count=20
    ))
    assert len(books) >= 20

    # Wait for an element to have a specific data attribute value
    # (Using a known attribute on this page)
    nav = wait.until(attribute_equals(
        (By.CSS_SELECTOR, "nav"),
        "class",
        "breadcrumb"  # Adjust to actual attribute value on the target page
    ))
    # If nav doesn't have class="breadcrumb", this will timeout (expected here)
    # Demonstrates the pattern regardless


def test_lambda_condition(driver):
    """
    Lambda as ExpectedCondition: quick one-off conditions without a named function.

    Use for simple, one-time conditions. For reusable conditions, write a named function.
    """
    driver.get("https://books.toscrape.com")
    wait = WebDriverWait(driver, 10)

    # Wait for document.readyState to be "complete"
    # Useful for pages with page_load_strategy="none"
    wait.until(lambda d: d.execute_script("return document.readyState") == "complete")

    # Wait for at least 5 elements to exist
    wait.until(lambda d: len(d.find_elements(By.CSS_SELECTOR, "article")) >= 5)


# ─── 3. FluentWait — Full Configurability ─────────────────────────────────────

def test_fluent_wait_with_ignored_exceptions(driver):
    """
    FluentWait (same class as WebDriverWait) exposes all configuration options.

    Key parameters:
    - timeout: maximum total wait time
    - poll_frequency: how often to call the condition (default 500ms)
    - ignored_exceptions: exceptions to swallow during polling

    Use ignored_exceptions=StaleElementReferenceException when the DOM
    might be updating during the wait, causing intermediate stale references.
    """
    driver.get("https://books.toscrape.com")

    # WebDriverWait IS FluentWait — same class, same parameters
    wait = WebDriverWait(
        driver,
        timeout=10,
        poll_frequency=0.25,  # Check every 250ms instead of default 500ms
        ignored_exceptions=[
            StaleElementReferenceException,  # Retry if DOM updates during wait
            NoSuchElementException,          # Retry if element not yet in DOM
        ]
    )

    books = wait.until(
        EC.presence_of_all_elements_located((By.CSS_SELECTOR, "article.product_pod"))
    )
    assert len(books) > 0


# ─── 4. Timeout Handling ──────────────────────────────────────────────────────

def test_timeout_handling_with_screenshot(driver, tmp_path):
    """
    When a wait times out, capture diagnostic information.

    Don't just let TimeoutException propagate — take a screenshot and log
    the page state so CI failures are debuggable.
    """
    driver.get("https://books.toscrape.com")
    wait = WebDriverWait(driver, timeout=2)  # Short timeout to demonstrate

    try:
        # This element doesn't exist — will timeout
        wait.until(EC.presence_of_element_located((By.ID, "nonexistent-element-xyz")))
    except TimeoutException:
        # Capture diagnostic info before propagating
        screenshot_path = tmp_path / "timeout_state.png"
        driver.save_screenshot(str(screenshot_path))
        print(f"[DEBUG] Timeout screenshot: {screenshot_path}")
        print(f"[DEBUG] Current URL: {driver.current_url}")
        print(f"[DEBUG] Page title: {driver.title}")
        # Re-raise with context, or handle gracefully depending on test intent
        # raise  # Uncomment to make test fail as expected


# ─── 5. WHY Implicit + Explicit = Bad ────────────────────────────────────────

def test_why_not_to_mix_waits():
    """
    Demonstrates WHY mixing implicit and explicit waits is broken.

    This test creates its own driver to show the configuration.
    DO NOT use this pattern in real tests.
    """
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")

    d = webdriver.Chrome(options=options)
    try:
        # Set implicit wait
        d.implicitly_wait(5)  # Every find_element polls up to 5 seconds

        d.get("https://books.toscrape.com")

        # Now use explicit wait for 10 seconds
        wait = WebDriverWait(d, 10)

        # PROBLEM: WebDriverWait calls find_element internally.
        # With implicitly_wait=5, find_element blocks for up to 5s.
        # If element doesn't exist:
        #   - find_element raises NoSuchElementException after 5s
        #   - WebDriverWait catches it and retries... but each retry blocks 5s
        #   - Result: timeout behavior is unpredictable
        # NEVER mix these two approaches.

        # CORRECT: use only explicit waits (no implicit wait)
        # d.implicitly_wait(0)  # Disabled — use only explicit waits

        element = wait.until(EC.presence_of_element_located(
            (By.CSS_SELECTOR, "article.product_pod")
        ))
        assert element is not None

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
        d.get("https://books.toscrape.com")
        wait = WebDriverWait(d, 10)

        # Demonstrate custom EC
        books = wait.until(element_count_at_least(
            (By.CSS_SELECTOR, "article.product_pod"),
            min_count=10
        ))
        print(f"Loaded {len(books)} books")

    finally:
        d.quit()
