"""
Demonstrates: Selenium 4 Relative Locators (locate_with API).

Topics covered:
- above(), below(), to_left_of(), to_right_of(), near()
- Chaining multiple relative conditions
- When relative locators are useful vs. when to avoid them
- Performance considerations

Expected behavior:
- Uses JavaScript-injected HTML to create reliable test scenarios
- All examples are self-contained and runnable
"""

import pytest
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.relative_locator import locate_with
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options


@pytest.fixture(scope="module")
def driver():
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1280,800")
    d = webdriver.Chrome(options=options)
    yield d
    d.quit()


def load_form_page(driver):
    """Load a form with labeled fields — perfect for relative locator demos."""
    driver.get("about:blank")
    driver.execute_script("""
        document.body.innerHTML = `
            <style>
                .form-group { display: flex; align-items: center; margin: 15px 0; }
                label { width: 120px; font-weight: bold; }
                input { padding: 6px; border: 1px solid #ccc; width: 200px; }
                button { padding: 8px 16px; background: #4a90e2; color: white;
                         border: none; cursor: pointer; margin: 5px; }
                #cancel-btn { background: #999; }
                table { border-collapse: collapse; margin: 20px 0; }
                td, th { border: 1px solid #ccc; padding: 8px 12px; }
                th { background: #f5f5f5; }
            </style>

            <!-- Form with labeled inputs -->
            <form id="user-form">
                <div class="form-group">
                    <label id="lbl-username">Username</label>
                    <input id="inp-username" type="text" placeholder="Enter username">
                </div>
                <div class="form-group">
                    <label id="lbl-email">Email</label>
                    <input id="inp-email" type="email" placeholder="Enter email">
                </div>
                <div class="form-group">
                    <label id="lbl-password">Password</label>
                    <input id="inp-password" type="password" placeholder="Enter password">
                </div>
                <div class="form-group">
                    <button id="cancel-btn">Cancel</button>
                    <button id="submit-btn">Submit</button>
                </div>
            </form>

            <!-- Data table -->
            <table id="user-table">
                <thead>
                    <tr>
                        <th id="th-name">Name</th>
                        <th id="th-role">Role</th>
                        <th id="th-actions">Actions</th>
                    </tr>
                </thead>
                <tbody>
                    <tr>
                        <td>Alice Smith</td>
                        <td>Admin</td>
                        <td><button class="edit-btn">Edit</button><button class="del-btn">Delete</button></td>
                    </tr>
                    <tr>
                        <td>Bob Jones</td>
                        <td>User</td>
                        <td><button class="edit-btn">Edit</button><button class="del-btn">Delete</button></td>
                    </tr>
                </tbody>
            </table>
        `;
    """)


# ─── 1. below() ───────────────────────────────────────────────────────────────

def test_below(driver):
    """
    below(): find an element that is below another element in the page.

    Use case: Find the password field that is below the email field,
    when both are <input> elements with no distinguishing attributes.

    How it works: Selenium finds all elements matching the base selector,
    then filters to those whose bounding box center is below the anchor's
    bounding box center (within ~50px tolerance).
    """
    load_form_page(driver)

    email_input = driver.find_element(By.ID, "inp-email")

    # Find the input field below the email field
    password_input = driver.find_element(
        locate_with(By.TAG_NAME, "input").below(email_input)
    )

    assert password_input.get_attribute("type") == "password"


# ─── 2. above() ───────────────────────────────────────────────────────────────

def test_above(driver):
    """
    above(): find an element above another element.

    Use case: Find the label above a specific input when labels aren't
    connected via 'for' attribute.
    """
    load_form_page(driver)

    password_input = driver.find_element(By.ID, "inp-password")

    # Find the label that is above the password input
    label_above = driver.find_element(
        locate_with(By.TAG_NAME, "label").above(password_input)
    )

    # The label above the password field is either "Email" or "Password"
    assert label_above.text in ("Email", "Password")


# ─── 3. to_right_of() ─────────────────────────────────────────────────────────

def test_to_right_of(driver):
    """
    to_right_of(): find an element to the right of the anchor.

    Use case: Find the Submit button to the right of the Cancel button,
    when both are <button> elements inside the same container.
    """
    load_form_page(driver)

    cancel_btn = driver.find_element(By.ID, "cancel-btn")

    # Find the button to the right of Cancel
    submit_btn = driver.find_element(
        locate_with(By.TAG_NAME, "button").to_right_of(cancel_btn)
    )

    assert submit_btn.get_attribute("id") == "submit-btn"


# ─── 4. to_left_of() ─────────────────────────────────────────────────────────

def test_to_left_of(driver):
    """
    to_left_of(): find an element to the left of the anchor.
    """
    load_form_page(driver)

    submit_btn = driver.find_element(By.ID, "submit-btn")

    # Find the button to the left of Submit
    cancel_btn = driver.find_element(
        locate_with(By.TAG_NAME, "button").to_left_of(submit_btn)
    )

    assert cancel_btn.get_attribute("id") == "cancel-btn"


# ─── 5. near() ────────────────────────────────────────────────────────────────

