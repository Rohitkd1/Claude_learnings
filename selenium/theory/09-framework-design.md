# 09 — Framework Design: POM, Page Factory, Screenplay

## What Interviewers Ask

- "What is the Page Object Model and what problem does it solve?"
- "What's wrong with keeping all locators and actions in the test class?"
- "How do you structure a POM framework? Walk me through a real example."
- "What is the Screenplay pattern and how does it improve on POM?"
- "How do you design a framework that supports multiple environments and browsers?"

---

## Why Framework Design Matters

Without a framework, test code becomes:
- **Duplicated** — same locator in 20 tests; one UI change breaks all 20
- **Fragile** — test logic tangled with UI interaction code
- **Unreadable** — `driver.find_element(By.XPATH, "//div[3]/span/button").click()` everywhere
- **Hard to maintain** — onboarding new SDETs is painful

A well-designed framework answers: *"When the UI changes, how many files do I change?"*  
The answer should be **one**.

---

## Page Object Model (POM)

### Core Principles
1. **One class per page/component** — encapsulates all locators and actions for that page
2. **No assertions in page objects** — page objects return data or other pages; tests assert
3. **Fluent returns** — page actions return the next Page Object (enables chaining)
4. **Wait in the page object** — don't rely on callers to handle timing

### Minimal POM Example

```python
# pages/base_page.py
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.remote.webdriver import WebDriver

class BasePage:
    """All page objects inherit from here to get shared utilities."""
    
    def __init__(self, driver: WebDriver):
        self.driver = driver
        self.wait = WebDriverWait(driver, timeout=10)
    
    def find(self, locator: tuple):
        return self.wait.until(EC.presence_of_element_located(locator))
    
    def click(self, locator: tuple):
        self.wait.until(EC.element_to_be_clickable(locator)).click()
    
    def type(self, locator: tuple, text: str):
        element = self.wait.until(EC.element_to_be_clickable(locator))
        element.clear()
        element.send_keys(text)
    
    def get_text(self, locator: tuple) -> str:
        return self.find(locator).text
    
    def is_displayed(self, locator: tuple) -> bool:
        elements = self.driver.find_elements(*locator)
        return bool(elements) and elements[0].is_displayed()
```

```python
# pages/login_page.py
from selenium.webdriver.common.by import By
from pages.base_page import BasePage

class LoginPage(BasePage):
    # Locators as class-level constants — change once, fixed everywhere
    USERNAME_INPUT = (By.ID, "username")
    PASSWORD_INPUT = (By.ID, "password")
    SUBMIT_BUTTON  = (By.CSS_SELECTOR, "[data-testid='login-btn']")
    ERROR_MESSAGE  = (By.CSS_SELECTOR, ".alert-error")
    FORGOT_LINK    = (By.LINK_TEXT, "Forgot password?")
    
    def enter_username(self, username: str) -> "LoginPage":
        self.type(self.USERNAME_INPUT, username)
        return self  # Enable method chaining
    
    def enter_password(self, password: str) -> "LoginPage":
        self.type(self.PASSWORD_INPUT, password)
        return self
    
    def submit(self) -> "DashboardPage":
        from pages.dashboard_page import DashboardPage  # Avoid circular import
        self.click(self.SUBMIT_BUTTON)
        return DashboardPage(self.driver)  # Return next page
    
    def login(self, username: str, password: str) -> "DashboardPage":
        """High-level action combining all login steps."""
        return self.enter_username(username)\
                   .enter_password(password)\
                   .submit()
    
    def get_error_message(self) -> str | None:
        if self.is_displayed(self.ERROR_MESSAGE):
            return self.get_text(self.ERROR_MESSAGE)
        return None
```

```python
# tests/test_login.py
import pytest

def test_successful_login(driver, base_url):
    from pages.login_page import LoginPage
    
    login_page = LoginPage(driver)
    driver.get(f"{base_url}/login")
    
    # Method chaining — reads like English
    dashboard = login_page.login("admin@example.com", "correct_password")
    
    # Only the test asserts — the page object just acts
    assert dashboard.get_welcome_message() == "Welcome, Admin"

def test_login_with_wrong_password(driver, base_url):
    from pages.login_page import LoginPage
    
    login_page = LoginPage(driver)
    driver.get(f"{base_url}/login")
    login_page.enter_username("admin@example.com").enter_password("wrong").submit()
    # Note: submit() with wrong credentials returns LoginPage, not DashboardPage
    # Better design: submit() returns Union[LoginPage, DashboardPage]
    
    assert login_page.get_error_message() == "Invalid credentials"
```

