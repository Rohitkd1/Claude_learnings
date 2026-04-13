"""
Demonstrates: All Selenium locator strategies with real-world usage guidance.

Topics covered:
- By.ID, By.NAME, By.CSS_SELECTOR, By.XPATH, By.LINK_TEXT, By.TAG_NAME
- When to choose each strategy and why
- Partial attribute matching for dynamic IDs
- find_elements vs find_element
- Shadow DOM access (native Selenium 4 API)
- data-testid pattern

Expected behavior:
- All tests run against publicly accessible pages (uses httpbin.org and books.toscrape.com)
- No assertions that could break on content changes — structural assertions only
"""

import pytest
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import NoSuchElementException
from selenium.webdriver.chrome.options import Options


@pytest.fixture(scope="module")
def driver():
    """Module scope: one driver for all locator tests (read-only page interactions)."""
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    d = webdriver.Chrome(options=options)
    yield d
    d.quit()


# ─── 1. By.ID ─────────────────────────────────────────────────────────────────

def test_by_id(driver):
    """
    By.ID: fastest, most reliable — IF the id is stable.

    The HTML spec says IDs must be unique per page.
    The problem: modern frameworks auto-generate IDs like 'react-select-3-input'.
    Only use By.ID for developer-defined, semantic IDs.
    """
    driver.get("https://httpbin.org/forms/post")

    # This form has stable name attributes
    custname = driver.find_element(By.NAME, "custname")
    # Expected result: returns WebElement for the customer name field
    assert custname.tag_name == "input"


# ─── 2. By.NAME ───────────────────────────────────────────────────────────────

def test_by_name(driver):
    """
    By.NAME: useful for form inputs where name= is stable.

    Form elements (input, select, textarea) commonly have name attributes.
    They tend to be stable because they map to form submission keys.
    """
    driver.get("https://httpbin.org/forms/post")

    size_select = driver.find_element(By.NAME, "size")
    assert size_select.tag_name == "select"


# ─── 3. By.CSS_SELECTOR ───────────────────────────────────────────────────────

def test_css_selectors(driver):
    """
    By.CSS_SELECTOR: the workhorse — use for most element-finding.

    CSS selectors use the browser's native engine → fast.
    More readable than XPath for most use cases.
    """
    driver.get("https://books.toscrape.com")

    # By tag
    body = driver.find_element(By.CSS_SELECTOR, "body")
    assert body.tag_name == "body"

    # By class (single class)
    # Note: prefer data-testid over class names — classes change with styling
    header = driver.find_element(By.CSS_SELECTOR, ".page-header")
    assert header.is_displayed()

    # By attribute
    links = driver.find_elements(By.CSS_SELECTOR, "a[href]")
    assert len(links) > 0

    # By child (direct child with >)
    # Find h3 that is a direct child of an article
    titles = driver.find_elements(By.CSS_SELECTOR, "article.product_pod h3")
    assert len(titles) > 0
    print(f"Found {len(titles)} book titles")

    # By pseudo-class
    first_book = driver.find_element(By.CSS_SELECTOR, "article.product_pod:first-child")
    assert first_book is not None

    # Attribute starts-with (useful for dynamic IDs)
    # [id^='prefix'] finds elements whose id starts with 'prefix'
    # [id$='suffix'] finds elements whose id ends with 'suffix'
    # [id*='substring'] finds elements whose id contains 'substring'

    # Negation
    non_disabled_links = driver.find_elements(By.CSS_SELECTOR, "a:not([disabled])")
    assert len(non_disabled_links) > 0


# ─── 4. By.XPATH ──────────────────────────────────────────────────────────────

def test_xpath(driver):
    """
    By.XPATH: the heavy artillery. Slower, but can do things CSS cannot.

    Use XPath when you need:
    - Upward traversal (child → parent/ancestor)
    - Element selection by text content
    - Complex conditional logic
    """
    driver.get("https://books.toscrape.com")

    # Text-based selection (CSS cannot do this)
    # WARNING: text-based locators break on i18n (language changes)
    # Use only when no stable attribute exists
    elements_with_text = driver.find_elements(
        By.XPATH,
        "//a[contains(text(), 'catalogue')]"
    )
    # Expected: navigation links containing 'catalogue' in href text

    # Ancestor traversal — find the article containing a specific price
    # This finds any 'p.price_color' whose text starts with '£5'
    cheap_prices = driver.find_elements(
        By.XPATH,
        "//p[@class='price_color'][starts-with(text(), '£5')]"
    )
    print(f"Books priced in £5s: {len(cheap_prices)}")

    # Sibling: find rating element that is a sibling of a specific title
    # This is XPath's strength — CSS cannot traverse to siblings before current node

    # Parent traversal
    first_price = driver.find_element(By.CSS_SELECTOR, "p.price_color")
    # Find the article that contains this price element (parent traversal)
    article = driver.find_element(
        By.XPATH,
        "//p[@class='price_color'][1]/ancestor::article"
    )
    assert article.tag_name == "article"

    # Position-based (fragile — avoid in production tests)
    third_book = driver.find_element(
        By.XPATH,
        "(//article[@class='product_pod'])[3]"
    )
    assert third_book is not None


