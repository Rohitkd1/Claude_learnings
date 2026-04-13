# 02 — Locator Strategies

## What Interviewers Ask

- "What locator strategy do you prefer and why?"
- "When would you use XPath over CSS selectors?"
- "How do you handle dynamic element attributes like auto-generated IDs?"
- "How do you find elements in Shadow DOM?"

---

## Locator Priority (Best to Worst)

Interviewers expect you to know **why** this ordering exists, not just memorize it.

```
1. ID              — fast, unique by spec (but often auto-generated)
2. Name            — form elements, fast
3. CSS Selector    — fast, readable, widely supported
4. XPath           — powerful, slower, necessary for some cases
5. Link Text       — brittle (text changes = broken test)
6. Partial Link Text — even more brittle
7. Tag Name        — too broad, almost never useful alone
8. Class Name      — classes are multi-valued, often generated
```

**Rule of thumb:** Use the most **stable** attribute that uniquely identifies the element.  
Stability = doesn't change when styling, language, or layout changes.

---

## CSS Selectors vs XPath: The Real Comparison

### When to use CSS Selectors (prefer this)
- Querying by attribute, class, ID, pseudo-class
- Forward navigation (parent → child)
- Simpler, faster (browser-native selector engine)

```python
# CSS examples
driver.find_element(By.CSS_SELECTOR, "#login-btn")           # by ID
driver.find_element(By.CSS_SELECTOR, "[data-testid='submit']")  # data attribute
driver.find_element(By.CSS_SELECTOR, "input[type='email']")   # attribute + tag
driver.find_element(By.CSS_SELECTOR, ".form-group > label")   # direct child
driver.find_element(By.CSS_SELECTOR, "ul li:nth-child(3)")    # nth-child
driver.find_element(By.CSS_SELECTOR, "button:not([disabled])") # negation
```

### When XPath is necessary
- Navigating **upward** (child → parent) — CSS cannot do this
- Finding elements by **text content**
- Complex conditional logic across axes

```python
# XPath examples — things CSS cannot do
# Find parent of an element
driver.find_element(By.XPATH, "//label[text()='Email']/parent::div")

# Find element by text content
driver.find_element(By.XPATH, "//button[text()='Submit']")
driver.find_element(By.XPATH, "//button[contains(text(),'Submit')]")  # partial match

# Find by sibling relationship
driver.find_element(By.XPATH, "//label[text()='Username']/following-sibling::input")

# Find ancestor
driver.find_element(By.XPATH, "//span[@class='error']/ancestor::form")
```

---

## Handling Dynamic Attributes

Auto-generated IDs (e.g., `id="react-select-3-input"`) break tests on every render.

### Strategy 1: `data-testid` attributes
```html
<!-- Ask your dev team to add these — they don't change with styling or refactoring -->
<button data-testid="submit-login">Login</button>
```
```python
driver.find_element(By.CSS_SELECTOR, "[data-testid='submit-login']")
```

### Strategy 2: Partial attribute matching
```python
# CSS — attribute starts with
driver.find_element(By.CSS_SELECTOR, "[id^='react-select']")  # starts with

# CSS — attribute ends with
driver.find_element(By.CSS_SELECTOR, "[id$='-input']")  # ends with

# CSS — attribute contains
driver.find_element(By.CSS_SELECTOR, "[class*='btn-primary']")  # contains

# XPath — translate for case-insensitive text match (no native ignore-case in XPath 1.0)
driver.find_element(By.XPATH, "//button[translate(text(),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz')='submit']")
```

### Strategy 3: Structural locators (last resort)
```python
# Relative to stable parent
driver.find_element(By.CSS_SELECTOR, "#login-form input[type='password']")
```

---

## `find_element` vs `find_elements`

```python
# find_element — raises NoSuchElementException if not found
element = driver.find_element(By.ID, "submit")

# find_elements — returns empty list if not found (never raises)
elements = driver.find_elements(By.CSS_SELECTOR, ".list-item")
# Use this for: existence checks, counting, iterating over variable-length lists

# WRONG — checking existence with find_element
try:
    driver.find_element(By.ID, "optional-widget")
    exists = True
except NoSuchElementException:
    exists = False

# CORRECT — checking existence with find_elements
exists = len(driver.find_elements(By.ID, "optional-widget")) > 0
```

---

## Shadow DOM

Web Components encapsulate their DOM in a shadow root. CSS selectors and XPath **cannot pierce** shadow boundaries by default.

```html
<!-- Example shadow DOM structure -->
<custom-login-form>
  #shadow-root
    <input type="email" name="email">
    <input type="password" name="password">
</custom-login-form>
```

