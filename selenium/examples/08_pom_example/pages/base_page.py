"""
Base page class: shared utilities inherited by all page objects.

Design decisions:
- All waits are explicit (no implicit_wait — avoids mixing issues)
- Timeout is configurable via environment variable
- find() and click() are wrapped to add retry on StaleElementReferenceException
- BasePage never knows about specific pages — it only provides primitives
"""

import os
import functools
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    StaleElementReferenceException,
    ElementClickInterceptedException,
    TimeoutException,
)


# Read timeout from environment — CI can use longer timeouts than local
DEFAULT_TIMEOUT = int(os.getenv("SELENIUM_TIMEOUT", "10"))


def retry_stale(max_attempts: int = 3):
    """Decorator: retry a method if StaleElementReferenceException occurs."""
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(max_attempts):
                try:
                    return func(*args, **kwargs)
                except StaleElementReferenceException:
                    if attempt == max_attempts - 1:
                        raise  # Give up after max attempts
            return None  # Unreachable but satisfies type checkers
        return wrapper
    return decorator


class BasePage:
    """
    All page objects inherit from this class.

    Provides:
    - Consistent waiting strategy (explicit waits only)
    - Retry logic for stale elements
    - Primitive actions: find, click, type, get_text, is_displayed
    - Screenshot helper
    """

    def __init__(self, driver: WebDriver, timeout: int = DEFAULT_TIMEOUT):
        self.driver = driver
        self.timeout = timeout
        self.wait = WebDriverWait(driver, timeout)

    # ─── Element Finding ─────────────────────────────────────────────────────

    def find(self, locator: tuple) -> WebElement:
        """Find element, waiting for presence in DOM."""
        return self.wait.until(EC.presence_of_element_located(locator))

    def find_visible(self, locator: tuple) -> WebElement:
        """Find element, waiting for it to be visible."""
        return self.wait.until(EC.visibility_of_element_located(locator))

    def find_clickable(self, locator: tuple) -> WebElement:
        """Find element, waiting for it to be clickable (visible + enabled)."""
        return self.wait.until(EC.element_to_be_clickable(locator))

    def find_all(self, locator: tuple) -> list[WebElement]:
        """Find all matching elements (returns empty list if none found)."""
        self.wait.until(EC.presence_of_element_located(locator))
        return self.driver.find_elements(*locator)

    # ─── Actions ─────────────────────────────────────────────────────────────

    @retry_stale(max_attempts=3)
    def click(self, locator: tuple) -> None:
        """Click an element, retrying if it goes stale."""
        self.find_clickable(locator).click()

    @retry_stale(max_attempts=3)
    def type(self, locator: tuple, text: str, clear_first: bool = True) -> None:
        """Type text into an input field."""
        element = self.find_clickable(locator)
        if clear_first:
            element.clear()
        element.send_keys(text)

    @retry_stale(max_attempts=3)
    def get_text(self, locator: tuple) -> str:
        """Get visible text of an element."""
        return self.find(locator).text.strip()

    def get_attribute(self, locator: tuple, attribute: str) -> str | None:
        """Get an element's attribute value."""
        return self.find(locator).get_attribute(attribute)

    # ─── State Checks ────────────────────────────────────────────────────────

    def is_displayed(self, locator: tuple) -> bool:
        """Check if element is visible, without raising an exception if absent."""
        elements = self.driver.find_elements(*locator)
        return bool(elements) and elements[0].is_displayed()

    def is_present(self, locator: tuple) -> bool:
        """Check if element exists in DOM (may be hidden)."""
        return len(self.driver.find_elements(*locator)) > 0

    def wait_for_disappear(self, locator: tuple) -> bool:
        """Wait until element is invisible or removed from DOM."""
        return self.wait.until(EC.invisibility_of_element_located(locator))

    def wait_for_url(self, url_fragment: str) -> bool:
        """Wait until URL contains the given fragment."""
        return self.wait.until(EC.url_contains(url_fragment))

    # ─── JavaScript Utilities ────────────────────────────────────────────────

    def scroll_to(self, locator: tuple) -> None:
        """Scroll element into the viewport center."""
        element = self.find(locator)
        self.driver.execute_script(
            "arguments[0].scrollIntoView({block: 'center', inline: 'nearest'})",
            element
        )

    def js_click(self, locator: tuple) -> None:
        """
        Click via JavaScript — bypasses interactability checks.

        Use only as last resort when native click fails due to
        overlays or browser-specific quirks. Always prefer native click().
        """
        element = self.find(locator)
        self.driver.execute_script("arguments[0].click()", element)

    # ─── Screenshot ──────────────────────────────────────────────────────────

    def screenshot(self, path: str) -> None:
        """Take a full-page screenshot."""
        self.driver.save_screenshot(path)

    @property
    def current_url(self) -> str:
        return self.driver.current_url

    @property
    def page_title(self) -> str:
        return self.driver.title
