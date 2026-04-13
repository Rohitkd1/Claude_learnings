# Selenium Learning Path

## Overview

This section covers Selenium WebDriver from an SDET interview perspective.  
Assumes you already know how to write a basic test — the focus is on **depth**, **edge cases**, and **design decisions** that interviewers probe for.

---

## Learning Path

```
Start here if you need to refresh core mechanics:
  01 → 02 → 03 (Architecture, Locators, Waits — the interview holy trinity)

Then build toward advanced topics:
  04 → 05 → 06 → 07 (WebDriver API, Elements, Actions, Exceptions)

Finally, Selenium 4 and framework thinking:
  08 → 09 → 10 → 11 → 12 (Selenium 4, POM, Parallel, Grid, Best Practices)
```

---

## Theory Files

| File | Topic | Key Interview Themes |
|------|-------|----------------------|
| [01-architecture.md](theory/01-architecture.md) | How Selenium WebDriver works under the hood | W3C protocol, JSON Wire Protocol vs W3C, BiDi |
| [02-locators-strategies.md](theory/02-locators-strategies.md) | Finding elements: strategy, priority, XPath vs CSS | Locator stability, dynamic attributes, shadow DOM |
| [03-waits-synchronization.md](theory/03-waits-synchronization.md) | Implicit, explicit, fluent waits | Custom ExpectedConditions, `time.sleep()` anti-pattern |
| [04-webdriver-api.md](theory/04-webdriver-api.md) | WebDriver methods beyond basics | execute_script, window management, cookies |
| [05-handling-elements.md](theory/05-handling-elements.md) | iFrames, multiple windows, alerts, Select dropdowns | SwitchTo patterns, nested iFrames |
| [06-action-chains.md](theory/06-action-chains.md) | Mouse/keyboard interactions | Drag-and-drop pitfalls, hover menus, key modifiers |
| [07-exceptions-handling.md](theory/07-exceptions-handling.md) | Exception taxonomy and recovery patterns | StaleElementReferenceException, retry logic |
| [08-selenium4-features.md](theory/08-selenium4-features.md) | What's new in Selenium 4 | Relative locators, CDP, Selenium Manager, BiDi |
| [09-framework-design.md](theory/09-framework-design.md) | POM, Page Factory, Screenplay pattern | Maintainability, layering, anti-patterns |
| [10-parallel-execution.md](theory/10-parallel-execution.md) | pytest-xdist, thread safety, fixtures | Fixture scope risks, shared state bugs |
| [11-docker-grid.md](theory/11-docker-grid.md) | Selenium Grid 4, Docker Compose setup | Hub vs node, dynamic grid, scaling |
| [12-best-practices.md](theory/12-best-practices.md) | Anti-patterns, reliability, CI integration | Flakiness root causes, debugging strategies |

---

## Example Files

| File | Demonstrates |
|------|-------------|
| [01_basic_navigation.py](examples/01_basic_navigation.py) | Driver lifecycle, navigation, screenshots |
| [02_locators_demo.py](examples/02_locators_demo.py) | All locator types with pros/cons comments |
| [03_explicit_waits.py](examples/03_explicit_waits.py) | Custom ExpectedConditions, FluentWait |
| [04_iframes_windows.py](examples/04_iframes_windows.py) | Switch to iframe/window/alert, nested frames |
| [05_action_chains.py](examples/05_action_chains.py) | Hover, drag-drop, right-click, key combinations |
| [06_relative_locators.py](examples/06_relative_locators.py) | Selenium 4 relative locators (near, above, below) |
| [07_cdp_network_intercept.py](examples/07_cdp_network_intercept.py) | Chrome DevTools Protocol for network interception |
| [08_pom_example/](examples/08_pom_example/) | Full Page Object Model mini-framework |
| [09_parallel_execution.py](examples/09_parallel_execution.py) | pytest-xdist parallel config |

---

## Key Concepts to Know Cold

Before your interview, be able to explain **without notes**:

1. The difference between implicit and explicit waits — and why mixing them is dangerous
2. Why `StaleElementReferenceException` happens and three ways to handle it  
3. How to handle a test that only fails in CI but passes locally
4. The trade-off between CSS selectors and XPath
5. What the W3C WebDriver protocol is and why it replaced JSON Wire Protocol
6. How POM improves maintainability — and when it becomes over-engineering
7. How Selenium Grid distributes tests across machines
