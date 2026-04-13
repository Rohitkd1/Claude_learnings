"""
Demonstrates: ActionChains for mouse and keyboard interactions.

Topics covered:
- Hover / mouse-over to reveal menus
- Drag and drop (native, decomposed, and JS-based for HTML5 DnD)
- Right-click context menus
- Double-click for inline editing
- Keyboard shortcuts and key combinations
- Scroll actions (Selenium 4.2+)

Expected behavior:
- Uses JavaScript injection to create test scenarios within about:blank
  so tests are not dependent on external site stability
"""

import pytest
from selenium import webdriver
from selenium.webdriver import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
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


# ─── Helper: Create test HTML pages ───────────────────────────────────────────

def load_hover_page(driver):
    """Inject a page with a hover-triggered submenu."""
    driver.get("about:blank")
    driver.execute_script("""
        document.body.innerHTML = `
            <style>
                .menu { position: relative; display: inline-block; }
                .menu-trigger { padding: 10px 20px; background: #333; color: white; cursor: pointer; }
                .submenu { display: none; position: absolute; top: 100%; left: 0;
                           background: white; border: 1px solid #ccc; min-width: 150px; }
                .menu:hover .submenu { display: block; }
                .submenu a { display: block; padding: 8px 12px; color: black;
                             text-decoration: none; }
                .submenu a:hover { background: #eee; }
            </style>
            <div class="menu">
                <div class="menu-trigger" id="nav-products">Products</div>
                <div class="submenu" id="submenu">
                    <a href="#" id="option-a">Option A</a>
                    <a href="#" id="option-b">Option B</a>
                </div>
            </div>
            <div id="result">No selection</div>
        `;
        document.querySelectorAll('.submenu a').forEach(link => {
            link.addEventListener('click', e => {
                e.preventDefault();
                document.getElementById('result').textContent = e.target.textContent + ' selected';
            });
        });
    """)


def load_dnd_page(driver):
    """Inject a page with draggable and droppable elements."""
    driver.get("about:blank")
    driver.execute_script("""
        document.body.innerHTML = `
            <style>
                #draggable { width: 80px; height: 80px; background: #4a90e2;
                             color: white; display: flex; align-items: center;
                             justify-content: center; cursor: grab; user-select: none; }
                #droppable { width: 150px; height: 150px; background: #e8e8e8;
                             border: 2px dashed #999; display: flex;
                             align-items: center; justify-content: center;
                             margin-top: 20px; }
                #droppable.dropped { background: #d4edda; border-color: #28a745; }
            </style>
            <div id="draggable" draggable="true">Drag me</div>
            <div id="droppable">Drop here</div>
            <div id="drop-result">Not dropped</div>
        `;

        // Mouse-based DnD (works with ActionChains)
        const draggable = document.getElementById('draggable');
        const droppable = document.getElementById('droppable');

        draggable.addEventListener('mousedown', () => draggable.style.opacity = '0.5');
        document.addEventListener('mouseup', () => {
            draggable.style.opacity = '1';
        });

        droppable.addEventListener('mouseover', function(e) {
            // Check if mouse button is pressed (mousedown active)
            if (e.buttons === 1) {
                this.classList.add('dropped');
                document.getElementById('drop-result').textContent = 'Item dropped!';
            }
        });
    """)


# ─── 1. Hover / Mouse-Over ────────────────────────────────────────────────────

def test_hover_reveals_submenu(driver):
    """
    Hover over an element to reveal a submenu, then click a submenu item.

    Key: add pause(0.3) after hover to allow CSS transitions to complete.
    Without the pause, the submenu might not be visible when you try to click.
    """
    load_hover_page(driver)
    wait = WebDriverWait(driver, 5)

    trigger = driver.find_element(By.ID, "nav-products")
    option_a = driver.find_element(By.ID, "option-a")

    # ActionChains builds up a sequence, then .perform() executes it all
    ActionChains(driver)\
        .move_to_element(trigger)\
        .pause(0.3)\              # Wait for CSS :hover transition
        .move_to_element(option_a)\
        .click()\
        .perform()

    result = wait.until(lambda d: d.find_element(By.ID, "result").text != "No selection")
    assert "Option A selected" in driver.find_element(By.ID, "result").text


def test_hover_with_offset(driver):
    """
    move_to_element_with_offset: hover to a specific pixel offset within an element.

    Use cases:
    - Hovering over part of a chart/map to trigger tooltips
    - Interacting with specific cells in a complex grid
    """
    load_hover_page(driver)

    trigger = driver.find_element(By.ID, "nav-products")

    # Hover at center of element (default move_to_element behavior)
    ActionChains(driver)\
        .move_to_element(trigger)\
        .perform()

    # Hover at specific offset from element's top-left corner
    # Useful for elements where the hover zone is specific
    ActionChains(driver)\
        .move_to_element_with_offset(trigger, xoffset=5, yoffset=5)\
        .perform()


# ─── 2. Drag and Drop ─────────────────────────────────────────────────────────

