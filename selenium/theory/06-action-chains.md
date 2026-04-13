# 06 — ActionChains & Advanced Interactions

## What Interviewers Ask

- "How do you perform drag and drop in Selenium?"
- "Why does my drag-and-drop test not work even though the ActionChain code looks correct?"
- "How do you hover over an element to reveal a submenu?"
- "What is the W3C Actions API?"

---

## ActionChains vs W3C Actions API

Selenium 4 replaced the old `ActionChains` implementation with the **W3C Actions API**, which models real hardware input devices:

- **Pointer input** — mouse, touch, stylus
- **Key input** — keyboard
- **Wheel input** — scroll wheel (Selenium 4.2+)

The Python `ActionChains` class now generates W3C-compliant action sequences, but the API surface is the same.

```python
from selenium.webdriver import ActionChains
from selenium.webdriver.common.keys import Keys

actions = ActionChains(driver)
```

---

## Hover (Mouse Over)

```python
# Reveal submenu on hover
menu_item = driver.find_element(By.CSS_SELECTOR, "nav .has-submenu")
submenu_link = driver.find_element(By.CSS_SELECTOR, ".submenu a[href='/products']")

actions = ActionChains(driver)
actions.move_to_element(menu_item)          # Hover over parent
actions.pause(0.3)                           # Brief pause for CSS transition
actions.click(submenu_link)                  # Click submenu item
actions.perform()

# Alternative: chain calls
ActionChains(driver)\
    .move_to_element(menu_item)\
    .pause(0.5)\
    .move_to_element(submenu_link)\
    .click()\
    .perform()

# Hover with offset (for tooltips or specific coordinates)
actions.move_to_element_with_offset(element, x_offset=10, y_offset=5)
```

---

## Drag and Drop

This is notorious for being unreliable in Selenium. There are three approaches:

### Approach 1: Native ActionChains `drag_and_drop`
```python
source = driver.find_element(By.ID, "draggable")
target = driver.find_element(By.ID, "droppable")

actions = ActionChains(driver)
actions.drag_and_drop(source, target).perform()
```

### Approach 2: Decomposed drag-and-drop (more reliable for HTML5 DnD)
```python
# Some React/Angular DnD libraries need the decomposed version
actions = ActionChains(driver)
actions.click_and_hold(source)
actions.move_to_element(target)
actions.release(target)
actions.perform()

# With intermediate pause (helps with some implementations)
ActionChains(driver)\
    .click_and_hold(source)\
    .pause(0.5)\
    .move_by_offset(10, 0)\   # Small jitter to trigger drag start
    .move_to_element(target)\
    .pause(0.5)\
    .release()\
    .perform()
```

### Approach 3: JavaScript-based (for stubborn HTML5 drag-and-drop)
```python
# Many modern DnD libraries use HTML5 DnD events, not mouse events
# Selenium's mouse simulation doesn't trigger HTML5 events properly
DND_SCRIPT = """
    function simulateDragAndDrop(source, target) {
        var evt = document.createEvent('MouseEvents');
        evt.initMouseEvent('dragstart', true, true, window, 0, 0, 0, 0, 0,
            false, false, false, false, 0, null);
        source.dispatchEvent(evt);
        
        var dt = {data: {}};
        var dropEvt = new DragEvent('drop', {
            bubbles: true, cancelable: true, dataTransfer: dt
        });
        target.dispatchEvent(dropEvt);
        
        var endEvt = new DragEvent('dragend', {bubbles: true, cancelable: true});
        source.dispatchEvent(endEvt);
    }
    simulateDragAndDrop(arguments[0], arguments[1]);
"""
driver.execute_script(DND_SCRIPT, source, target)
```

---

## Keyboard Interactions

```python
from selenium.webdriver.common.keys import Keys

# Send keyboard shortcuts
body = driver.find_element(By.TAG_NAME, "body")
body.send_keys(Keys.CONTROL + "a")  # Select all
body.send_keys(Keys.CONTROL + "c")  # Copy
body.send_keys(Keys.CONTROL + "v")  # Paste

# Using ActionChains for key combinations
ActionChains(driver)\
    .key_down(Keys.CONTROL)\
    .send_keys("a")\
    .key_up(Keys.CONTROL)\
    .perform()

# Tab navigation through form fields
email_field = driver.find_element(By.ID, "email")
email_field.send_keys("user@example.com")
email_field.send_keys(Keys.TAB)  # Move to next field

# Clearing an input (some inputs ignore .clear())
input_field = driver.find_element(By.ID, "search")
input_field.click()
input_field.send_keys(Keys.CONTROL + "a")  # Select all
input_field.send_keys(Keys.DELETE)          # Delete selected

# Function keys
driver.find_element(By.TAG_NAME, "body").send_keys(Keys.F5)  # Refresh

# Arrow keys (e.g., for sliders or carousels)
slider = driver.find_element(By.CSS_SELECTOR, "input[type='range']")
slider.click()
for _ in range(5):
    slider.send_keys(Keys.ARROW_RIGHT)
```

---

## Right-Click (Context Menu)

