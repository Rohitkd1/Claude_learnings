# Selenium Scenario-Based Questions

15 real interview dialogue scenarios. These simulate actual interview conversations.
For each: answer as if you're in the interview. Be specific. Mention tools, code patterns, and trade-offs.
Solutions in: `solutions/framework-solutions.md`

---

### Scenario 1: The Flaky Login Test
**Companies**: Amazon, Shopify

> **Interviewer**: "Your login test fails randomly in CI — maybe 1 in 10 runs. Locally it always passes. How do you debug this?"

Walk through your investigation process:
- What information do you gather first? (logs, screenshots, CI environment)
- What are the most common causes of this specific pattern (fails in CI, passes locally)?
- How do you reproduce it?
- What's your fix? (specific code or configuration)

*Hint: Think about headless mode, window size, timing, CI resources (CPU throttling), network latency.*

---

### Scenario 2: StaleElementReferenceException in Production Tests
**Companies**: Microsoft, Various

> **Interviewer**: "A test that clicks a 'Submit' button works fine 90% of the time, but occasionally throws `StaleElementReferenceException`. The button is always visible when this happens."

- Why does this exception occur even when the element is visible?
- What is the most common code pattern that causes this?
- Write the fix — show the code, not just explain it
- Is auto-retry the right solution? When is it masking a real problem?

---

### Scenario 3: Test Suite Takes 3 Hours
**Companies**: Uber, Large orgs

> **Interviewer**: "You've inherited a 400-test Selenium suite. It takes 3 hours to run. The team says 'tests are too slow' but no one has fixed it. What's your approach?"

- How do you measure where the time is actually going?
- What are the typical culprits you'd investigate first?
- What's achievable without architectural changes?
- What requires architectural changes (parallelism, data strategy)?
- How do you prioritize which tests to keep vs. push down the pyramid?

---

### Scenario 4: Automating a File Upload Flow
**Companies**: Dropbox-style products, Various

> **Interviewer**: "You need to automate a file upload feature. The upload button opens the OS native file picker. How do you handle this?"

- Why is the OS native file picker a problem for Selenium?
- What's the correct approach for `<input type="file">` elements?
- What about custom dropzone components (drag and drop, no input element)?
- How would you handle a file upload that requires drag-and-drop to a non-input element?
- Show the code for the standard approach

---

### Scenario 5: Testing Behind Authentication
**Companies**: Enterprise products, B2B SaaS

> **Interviewer**: "Most of the features you need to test require the user to be logged in. Each login takes 3-4 seconds. With 200 tests, that's 10+ minutes just on login. How do you fix this?"

- Cookie injection approach — how does it work?
- What are the risks of cookie injection?
- Session storage / localStorage approach
- Pre-authenticated state: when is it valid to share a session across tests?
- What tests should always do a real login?

---

### Scenario 6: Third-Party Content Breaking Tests
**Companies**: E-commerce sites

> **Interviewer**: "A third-party chat widget sometimes appears and covers the 'Add to Cart' button, causing the test to fail with ElementClickInterceptedException. How do you handle this?"

- Why does `ElementClickInterceptedException` happen?
- Immediate fix: how do you click despite the overlay?
- Long-term fix: is blocking the third-party script a valid approach?
- How do you use CDP to block third-party requests?
- What about flaky third-party analytics scripts slowing down page load?

---

### Scenario 7: Dynamic Content with No Stable Locators
**Companies**: SPAs, React/Vue apps

> **Interviewer**: "The front-end team uses randomly generated CSS class names (e.g., `.abc123__button`). Your locators break on every deploy. What do you do?"

- What's the right conversation to have with the front-end team?
- What attributes should be used for test automation (data-testid, aria-label)?
- Short-term workaround while waiting for the team to add attributes
- Which locator strategies are most resilient to style changes?
- Selector fallback pattern — multiple selectors, use what works

---

### Scenario 8: Shadow DOM Elements
**Companies**: Companies using Web Components

> **Interviewer**: "A new checkout widget uses Web Components with a closed shadow DOM. `driver.find_element` can't find elements inside it. What do you do?"