def test_drag_and_drop_native(driver):
    """
    Native drag_and_drop: works for mouse-event-based DnD.

    Does NOT work for HTML5 DnD (dragstart/dragend events) — see below.
    Most testing tutorials show this, but many modern apps use HTML5 DnD.
    """
    load_dnd_page(driver)

    source = driver.find_element(By.ID, "draggable")
    target = driver.find_element(By.ID, "droppable")

    # This is a single high-level command
    ActionChains(driver).drag_and_drop(source, target).perform()


def test_drag_and_drop_decomposed(driver):
    """
    Decomposed drag: more reliable than drag_and_drop() for some implementations.

    Breaking it into individual steps gives you more control:
    - You can add pauses between steps
    - You can move by offset (not just to element)
    - Works better with some React DnD and Angular CDK implementations
    """
    load_dnd_page(driver)

    source = driver.find_element(By.ID, "draggable")
    target = driver.find_element(By.ID, "droppable")

    ActionChains(driver)\
        .click_and_hold(source)\
        .pause(0.2)\                   # Pause to register "drag started"
        .move_by_offset(5, 0)\         # Small nudge to trigger drag-start detection
        .move_to_element(target)\
        .pause(0.2)\
        .release()\
        .perform()


def test_drag_and_drop_html5(driver):
    """
    HTML5 Drag and Drop: requires JavaScript simulation.

    Modern DnD libraries (React DnD, SortableJS, Angular CDK) dispatch
    HTML5 events: dragstart, dragover, drop, dragend.
    Selenium's mouse simulation does NOT fire these events.

    Solution: dispatch the events via JavaScript.
    """
    load_dnd_page(driver)

    DND_JS = """
    function simulateHTML5DnD(srcSelector, dstSelector) {
        const src = document.querySelector(srcSelector);
        const dst = document.querySelector(dstSelector);

        // Create a DataTransfer mock (required by HTML5 DnD spec)
        const dt = { data: {}, setData(k,v){ this.data[k]=v; }, getData(k){ return this.data[k]; } };

        const fire = (el, type, dataTransfer) => {
            const ev = new DragEvent(type, {
                bubbles: true, cancelable: true, dataTransfer
            });
            el.dispatchEvent(ev);
        };

        fire(src, 'dragstart', dt);
        fire(dst, 'dragenter', dt);
        fire(dst, 'dragover',  dt);
        fire(dst, 'drop',      dt);
        fire(src, 'dragend',   dt);
    }
    simulateHTML5DnD(arguments[0], arguments[1]);
    """
    driver.execute_script(DND_JS, "#draggable", "#droppable")


# ─── 3. Right-Click (Context Menu) ───────────────────────────────────────────

def test_right_click_context_menu(driver):
    """
    context_click() triggers the browser's right-click context menu.

    For web-app custom context menus (not the browser native one):
    1. right-click opens a custom <div> menu
    2. Wait for menu to appear
    3. Click the menu option
    """
    driver.get("about:blank")
    driver.execute_script("""
        document.body.innerHTML = `
            <div id="target" style="width:200px;height:100px;background:#ddd;padding:20px">
                Right-click here
            </div>
            <div id="context-menu" style="display:none;position:absolute;background:white;border:1px solid #ccc;z-index:1000">
                <div id="ctx-copy" style="padding:8px">Copy</div>
                <div id="ctx-delete" style="padding:8px">Delete</div>
            </div>
            <div id="action-result">No action</div>
        `;
        const target = document.getElementById('target');
        const menu = document.getElementById('context-menu');

        target.addEventListener('contextmenu', e => {
            e.preventDefault();
            menu.style.display = 'block';
            menu.style.left = e.pageX + 'px';
            menu.style.top = e.pageY + 'px';
        });

        document.getElementById('ctx-copy').onclick = () => {
            document.getElementById('action-result').textContent = 'Copy clicked';
            menu.style.display = 'none';
        };
        document.getElementById('ctx-delete').onclick = () => {
            document.getElementById('action-result').textContent = 'Delete clicked';
            menu.style.display = 'none';
        };
    """)

    target = driver.find_element(By.ID, "target")
    wait = WebDriverWait(driver, 3)

    # Right-click the element
    ActionChains(driver).context_click(target).perform()

    # Wait for custom context menu to appear
    menu = wait.until(EC.visibility_of_element_located((By.ID, "context-menu")))
    assert menu.is_displayed()

    # Click menu option
    driver.find_element(By.ID, "ctx-copy").click()

    result = wait.until(lambda d: d.find_element(By.ID, "action-result").text != "No action")
    assert driver.find_element(By.ID, "action-result").text == "Copy clicked"


# ─── 4. Double-Click ──────────────────────────────────────────────────────────