```python
element = driver.find_element(By.ID, "file-item")

# Right-click to open context menu
ActionChains(driver).context_click(element).perform()

# Wait for context menu to appear and click an option
context_option = WebDriverWait(driver, 3).until(
    EC.element_to_be_clickable((By.XPATH, "//li[text()='Delete']"))
)
context_option.click()
```

---

## Double Click

```python
element = driver.find_element(By.ID, "editable-cell")
ActionChains(driver).double_click(element).perform()

# Double-click to enter edit mode in inline-editable tables
cell = driver.find_element(By.CSS_SELECTOR, "td.editable:nth-child(2)")
ActionChains(driver).double_click(cell).perform()
input_cell = WebDriverWait(driver, 3).until(
    EC.presence_of_element_located((By.CSS_SELECTOR, "td.editable input"))
)
input_cell.clear()
input_cell.send_keys("new value")
input_cell.send_keys(Keys.ENTER)
```

---

## Scroll Actions (Selenium 4.2+)

```python
# Scroll to element
actions = ActionChains(driver)
target = driver.find_element(By.ID, "bottom-section")
actions.scroll_to_element(target).perform()

# Scroll by pixel offset
actions.scroll_by_amount(0, 500).perform()  # Scroll down 500px

# Scroll within a specific container (e.g., a scrollable div)
scrollable_div = driver.find_element(By.CSS_SELECTOR, ".scrollable-list")
actions.scroll_to_element(scrollable_div)\
       .scroll_by_amount(0, 300)\  # Scroll inside the container
       .perform()
```

---

## Touch Actions (Mobile)

```python
# Selenium 4 touch actions (W3C compliant)
from selenium.webdriver.common.actions.pointer_input import PointerInput
from selenium.webdriver.common.actions.action_builder import ActionBuilder
from selenium.webdriver.common.actions import interaction

finger = PointerInput(interaction.POINTER_TOUCH, "finger")
actions = ActionBuilder(driver, mouse=finger)

# Tap
actions.pointer_action.move_to_location(200, 300)
actions.pointer_action.click()
actions.perform()

# Swipe
actions.pointer_action.move_to_location(300, 500)
actions.pointer_action.click_and_hold()
actions.pointer_action.move_to_location(300, 100)  # Swipe up
actions.pointer_action.release()
actions.perform()
```

---

## Gotchas & Common Mistakes

| Mistake | Impact | Fix |
|---------|--------|-----|
| `drag_and_drop()` on HTML5 DnD apps | Silently fails — no exception but no drop | Use JS-based DnD simulation for HTML5 events |
| No pause between hover and submenu click | Submenu disappears before click | Add `pause(0.3)` after `move_to_element` |
| `Keys.CONTROL` + string directly on `send_keys` | Works inconsistently | Use `key_down/key_up` in ActionChains |
| Not calling `.perform()` | Actions queued but never executed | Always end action chain with `.perform()` |
| ActionChains on stale element | `StaleElementReferenceException` | Re-fetch the element right before the action |
| Mixing old and new ActionChains API | Deprecated methods removed in Selenium 4 | Use `move_to_element`, not `move_to_element_with_offset` in old style |

---

## Interview Questions on This Topic

**Q1: Why does drag-and-drop often fail in Selenium even with correct ActionChains code?**  
A: Modern drag-and-drop implementations (React DnD, SortableJS, Angular CDK DnD) use HTML5 Drag and Drop events (`dragstart`, `dragover`, `drop`, `dragend`), not mouse events. Selenium's `ActionChains` simulates mouse events, which don't trigger the HTML5 DnD event handlers. The fix is to dispatch the HTML5 DnD events via JavaScript, or use a library like `html5-drag-drop-simulant` injected via `execute_script`.

**Q2: How do you test a hover-triggered submenu?**  
A: Use `ActionChains.move_to_element()` on the parent element, add a short pause (0.3–0.5s for CSS transitions to complete), then move to the submenu item and click. Important: the submenu item must be in the DOM before you move to it — some menus only inject the HTML on hover. If the submenu element is pre-rendered but hidden, move quickly. If it's dynamically injected, wait for it to appear before clicking.

**Q3: What is the W3C Actions API and how does it relate to ActionChains?**  
A: The W3C Actions API is the standardized protocol for modeling user input as sequences of actions on virtual input devices (pointer, keyboard, wheel). Selenium 4's `ActionChains` generates W3C-compliant action sequences under the hood, replacing the old Selenium-specific Actions API. The main change is that actions are now sent as a batch (via `.perform()`) rather than as individual HTTP commands, enabling more precise timing and synchronization.

**Q4: How would you test a keyboard-only navigation flow?**  
A: Tab through focus points using `element.send_keys(Keys.TAB)`, use Enter/Space to activate controls, Arrow keys for menus and sliders. Check `driver.switch_to.active_element` to verify which element has focus. Use `ActionChains.key_down(Keys.SHIFT).send_keys(Keys.TAB).key_up(Keys.SHIFT)` for backwards Tab navigation. This is important for accessibility testing.
