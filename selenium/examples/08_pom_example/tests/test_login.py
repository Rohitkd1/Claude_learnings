"""
Login test suite using the Page Object Model mini-framework.

Demonstrates:
- pytest fixtures for driver and page object setup
- Test isolation: each test starts from scratch
- Assertion-only test methods (all interactions in page objects)
- Parametrized tests for multiple credential scenarios
- Using markers for test categorization

Note: These tests target a mock login page injected via JS into about:blank.
In a real project, BASE_URL would point to your staging environment.
"""

import pytest
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options


# ─── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture(scope="function")
def driver():
    """
    Function-scoped driver: fresh browser for each test.

    Why function scope?
    - Test isolation: no shared cookies, session, or DOM state
    - Safe for parallel execution (each test has its own process)
    - Easier debugging: failures don't affect other tests
    """
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1280,800")

    d = webdriver.Chrome(options=options)
    yield d
    d.quit()


@pytest.fixture(scope="function")
def login_page(driver):
    """
    Fixture that provides a LoginPage object with a pre-loaded login form.

    Using JavaScript injection to create a realistic login form in about:blank —
    makes tests runnable without a live server.
    In a real project: driver.get(f"{BASE_URL}/login") instead.
    """
    # Inject a realistic login form
    driver.get("about:blank")
    driver.execute_script("""
        document.body.innerHTML = `
            <style>
                body { font-family: sans-serif; display: flex; justify-content: center; margin-top: 50px; }
                .form-container { width: 320px; padding: 30px; border: 1px solid #ddd; border-radius: 8px; }
                h2 { text-align: center; margin-bottom: 20px; }
                .form-group { margin-bottom: 15px; }
                label { display: block; margin-bottom: 5px; font-weight: bold; }
                input { width: 100%; padding: 8px; border: 1px solid #ccc; border-radius: 4px; box-sizing: border-box; }
                button[type=submit] { width: 100%; padding: 10px; background: #4a90e2; color: white;
                                      border: none; border-radius: 4px; cursor: pointer; font-size: 16px; }
                .alert-error { background: #f8d7da; color: #721c24; padding: 10px;
                               border-radius: 4px; margin-bottom: 15px; display: none; }
                .alert-error.visible { display: block; }
            </style>
            <div class="form-container">
                <h2>Login</h2>
                <div class="alert-error" data-testid="error-msg" id="error-msg"></div>
                <form id="login-form">
                    <div class="form-group">
                        <label for="username">Username</label>
                        <input type="text" id="username" name="username"
                               data-testid="username-input" placeholder="Enter username">
                    </div>
                    <div class="form-group">
                        <label for="password">Password</label>
                        <input type="password" id="password" name="password"
                               data-testid="password-input" placeholder="Enter password">
                    </div>
                    <button type="submit" id="login-btn" data-testid="login-btn">Login</button>
                </form>
                <p style="text-align:center;margin-top:15px">
                    <a href="#" data-testid="forgot-link" id="forgot-link">Forgot password?</a>
                </p>
            </div>
        `;

        // Simulate authentication logic
        document.getElementById('login-form').addEventListener('submit', function(e) {
            e.preventDefault();
            const username = document.getElementById('username').value;
            const password = document.getElementById('password').value;
            const errorDiv = document.getElementById('error-msg');

            // Valid credentials (in real app, this is server-side)
            const valid = {
                'admin@example.com': 'Admin123!',
                'user@example.com': 'User123!'
            };

            if (valid[username] && valid[username] === password) {
                // Successful login — navigate to dashboard
                document.body.innerHTML = `
                    <div data-testid="welcome-heading" style="padding:20px;font-size:24px">
                        Welcome, ${username.split('@')[0]}
                    </div>
                    <nav data-testid="sidebar" style="padding:10px">
                        <a href="#/users" data-testid="nav-users">Users</a>
                        <a href="#/settings" data-testid="nav-settings">Settings</a>
                    </nav>
                    <div class="user-menu-trigger" data-testid="user-menu">${username}</div>
                    <a href="#" data-testid="logout-btn" id="logout-btn">Logout</a>
                `;
                window.location.hash = '/dashboard';
            } else {
                // Failed login
                errorDiv.textContent = 'Invalid credentials. Please try again.';
                errorDiv.classList.add('visible');
                document.getElementById('password').value = '';
            }
        });
    """)

    # Import here to avoid issues with path resolution in examples
    import sys, os
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

    from pages.login_page import LoginPage
    return LoginPage(driver)


