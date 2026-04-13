"""
Login page object.

Design decisions:
- Locators as class-level constants (change in one place)
- Actions return the appropriate next page (fluent API)
- No assertions — the test class asserts; this class acts
- get_error_message() returns None (not raises) when no error present
"""

from __future__ import annotations
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver

from pages.base_page import BasePage


class LoginPage(BasePage):
    """
    Page Object for the login form.

    URL: /login

    Covers:
    - Standard username/password login
    - Error message retrieval on failed login
    - Forgot password link navigation
    """

    # ─── Locators ────────────────────────────────────────────────────────────
    # Store as class constants — update here when UI changes

    # Using data-testid is the preferred locator strategy
    # Falls back to semantic attributes if data-testid isn't available
    USERNAME_INPUT  = (By.CSS_SELECTOR, "[data-testid='username-input'], #username, input[name='username']")
    PASSWORD_INPUT  = (By.CSS_SELECTOR, "[data-testid='password-input'], #password, input[name='password']")
    SUBMIT_BUTTON   = (By.CSS_SELECTOR, "[data-testid='login-btn'], button[type='submit'], #login-btn")
    ERROR_MESSAGE   = (By.CSS_SELECTOR, "[data-testid='error-msg'], .alert-error, .error-message")
    FORGOT_PASSWORD = (By.CSS_SELECTOR, "[data-testid='forgot-link'], a[href*='forgot']")
    REMEMBER_ME     = (By.CSS_SELECTOR, "[data-testid='remember-me'], input[name='rememberMe']")

    def __init__(self, driver: WebDriver):
        super().__init__(driver)

    # ─── Navigation ──────────────────────────────────────────────────────────

    def navigate(self, base_url: str) -> LoginPage:
        """Navigate directly to the login page."""
        self.driver.get(f"{base_url}/login")
        # Wait for the form to be ready before returning
        self.find_clickable(self.SUBMIT_BUTTON)
        return self

    # ─── Input Actions ───────────────────────────────────────────────────────

    def enter_username(self, username: str) -> LoginPage:
        """Type into the username field."""
        self.type(self.USERNAME_INPUT, username)
        return self  # Return self for method chaining

    def enter_password(self, password: str) -> LoginPage:
        """Type into the password field."""
        self.type(self.PASSWORD_INPUT, password)
        return self

    def check_remember_me(self) -> LoginPage:
        """Click the 'Remember me' checkbox."""
        if not self.find(self.REMEMBER_ME).is_selected():
            self.click(self.REMEMBER_ME)
        return self

    # ─── Submit Actions ───────────────────────────────────────────────────────

    def click_submit(self) -> DashboardPage:
        """
        Click the submit/login button.

        Returns DashboardPage — assumes login was successful.
        If you expect login to fail, use submit_with_invalid_credentials()
        which returns LoginPage.
        """
        from pages.dashboard_page import DashboardPage  # Avoid circular import
        self.click(self.SUBMIT_BUTTON)
        return DashboardPage(self.driver)

    def submit_expecting_error(self) -> LoginPage:
        """
        Click submit when expecting login to fail.

        Returns self (LoginPage) — the page stays on the login form.
        """
        self.click(self.SUBMIT_BUTTON)
        # Wait for error message to appear before returning
        self.find(self.ERROR_MESSAGE)
        return self

    # ─── High-level Actions (combine steps for convenience) ─────────────────

    def login(self, username: str, password: str) -> DashboardPage:
        """
        Complete login flow: enter credentials and submit.

        This is the 'happy path' — use when you expect successful login.
        Returns: DashboardPage
        """
        from pages.dashboard_page import DashboardPage
        self.enter_username(username)\
            .enter_password(password)\
            .click_submit()
        return DashboardPage(self.driver)

    def login_expecting_error(self, username: str, password: str) -> LoginPage:
        """
        Attempt login with credentials expected to fail.

        Returns: LoginPage (stays on login form)
        """
        self.enter_username(username)
        self.enter_password(password)
        return self.submit_expecting_error()

    # ─── Link Navigation ──────────────────────────────────────────────────────

    def click_forgot_password(self) -> ForgotPasswordPage:
        """Navigate to the forgot password page."""
        from pages.dashboard_page import DashboardPage  # Just for type reference
        self.click(self.FORGOT_PASSWORD)
        # Return appropriate page object — import here to avoid circular imports
        # In a real project, you'd have a ForgotPasswordPage
        return self  # Placeholder — replace with: return ForgotPasswordPage(self.driver)

    # ─── State Reads ──────────────────────────────────────────────────────────

    def get_error_message(self) -> str | None:
        """
        Return the error message text, or None if no error is shown.

        Note: Returns None instead of raising an exception —
        the test decides whether an error being present is a pass or fail.
        """
        if self.is_displayed(self.ERROR_MESSAGE):
            return self.get_text(self.ERROR_MESSAGE)
        return None

    def is_error_displayed(self) -> bool:
        """Check if an error message is currently visible."""
        return self.is_displayed(self.ERROR_MESSAGE)

    def get_username_value(self) -> str:
        """Read the current value of the username field."""
        return self.get_attribute(self.USERNAME_INPUT, "value") or ""

    def is_submit_enabled(self) -> bool:
        """Check if the submit button is enabled."""
        return self.find(self.SUBMIT_BUTTON).is_enabled()


# Type alias (used in return type hints above to avoid circular imports)
ForgotPasswordPage = LoginPage  # Placeholder