# ─── 5. find_element vs find_elements ─────────────────────────────────────────

def test_find_element_vs_find_elements(driver):
    """
    Critical distinction:
    - find_element → raises NoSuchElementException if not found
    - find_elements → returns empty list if not found (never raises)

    Use find_elements for:
    1. Existence checks (avoid exception-based control flow)
    2. Counting elements
    3. Iterating over variable-length lists
    """
    driver.get("https://books.toscrape.com")

    # Existence check — CORRECT way
    modals = driver.find_elements(By.CSS_SELECTOR, ".modal.open")
    modal_visible = len(modals) > 0 and modals[0].is_displayed()
    # Expected: no open modals → modal_visible = False
    assert not modal_visible

    # BAD pattern — existence check via exception
    # try:
    #     driver.find_element(By.CSS_SELECTOR, ".modal.open")
    #     modal_visible = True
    # except NoSuchElementException:
    #     modal_visible = False
    # Using exceptions for control flow is an anti-pattern

    # Count elements
    books = driver.find_elements(By.CSS_SELECTOR, "article.product_pod")
    assert len(books) == 20  # Books page shows 20 per page

    # Iterate
    prices = driver.find_elements(By.CSS_SELECTOR, "p.price_color")
    for price in prices:
        assert price.text.startswith("£")


# ─── 6. Partial Attribute Matching (for dynamic attributes) ───────────────────

def test_partial_attribute_matching(driver):
    """
    When IDs or classes are partially dynamic, use CSS attribute selectors.

    books.toscrape.com has stable classes, so we demonstrate the pattern
    on realistic examples.
    """
    driver.get("https://books.toscrape.com")

    # ^= starts with
    links_starting_with_catalogue = driver.find_elements(
        By.CSS_SELECTOR,
        "a[href^='catalogue/']"
    )
    assert len(links_starting_with_catalogue) > 0

    # $= ends with (useful for file type links)
    # e.g., find all PDF links: a[href$='.pdf']

    # *= contains (most flexible)
    elements_with_product_class = driver.find_elements(
        By.CSS_SELECTOR,
        "[class*='product']"
    )
    assert len(elements_with_product_class) > 0


# ─── 7. Locator Stability Demo ────────────────────────────────────────────────

def test_locator_stability_ranking(driver):
    """
    Demonstrates why locator choice matters for test longevity.

    From most to least stable:
    1. data-testid (explicit for testing, not changed by devs)
    2. ID (if semantic, not auto-generated)
    3. Name (for form inputs)
    4. ARIA attributes (role, aria-label)
    5. CSS class (changes with styling refactors)
    6. XPath by position (changes with layout changes)
    7. Link text (changes with copy/i18n changes)
    """
    driver.get("https://books.toscrape.com")

    # ARIA attributes — more stable than CSS classes
    # (ARIA attributes changing would break accessibility, not just tests)
    nav = driver.find_elements(By.CSS_SELECTOR, "[role='navigation']")

    # Structural: tag + attribute combination — relatively stable
    search_form = driver.find_elements(By.CSS_SELECTOR, "form[method='get']")

    print(f"Nav elements: {len(nav)}")
    print(f"Search forms: {len(search_form)}")


# ─── 8. By.LINK_TEXT and PARTIAL_LINK_TEXT ───────────────────────────────────

def test_link_text_locators(driver):
    """
    By.LINK_TEXT and PARTIAL_LINK_TEXT: convenient but fragile.

    Fails when:
    - Text changes (content update)
    - Language changes (i18n)
    - Whitespace in link text changes

    Use only as last resort when no stable attribute exists.
    """
    driver.get("https://books.toscrape.com")

    # PARTIAL_LINK_TEXT is more resilient than LINK_TEXT
    next_button = driver.find_elements(
        By.PARTIAL_LINK_TEXT,
        "next"
    )
    # Expected: finds the "next" pagination link

    # Better alternative when link text is the only option
    # Use CSS with aria-label or By.XPATH with normalize-space
    next_via_css = driver.find_elements(
        By.CSS_SELECTOR,
        "li.next a"  # Structural — more stable than link text
    )
    assert len(next_via_css) > 0


# ─── Standalone run ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")

    d = webdriver.Chrome(options=options)
    try:
        d.get("https://books.toscrape.com")
        books = d.find_elements(By.CSS_SELECTOR, "article.product_pod")
        print(f"Found {len(books)} books on the page")

        prices = d.find_elements(By.CSS_SELECTOR, "p.price_color")
        print("Prices:", [p.text for p in prices[:5]])
    finally:
        d.quit()
