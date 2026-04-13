"""
Dashboard page object.

Represents the page a user lands on after successful login.
Demonstrates: component objects (table), conditional element access,
and returning typed page objects from navigation methods.
"""

from __future__ import annotations
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.support import expected_conditions as EC

from pages.base_page import BasePage


class UserTable:
    """
    Reusable component for the users data table.

    Encapsulates table-specific interactions:
    - Row count
    - Cell value reading
    - Finding rows by column value
    - Clicking action buttons within a row

    This is a component object, not a page object — it represents
    a portion of a page, not a full page.
    """

    ROW_SELECTOR = (By.CSS_SELECTOR, "[data-testid='user-table'] tbody tr")
    CELL_SELECTOR = "td:nth-child({col})"

    def __init__(self, driver: WebDriver):
        from pages.base_page import BasePage
        self._base = BasePage(driver)
        self.driver = driver

    def get_row_count(self) -> int:
        """Return number of rows in the table body."""
        rows = self.driver.find_elements(*self.ROW_SELECTOR)
        return len(rows)

    def get_cell_value(self, row: int, col: int) -> str:
        """
        Get cell value at (row, col) — 1-indexed.

        row=1, col=1 → first cell of first row
        """
        rows = self.driver.find_elements(*self.ROW_SELECTOR)
        if row > len(rows):
            raise IndexError(f"Row {row} doesn't exist (total: {len(rows)})")
        cells = rows[row - 1].find_elements(By.TAG_NAME, "td")
        if col > len(cells):
            raise IndexError(f"Col {col} doesn't exist (total: {len(cells)})")
        return cells[col - 1].text.strip()

    def find_row_with_text(self, text: str, col: int = 1):
        """
        Find the first row where column `col` contains `text`.

        Returns: WebElement (the row) or None if not found.
        """
        rows = self.driver.find_elements(*self.ROW_SELECTOR)
        for row in rows:
            cells = row.find_elements(By.TAG_NAME, "td")
            if col <= len(cells) and text in cells[col - 1].text:
                return row
        return None

    def click_action_in_row(self, row_text: str, action_name: str, col: int = 1) -> None:
        """
        Find a row by text and click a button within it.

        Example: click_action_in_row("Alice", "Edit")
        """
        row = self.find_row_with_text(row_text, col)
        if not row:
            raise ValueError(f"No row found containing '{row_text}' in column {col}")
        buttons = row.find_elements(By.TAG_NAME, "button")
        for btn in buttons:
            if btn.text.strip() == action_name:
                btn.click()
                return
        raise ValueError(f"No button '{action_name}' found in row containing '{row_text}'")


class DashboardPage(BasePage):
    """
    Page Object for the main dashboard.

    URL: /dashboard

    Demonstrates:
    - Component composition (DashboardPage has a UserTable)
    - Navigation to sub-pages
    - Sidebar navigation
    - User profile menu
    """

    # ─── Locators ─────────────────────────────────────────────────────────
    WELCOME_HEADING = (By.CSS_SELECTOR, "[data-testid='welcome-heading'], h1.welcome")
    USER_MENU       = (By.CSS_SELECTOR, "[data-testid='user-menu'], .user-menu-trigger")
    LOGOUT_BTN      = (By.CSS_SELECTOR, "[data-testid='logout-btn'], a[href='/logout']")
    SIDEBAR         = (By.CSS_SELECTOR, "[data-testid='sidebar'], nav.sidebar")
    NOTIFICATION    = (By.CSS_SELECTOR, "[data-testid='notification'], .notification-badge")

    # Sidebar navigation items
    NAV_USERS       = (By.CSS_SELECTOR, "[data-testid='nav-users'], a[href*='/users']")
    NAV_SETTINGS    = (By.CSS_SELECTOR, "[data-testid='nav-settings'], a[href*='/settings']")
    NAV_REPORTS     = (By.CSS_SELECTOR, "[data-testid='nav-reports'], a[href*='/reports']")

    def __init__(self, driver: WebDriver):
        super().__init__(driver)
        # Component composition — DashboardPage contains a UserTable
        self.users_table = UserTable(driver)

    # ─── State Reads ─────────────────────────────────────────────────────

    def get_welcome_message(self) -> str:
        """Return the welcome heading text."""
        return self.get_text(self.WELCOME_HEADING)

    def get_username_from_menu(self) -> str:
        """Return the logged-in username from the user menu."""
        return self.get_text(self.USER_MENU)

    def get_notification_count(self) -> int:
        """Return notification badge count, or 0 if no badge shown."""
        if not self.is_displayed(self.NOTIFICATION):
            return 0
        text = self.get_text(self.NOTIFICATION)
        return int(text) if text.isdigit() else 0

    def is_on_dashboard(self) -> bool:
        """Verify we're actually on the dashboard (URL check)."""
        return "dashboard" in self.current_url

    # ─── Navigation ───────────────────────────────────────────────────────

    def go_to_users(self) -> UsersPage:
        """Navigate to the Users section."""
        self.click(self.NAV_USERS)
        self.wait_for_url("/users")
        return UsersPage(self.driver)

    def go_to_settings(self) -> SettingsPage:
        """Navigate to Settings."""
        self.click(self.NAV_SETTINGS)
        return SettingsPage(self.driver)

    def logout(self) -> LoginPage:
        """
        Log out by opening the user menu and clicking logout.

        Returns: LoginPage — user is redirected to login after logout.
        """
        from pages.login_page import LoginPage

        # Open user menu first
        self.click(self.USER_MENU)
        # Wait for dropdown to appear
        self.find_visible(self.LOGOUT_BTN)
        # Click logout
        self.click(self.LOGOUT_BTN)
        # Wait for redirect to login
        self.wait_for_url("/login")
        return LoginPage(self.driver)


# Placeholder types for navigation targets
class UsersPage(BasePage):
    pass

class SettingsPage(BasePage):
    pass

LoginPage = type("LoginPage", (BasePage,), {})  # Placeholder to avoid circular import