# ─── Tests ────────────────────────────────────────────────────────────────────

class TestLoginSuccess:
    """Happy path tests for the login flow."""

    def test_successful_login_with_valid_credentials(self, login_page):
        """
        GIVEN valid admin credentials
        WHEN user submits the login form
        THEN user is redirected to the dashboard and welcomed by name
        """
        dashboard = login_page.login("admin@example.com", "Admin123!")

        # Only assertions here — all interactions were in login_page.login()
        welcome = dashboard.get_welcome_message()
        assert "admin" in welcome.lower(), f"Expected 'admin' in welcome, got: '{welcome}'"

    def test_login_shows_welcome_with_username(self, login_page):
        """Verify that the welcome message contains the username portion."""
        dashboard = login_page.login("user@example.com", "User123!")
        assert "user" in dashboard.get_welcome_message().lower()

    def test_method_chaining(self, login_page):
        """Verify that the fluent API (method chaining) works correctly."""
        # Method chaining reads like a user story
        dashboard = login_page\
            .enter_username("admin@example.com")\
            .enter_password("Admin123!")\
            .click_submit()

        assert dashboard.is_on_dashboard()


class TestLoginFailure:
    """Negative tests for the login flow."""

    @pytest.mark.parametrize("username, password, expected_error", [
        ("wrong@example.com", "Admin123!", "Invalid credentials"),
        ("admin@example.com", "wrong_password", "Invalid credentials"),
        ("admin@example.com", "", "Invalid credentials"),
        ("", "Admin123!", "Invalid credentials"),
    ])
    def test_invalid_credentials_show_error(self, login_page, username, password, expected_error):
        """
        GIVEN invalid credentials
        WHEN user attempts to login
        THEN an error message is shown and user stays on login page

        Parametrized: runs 4 times with different invalid credential combinations.
        This tests the error handling without duplicating test code.
        """
        login_page.login_expecting_error(username, password)

        error_msg = login_page.get_error_message()
        assert error_msg is not None, "Expected error message but none was displayed"
        assert expected_error.lower() in error_msg.lower(), \
            f"Expected '{expected_error}' in error, got: '{error_msg}'"

    def test_error_message_visible_after_failed_login(self, login_page):
        """Verify error message visibility state after failed login."""
        assert not login_page.is_error_displayed(), "Error should not show before submission"

        login_page.login_expecting_error("bad@user.com", "badpass")

        assert login_page.is_error_displayed(), "Error should appear after failed login"

    def test_password_field_cleared_after_failed_login(self, login_page, driver):
        """
        After a failed login, the password field should be cleared for security.
        This prevents shoulder-surfing the password on a retry.
        """
        login_page.enter_username("bad@user.com")\
                  .enter_password("should_be_cleared")\
                  .submit_expecting_error()

        # Password field should be empty after failed login
        password_value = login_page.get_attribute(
            login_page.PASSWORD_INPUT, "value"
        )
        assert password_value == "", \
            f"Password field should be empty after failed login, got: '{password_value}'"


class TestLoginFormBehavior:
    """Tests for login form UI behavior independent of auth outcomes."""

    def test_submit_button_is_enabled_on_page_load(self, login_page):
        """Submit button should be enabled by default (client-side validation is optional)."""
        assert login_page.is_submit_enabled()

    def test_username_field_retains_value_after_failed_login(self, login_page):
        """
        Username should be retained after failed login (so user doesn't have to retype).
        Password should be cleared (security).
        """
        login_page.enter_username("remembered@user.com")\
                  .enter_password("wrong")\
                  .submit_expecting_error()

        # Username should still be there
        username_value = login_page.get_username_value()
        assert username_value == "remembered@user.com"

    def test_forgot_password_link_exists(self, login_page):
        """Verify the forgot password link is visible."""
        assert login_page.is_displayed(login_page.FORGOT_PASSWORD), \
            "Forgot password link should be visible on login page"