```python
# Method 1: JavaScript execution (works pre-Selenium 4.1)
shadow_host = driver.find_element(By.CSS_SELECTOR, "custom-login-form")
shadow_root = driver.execute_script("return arguments[0].shadowRoot", shadow_host)
email_input = shadow_root.find_element(By.CSS_SELECTOR, "input[name='email']")

# Method 2: Selenium 4.1+ native shadow root support
shadow_host = driver.find_element(By.CSS_SELECTOR, "custom-login-form")
shadow_root = shadow_host.shadow_root  # Returns ShadowRoot object
email_input = shadow_root.find_element(By.CSS_SELECTOR, "input[name='email']")
```

---

## Locating Elements in Frames

Elements inside `<iframe>` are invisible to the main document's selector context.

```python
# Wrong — will raise NoSuchElementException
driver.find_element(By.ID, "inside-iframe-element")

# Correct — switch to frame first
driver.switch_to.frame("frame-name")  # by name/id
# or
frame_element = driver.find_element(By.CSS_SELECTOR, "iframe.payment-form")
driver.switch_to.frame(frame_element)

element = driver.find_element(By.ID, "inside-iframe-element")

# Return to main document when done
driver.switch_to.default_content()
```

---

## Performance Comparison

```
                    Speed          Reliability
ID                  ████████████   ██████ (often generated)
CSS Selector        ███████████    █████████ (stable if using data attrs)
XPath (simple)      █████████      █████████
XPath (complex)     ████           ████████ (slow on large DOM)
Class Name          ██████████     ████ (CSS classes change with styling)
Link Text           ████████████   ███ (fails on i18n / text changes)
```

---

## XPath Axes Reference Card

```python
# parent::         - direct parent element
# ancestor::       - any ancestor (parent, grandparent, ...)
# child::          - direct children (same as /)
# descendant::     - any descendant
# following::      - all elements after in document order
# following-sibling:: - siblings after current node
# preceding-sibling:: - siblings before current node
# attribute::      - attributes of current node

# Examples
"//tr[td[text()='John']]/td[2]"              # find 2nd cell in row where 1st cell = 'John'
"//input[@id='x']/following-sibling::button"  # button after input
"//span[contains(@class,'error')][1]"         # first error span
```

---

## Gotchas & Common Mistakes

| Mistake | Impact | Fix |
|---------|--------|-----|
| Using auto-generated `id` attributes | Test breaks on every deploy | Use `data-testid` or stable attributes |
| XPath `//` in long chains | Slow on large DOM (full document scan) | Anchor XPath to a stable parent |
| Using `:nth-child` on dynamic lists | Breaks when items are added/removed | Use attribute-based selector instead |
| `find_element` for existence checks | Raises exception vs returning false | Use `find_elements` and check `len()` |
| CSS `[class='exact']` matching | Fails if element has multiple classes | Use `[class*='partial']` or XPath `contains()` |
| Forgetting to switch back from iframe | Subsequent finds fail in main doc | Always `switch_to.default_content()` in `finally` |

---

## Interview Questions on This Topic

**Q1: Why do most teams prefer CSS selectors over XPath?**  
A: CSS selectors use the browser's native selector engine, making them faster than XPath (which uses a separate evaluation engine). They're also more readable and familiar to front-end developers. XPath's key advantage is bidirectional traversal (going up to parent/ancestor), which CSS cannot do — so XPath is the right choice for those specific cases.

**Q2: How do you handle elements whose IDs change on every page load?**  
A: First, advocate for `data-testid` attributes that devs add specifically for test automation — they don't change with styling or refactoring. If that's not possible, use structural anchors (stable parent IDs + relative child selectors), partial attribute matching (`[id^='prefix']`, `contains(@id,'pattern')`), or text-based XPath as a last resort.

**Q3: How do you select elements inside a Shadow DOM?**  
A: Two approaches. In Selenium 4.1+, find the shadow host element and access `.shadow_root` property directly, then call `find_element` on the shadow root. For older versions, use `execute_script("return arguments[0].shadowRoot", host_element)` to get the shadow root via JavaScript, then query inside it.

**Q4: What's the difference between `find_element` and `find_elements`?**  
A: `find_element` raises `NoSuchElementException` if nothing matches. `find_elements` always returns a list (empty if nothing matches). Use `find_elements` for existence checks (avoid exception-based flow control), counting items in dynamic lists, and iterating over collections.

**Q5: What is a "data-testid" and why is it the best locator strategy?**  
A: A `data-testid` is a custom HTML attribute (e.g., `data-testid="login-button"`) added specifically for test automation. It survives CSS refactors, component renames, text changes, and i18n updates. It has no semantic meaning to the browser, so it doesn't affect behavior. Tools like Testing Library make it a first-class citizen, and companies like Airbnb, Google, and Netflix use it as their primary locator strategy.