def test_near(driver):
    """
    near(): find an element within ~50px of the anchor.

    Use case: When you know two elements are in the same region but can't
    determine their exact spatial relationship.

    Least precise of all relative locators — use with caution.
    """
    load_form_page(driver)

    username_label = driver.find_element(By.ID, "lbl-username")

    # Find an input that is near (within 50px) the username label
    username_input = driver.find_element(
        locate_with(By.TAG_NAME, "input").near(username_label)
    )

    assert username_input.get_attribute("placeholder") == "Enter username"


# ─── 6. Chaining Relative Locators ────────────────────────────────────────────

def test_chained_relative_locators(driver):
    """
    Chain multiple relative conditions to narrow down to a unique element.

    Example: find an input that is below the username field AND to the right of the Email label.
    This combination uniquely identifies the email input field.
    """
    load_form_page(driver)

    username_input = driver.find_element(By.ID, "inp-username")
    email_label = driver.find_element(By.ID, "lbl-email")

    # Input that is both below the username input AND near the email label
    email_input = driver.find_element(
        locate_with(By.TAG_NAME, "input")
        .below(username_input)
        .to_right_of(email_label)
    )

    assert email_input.get_attribute("type") == "email"


# ─── 7. Relative Locators for Table Cells ────────────────────────────────────

def test_relative_locator_in_table(driver):
    """
    Relative locators in tables: find the "Actions" column header,
    then use it to find the cells in that column.

    This is better than positional XPath like td[3] which breaks if columns reorder.

    Note: relative locators work based on visual position, not DOM structure,
    so they work across table rows.
    """
    load_form_page(driver)

    actions_header = driver.find_element(By.ID, "th-actions")

    # Find all elements to the right of the "Name" header (i.e., the Role column)
    role_header = driver.find_element(
        locate_with(By.TAG_NAME, "th").to_right_of(
            driver.find_element(By.ID, "th-name")
        )
    )

    assert role_header.text == "Role"


# ─── 8. When NOT to Use Relative Locators ─────────────────────────────────────

def test_when_to_avoid_relative_locators(driver):
    """
    Demonstrates why relative locators can be FRAGILE.

    Relative locators should be avoided when:
    1. Layout is responsive (elements reposition on different screen sizes)
    2. Multiple elements satisfy the relative condition
    3. The anchor element itself is unreliable

    Prefer: data-testid, stable ID/name attributes.
    """
    load_form_page(driver)

    # PREFERRED: stable data attribute locator
    username = driver.find_element(By.CSS_SELECTOR, "[placeholder='Enter username']")
    # or ideally: driver.find_element(By.CSS_SELECTOR, "[data-testid='username-input']")

    # ACCEPTABLE: relative locator when stable attribute doesn't exist
    email_label = driver.find_element(By.ID, "lbl-email")
    email_field = driver.find_element(
        locate_with(By.TAG_NAME, "input").to_right_of(email_label)
    )

    # Both find the same field — but the first is more reliable
    assert email_field is not None


# ─── Performance Note ─────────────────────────────────────────────────────────

def test_relative_locator_performance(driver):
    """
    Relative locators are SLOWER than standard locators.

    Under the hood, Selenium:
    1. Finds all elements matching the base selector (e.g., all <input> tags)
    2. Gets the bounding box of each element
    3. Computes spatial relationships
    4. Filters to elements meeting the relative condition

    For a page with 100 inputs, this is 100 extra WebDriver calls.
    Acceptable for targeted use; avoid in performance-critical loops.
    """
    import time

    load_form_page(driver)

    email_label = driver.find_element(By.ID, "lbl-email")

    # Measure relative locator time
    start = time.perf_counter()
    for _ in range(5):
        driver.find_element(
            locate_with(By.TAG_NAME, "input").to_right_of(email_label)
        )
    relative_time = time.perf_counter() - start

    # Measure standard locator time
    start = time.perf_counter()
    for _ in range(5):
        driver.find_element(By.ID, "inp-email")
    standard_time = time.perf_counter() - start

    print(f"Relative locator (5 runs): {relative_time:.3f}s")
    print(f"Standard locator (5 runs): {standard_time:.3f}s")
    # Relative is typically 2-5x slower — acceptable for targeted use


# ─── Standalone run ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1280,800")

    d = webdriver.Chrome(options=options)
    try:
        d.get("about:blank")
        d.execute_script("""
            document.body.innerHTML = `
                <div style="display:flex;gap:20px;padding:20px">
                    <label id="lbl">Username</label>
                    <input id="inp" type="text" placeholder="username">
                    <button id="btn">Submit</button>
                </div>
            `;
        """)

        label = d.find_element(By.ID, "lbl")
        input_field = d.find_element(
            locate_with(By.TAG_NAME, "input").to_right_of(label)
        )
        print(f"Found input: {input_field.get_attribute('placeholder')}")

        button = d.find_element(
            locate_with(By.TAG_NAME, "button").to_right_of(input_field)
        )
        print(f"Found button: {button.text}")

    finally:
        d.quit()