---

## POM Anti-Patterns

```python
# ANTI-PATTERN 1: Assertions in Page Objects
class LoginPage:
    def login(self, user, pwd):
        ...
        # WRONG — page object doesn't know what behavior the test expects
        assert "dashboard" in self.driver.current_url

# ANTI-PATTERN 2: Returning raw WebElements from page objects
class LoginPage:
    def get_submit_button(self):
        return self.driver.find_element(By.ID, "submit")  # WRONG — stale element risk

# ANTI-PATTERN 3: Giant God page objects
class MainPage:
    # 200+ lines of locators and methods for every element on a large SPA
    # Impossible to maintain — break it into components

# ANTI-PATTERN 4: Deep inheritance chains
class BaseInteractions(BasePage):
    pass
class AuthMixin(BaseInteractions):
    pass
class LoginFormMixin(AuthMixin):
    pass
class LoginPage(LoginFormMixin):
    pass  # 5 levels deep — avoid this

# CORRECT: Composition over inheritance for mixins
class LoginPage(BasePage):
    def __init__(self, driver):
        super().__init__(driver)
        self.form = LoginForm(driver)    # Composed component
        self.header = HeaderComponent(driver)  # Composed component
```

---

## Component Objects (Extending POM)

For reusable UI components (header, navbar, modals, tables):

```python
# components/data_table.py
class DataTable:
    """Reusable component for paginated data tables."""
    
    def __init__(self, driver, table_locator: tuple):
        self.driver = driver
        self.table_locator = table_locator
        self.wait = WebDriverWait(driver, 10)
    
    def get_row_count(self) -> int:
        table = self.driver.find_element(*self.table_locator)
        rows = table.find_elements(By.CSS_SELECTOR, "tbody tr")
        return len(rows)
    
    def get_cell_value(self, row: int, col: int) -> str:
        table = self.driver.find_element(*self.table_locator)
        cell = table.find_element(
            By.CSS_SELECTOR, f"tbody tr:nth-child({row}) td:nth-child({col})"
        )
        return cell.text
    
    def find_row_by_column_value(self, col: int, value: str):
        table = self.driver.find_element(*self.table_locator)
        rows = table.find_elements(By.CSS_SELECTOR, "tbody tr")
        for row in rows:
            cells = row.find_elements(By.TAG_NAME, "td")
            if cells[col - 1].text == value:
                return row
        return None

# Usage in a page object
class UsersPage(BasePage):
    def __init__(self, driver):
        super().__init__(driver)
        self.users_table = DataTable(driver, (By.ID, "users-table"))
    
    def get_user_count(self) -> int:
        return self.users_table.get_row_count()
```

---

## Framework Structure for a Real Project

```
framework/
├── conftest.py              # Pytest fixtures: driver, base_url, test data
├── pytest.ini               # Markers, addopts, log config
├── requirements.txt
├── config/
│   ├── settings.py          # Environment config (reads from .env)
│   └── browsers.py          # Browser factory (chrome, firefox, remote)
├── pages/
│   ├── base_page.py
│   ├── login_page.py
│   ├── dashboard_page.py
│   └── ...
├── components/
│   ├── header.py
│   ├── data_table.py
│   └── modal.py
├── utils/
│   ├── driver_factory.py    # Creates driver based on config
│   ├── screenshot.py        # Screenshot helpers
│   └── retry.py             # Retry decorators
└── tests/
    ├── test_login.py
    ├── test_dashboard.py
    └── ...
```

```python
# config/settings.py
import os
from dataclasses import dataclass

@dataclass
class Config:
    base_url: str = os.getenv("BASE_URL", "https://staging.example.com")
    browser: str = os.getenv("BROWSER", "chrome")
    headless: bool = os.getenv("HEADLESS", "true").lower() == "true"
    implicit_wait: int = int(os.getenv("IMPLICIT_WAIT", "0"))  # 0 = use explicit waits
    timeout: int = int(os.getenv("TIMEOUT", "10"))
    grid_url: str | None = os.getenv("SELENIUM_REMOTE_URL")

config = Config()

# conftest.py
import pytest
from selenium import webdriver
from config.settings import config

@pytest.fixture(scope="session")
def base_url():
    return config.base_url

@pytest.fixture(scope="function")
def driver():
    if config.grid_url:
        options = webdriver.ChromeOptions()
        d = webdriver.Remote(command_executor=config.grid_url, options=options)
    else:
        options = webdriver.ChromeOptions()
        if config.headless:
            options.add_argument("--headless=new")
        d = webdriver.Chrome(options=options)
    
    d.maximize_window()
    yield d
    d.quit()
```