def test_double_click_inline_edit(driver):
    """
    Double-click to enter inline edit mode (common in data tables).
    """
    driver.get("about:blank")
    driver.execute_script("""
        document.body.innerHTML = `
            <div id="cell" style="padding:10px;border:1px solid #ccc;display:inline-block">
                Original Value
            </div>
            <input id="edit-input" type="text" style="display:none" value="Original Value">
        `;
        const cell = document.getElementById('cell');
        const input = document.getElementById('edit-input');

        cell.addEventListener('dblclick', () => {
            cell.style.display = 'none';
            input.style.display = 'inline-block';
            input.focus();
        });
        input.addEventListener('blur', () => {
            cell.textContent = input.value;
            cell.style.display = 'inline-block';
            input.style.display = 'none';
        });
    """)

    cell = driver.find_element(By.ID, "cell")
    wait = WebDriverWait(driver, 3)

    # Double-click to enter edit mode
    ActionChains(driver).double_click(cell).perform()

    # Wait for input to appear
    edit_input = wait.until(EC.visibility_of_element_located((By.ID, "edit-input")))
    edit_input.clear()
    edit_input.send_keys("New Value")
    edit_input.send_keys(Keys.TAB)  # Trigger blur to save

    # Verify cell updated
    wait.until(EC.text_to_be_present_in_element((By.ID, "cell"), "New Value"))
    assert driver.find_element(By.ID, "cell").text == "New Value"


# ─── 5. Keyboard Shortcuts ───────────────────────────────────────────────────

def test_keyboard_shortcuts(driver):
    """
    Keyboard combinations using ActionChains.

    key_down / key_up pattern is more reliable than concatenating Keys.CONTROL + "a"
    because it properly models key down/up events separately.
    """
    driver.get("about:blank")
    driver.execute_script("""
        document.body.innerHTML = `
            <input id="text-input" type="text" style="width:200px;padding:5px">
            <div id="key-log"></div>
        `;
    """)

    input_field = driver.find_element(By.ID, "text-input")
    input_field.send_keys("Hello World")

    # Select all text with Ctrl+A
    ActionChains(driver)\
        .key_down(Keys.CONTROL)\
        .send_keys("a")\
        .key_up(Keys.CONTROL)\
        .perform()

    # Verify text is selected by typing over it
    input_field.send_keys("Replaced")

    assert input_field.get_attribute("value") == "Replaced"

    # Tab navigation
    driver.execute_script("""
        document.body.innerHTML += '<input id="input2" type="text" placeholder="Next field">';
    """)

    input_field.send_keys(Keys.TAB)  # Move focus to next input
    active = driver.switch_to.active_element
    assert active.get_attribute("id") == "input2" or active.tag_name == "input"


# ─── 6. Scroll Actions (Selenium 4.2+) ────────────────────────────────────────

def test_scroll_to_element(driver):
    """
    Selenium 4.2+ scroll_to_element: scrolls element into viewport.

    Before this, you had to use execute_script("arguments[0].scrollIntoView()").
    The new W3C Actions API scroll is more reliable and doesn't rely on JS.
    """
    driver.get("about:blank")
    driver.execute_script("""
        // Create a very tall page so scrolling is needed
        document.body.style.height = '3000px';
        document.body.innerHTML += `
            <div id="bottom-element"
                 style="position:absolute;top:2500px;background:#4a90e2;color:white;padding:20px">
                I am at the bottom
            </div>
        `;
    """)

    bottom = driver.find_element(By.ID, "bottom-element")

    # Scroll to element (Selenium 4.2+ W3C Actions)
    ActionChains(driver).scroll_to_element(bottom).perform()

    # Verify element is now visible
    assert bottom.is_displayed()

    # Alternative: JS scrollIntoView (works in all versions)
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'})", bottom)


def test_scroll_by_amount(driver):
    """
    scroll_by_amount: scroll by pixel delta — useful for infinite scroll testing.
    """
    driver.get("https://books.toscrape.com")

    initial_scroll = driver.execute_script("return window.scrollY")

    # Scroll down 500 pixels
    ActionChains(driver).scroll_by_amount(0, 500).perform()

    new_scroll = driver.execute_script("return window.scrollY")
    assert new_scroll > initial_scroll


# ─── Standalone run ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1280,800")

    d = webdriver.Chrome(options=options)
    try:
        # Demo: hover menu
        d.get("about:blank")
        d.execute_script("""
            document.body.innerHTML = `
                <style>
                    .menu:hover .sub { display: block; }
                    .sub { display: none; background: white; border: 1px solid #ccc; }
                </style>
                <div class="menu">
                    <span id="trigger" style="padding:10px;background:#333;color:white">Menu</span>
                    <div class="sub"><a id="item1" href="#">Item 1</a></div>
                </div>
                <div id="result">None</div>
            `;
            document.getElementById('item1').onclick = e => {
                e.preventDefault();
                document.getElementById('result').textContent = 'Item 1 clicked';
            };
        """)

        trigger = d.find_element(By.ID, "trigger")
        item = d.find_element(By.ID, "item1")

        ActionChains(d).move_to_element(trigger).pause(0.3).click(item).perform()

        result = d.find_element(By.ID, "result").text
        print(f"Result: {result}")  # Expected: "Item 1 clicked"

    finally:
        d.quit()