- What is a shadow DOM and why does Selenium struggle with it?
- Open vs. closed shadow roots — what's the difference for automation?
- JavaScript approach: how do you access shadow root elements?
- Nested shadow DOMs — how do you traverse them?
- Is there a way to avoid this complexity (discuss with the dev team)?

---

### Scenario 9: Tests That Fail Only on Specific Browsers
**Companies**: Cross-browser product teams

> **Interviewer**: "A test passes in Chrome but fails in Firefox. The feature works fine when a human tests it in Firefox manually. How do you debug?"

- What tool differences between Chrome and Firefox affect Selenium tests?
- Which expected conditions behave differently?
- What ActionChains operations differ?
- CSS rendering differences: how do they cause test failures?
- JavaScript execution timing differences
- How do you write browser-agnostic test code?

---

### Scenario 10: Testing an Infinite Scroll List
**Companies**: Social media, news feeds

> **Interviewer**: "You need to verify that a page's infinite scroll loads more items correctly. The list starts with 20 items and loads 20 more when you reach the bottom. How do you automate this?"

- How do you programmatically scroll to the bottom of the page?
- What do you wait for after the scroll? (loading indicator, item count change)
- How do you verify the items are actually new (not duplicates)?
- What's the termination condition if the list is very long?
- Write the code

---

### Scenario 11: Race Condition in Test Setup
**Companies**: Enterprise SaaS

> **Interviewer**: "Your test creates a user via an API call in a fixture, then immediately navigates to the user's profile page in the browser. The test fails because the user isn't visible yet (async propagation). How do you fix this?"

- Why does this happen? (describe the async architecture)
- `time.sleep()` — when is it acceptable?
- Polling strategy: how do you poll the UI or API for the expected state?
- What's the retry/timeout design?
- Is there a test-only API endpoint you could ask the team to create?

---

### Scenario 12: Headless Chrome vs. Headed Chrome Differences
**Companies**: Any team running CI

> **Interviewer**: "A test passes in headed Chrome but fails in headless Chrome. What would cause this?"

List specific differences:
- Default window size
- GPU acceleration
- Font rendering
- Extension behavior
- JavaScript execution timing
- How do you add `--window-size` in headless?
- When should you run headed in CI?

---

### Scenario 13: Testing a Drag-and-Drop Card Reordering
**Companies**: Project management tools (Jira-like)

> **Interviewer**: "The app has a Kanban board where cards can be dragged from one column to another. Automated drag-and-drop isn't working. Walk me through how you'd solve it."

- ActionChains drag_and_drop — why does it fail for HTML5 DnD?
- The decomposed approach (click_and_hold → move_by_offset → release) — why might it still fail?
- JavaScript simulation: show the JS drag event injection approach
- Checking the result: how do you verify the card moved to the correct column?
- What if the app uses a library like react-beautiful-dnd?

---

### Scenario 14: Testing a Multi-Step Wizard with Back Navigation
**Companies**: Checkout flows, onboarding forms

> **Interviewer**: "You're automating a 5-step wizard (form). On step 3, clicking 'Back' and then 'Next' should preserve the step 2 data. How do you structure the test?"

- Should one test cover all 5 steps, or separate tests per step?
- How do you handle the 'Back' button — does it trigger a new page load?
- How do you verify data persistence across navigation?
- If each step is a separate page, what's your POM structure?
- Fluent return types — how do you chain page objects through the wizard?

---

### Scenario 15: Measuring Test Coverage and ROI
**Companies**: All companies (management question)

> **Interviewer**: "How do you know if your Selenium test suite is providing value? What metrics do you track?"

- What does 'coverage' mean for E2E tests? (it's NOT line coverage)
- Defect detection rate: what defects did automation catch vs. manual?
- Run frequency and execution time trends
- Flakiness rate: how do you measure and trend it?
- Maintenance burden: how much time does the team spend fixing broken tests?
- False negatives (tests that pass when there's a real bug): how do you detect?
- How do you communicate this to non-technical stakeholders?