---

## Screenplay Pattern

POM couples "what actions can be taken" to pages. Screenplay decouples:
- **Actors** — represent users
- **Abilities** — what an actor can do (browse the web, query an API)
- **Tasks** — high-level business actions (Login, PlaceOrder)
- **Interactions** — low-level UI steps (Click, Type, Navigate)
- **Questions** — read state from the system

```python
# Conceptual Screenplay implementation
class Actor:
    def __init__(self, name: str):
        self.name = name
        self.abilities: dict = {}
    
    def can(self, ability_name: str, ability):
        self.abilities[ability_name] = ability
        return self
    
    def attemptsTo(self, *tasks):
        for task in tasks:
            task.perform_as(self)
    
    def ability_to(self, ability_name: str):
        return self.abilities[ability_name]

class BrowseTheWeb:
    def __init__(self, driver):
        self.driver = driver
    
    @staticmethod
    def using(driver) -> "BrowseTheWeb":
        return BrowseTheWeb(driver)

class Login:
    """Task: Log in with given credentials."""
    def __init__(self, username: str, password: str):
        self.username = username
        self.password = password
    
    def perform_as(self, actor: Actor):
        driver = actor.ability_to("browse").driver
        driver.find_element(By.ID, "username").send_keys(self.username)
        driver.find_element(By.ID, "password").send_keys(self.password)
        driver.find_element(By.ID, "submit").click()

# Test code
def test_login_screenplay(driver):
    james = Actor("James").can("browse", BrowseTheWeb.using(driver))
    james.attemptsTo(
        Login("admin@example.com", "password")
    )
```

> **Interview note:** Screenplay is powerful for complex, persona-driven tests (e.g., "Admin creates a user, User logs in, Admin deletes the user"). POM is simpler and sufficient for most teams. Know both — be able to explain when you'd choose each.

---

## Gotchas & Common Mistakes

| Mistake | Impact | Fix |
|---------|--------|-----|
| Putting assertions in page objects | Couples business logic to UI navigation | Assertions only in test methods |
| One giant page object for whole app | Unmaintainable | Break into logical pages + reusable components |
| Page objects creating their own WebDriver | Breaks parallel execution | Driver injected via constructor (dependency injection) |
| No `BasePage` — duplicated wait logic | Inconsistent behavior | Centralize wait/find logic in BasePage |
| Returning `WebElement` from page methods | Stale element risk | Return data (strings, booleans) or other Page Objects |

---

## Interview Questions on This Topic

**Q1: What problem does the Page Object Model solve?**  
A: POM separates UI interaction code from test logic. Without it, locators are scattered across every test, so one UI change requires updating dozens of tests. With POM, each page's locators live in one class — a UI change means updating one file. It also makes tests more readable ("login_page.login(user, pass)") and encourages reuse.

**Q2: Should page objects contain assertions?**  
A: No. Page objects should only model UI interactions and return data or other page objects. Putting assertions in page objects violates single responsibility, makes page objects harder to reuse across tests with different expectations, and makes failures harder to diagnose. Tests assert; page objects act.

**Q3: How would you structure a test framework for a large e-commerce site?**  
A: Layered structure: (1) Config layer — env vars, browser options, timeout settings. (2) Driver layer — factory that creates local/remote/Grid drivers. (3) Base layer — `BasePage` with shared wait/find utilities. (4) Page layer — one class per page, locators as constants, actions return data or other pages. (5) Component layer — reusable components (header, cart, modal). (6) Test layer — uses pytest fixtures for setup, asserts behavior. (7) Reporting — Allure or pytest-html with screenshots on failure.

**Q4: When would you choose Screenplay over POM?**  
A: Screenplay shines when: (1) Tests involve multiple user roles interacting (admin + user + auditor). (2) The same actions need to be performed via different interfaces (UI + API). (3) You want maximum reusability of business-level tasks across test types. POM is simpler and sufficient for single-user, single-UI tests. Don't over-engineer — POM first, Screenplay when POM becomes unwieldy.
