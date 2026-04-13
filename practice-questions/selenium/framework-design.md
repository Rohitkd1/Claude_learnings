# Selenium Framework Design Questions

10 open-ended system design questions. These are discussed verbally in interviews — no single right answer.
Spend 20–30 minutes per question. Solutions in: `solutions/framework-solutions.md`

---

### 1. [Design] Design a Selenium Test Framework from Scratch

**Prompt**: You're joining a company that has no test automation. They have a React SPA with 50+ pages and a 5-person dev team. Design a Selenium test framework from scratch.

**Requirements to address**:
- Project structure (directories, file naming)
- How tests are organized (by feature, by page, by user story?)
- Driver management (local, CI, Grid)
- Reporting (what tool, what gets reported)
- How to handle test data
- CI/CD integration strategy
- What to test at this layer vs. unit/API layer

**Discuss**:
- What would you build in week 1 vs. week 4?
- What are the biggest failure risks?
- How would you measure whether the framework is succeeding?

---

### 2. [Design] Page Object Model vs Screenplay Pattern

**Prompt**: Your team currently uses POM. A senior engineer argues you should switch to the Screenplay Pattern (Serenity/JS style). How do you evaluate this?

**Discuss**:
- What problems does POM have at scale (200+ pages)?
- What does Screenplay solve that POM doesn't?
- What does Screenplay add in complexity?
- What team skills/experience would make Screenplay successful or not?
- What would a migration path look like?
- When would you recommend staying on POM?

---

### 3. [Design] Flaky Test Mitigation Strategy

**Prompt**: Your CI pipeline has 500 Selenium tests. 15% of them are flaky (pass/fail randomly). The team is losing trust in the suite. How do you fix this?

**Discuss**:
- How do you measure flakiness (metrics, tooling)?
- How do you identify which tests are flaky and why?
- Common root causes and their fixes:
  - Timing issues → ?
  - Test data contamination → ?
  - Browser/driver version → ?
  - Animation/loading states → ?
- Do you auto-retry? What are the risks?
- Quarantine strategy — what to do with known-flaky tests?
- Prevention: what process changes prevent new flakiness?

---

### 4. [Design] Parallel Execution Architecture

**Prompt**: Your 500-test suite takes 2 hours to run sequentially. Design a parallel execution strategy to get it under 15 minutes.

**Requirements**:
- Tests cannot share browser sessions
- Some tests need specific test data that can't be shared
- The team has 20 nodes available in CI

**Discuss**:
- pytest-xdist vs. Selenium Grid vs. both?
- How do you partition tests across workers?
- Shared vs. isolated test data in parallel runs
- Database state isolation (if tests write to a DB)
- Reporting — how do you aggregate results from parallel workers?
- What can go wrong? (port conflicts, resource contention, flakiness)

---

### 5. [Design] Multi-Environment Configuration

**Prompt**: The QA team needs to run the same test suite against DEV, STAGING, and PROD. Design the configuration system.

**Discuss**:
- What varies per environment? (URLs, credentials, feature flags)
- Environment variable approach — structure, naming conventions
- `.env` files — when to use, what NOT to put in them
- How tests discover which environment they're running in
- Handling environment-specific data (test accounts, IDs)
- Smoke tests on PROD — how do you prevent data pollution?
- Secrets management (tokens, passwords in CI)

---

### 6. [Design] Screenshot and Video Evidence Collection

**Prompt**: The QA manager wants screenshots on every test failure and video recording for CI runs. Design the evidence collection system.

**Discuss**:
- Screenshot on failure: conftest.py hook approach vs. within tests
- Naming convention (test name, timestamp, worker ID for parallel)
- Storage: local filesystem vs. artifact server vs. S3
- Video recording: browser-level (CDP) vs. OS-level (FFmpeg)
- Integration with pytest-html or Allure reports
- Size management — how to prune old artifacts
- What metadata to embed (test ID, commit SHA, branch)

---

### 7. [Design] Selenium Grid vs. Cloud Browser Farm

**Prompt**: You need to run tests on Chrome, Firefox, Edge, and Safari across Windows and macOS. Compare Selenium Grid (self-hosted) vs. a cloud service like BrowserStack/Sauce Labs.

**Discuss**:
- Total cost of ownership: infrastructure, maintenance, licensing
- Setup complexity: Grid 4 Docker vs. BrowserStack WebDriver setup
- Reliability and uptime differences
- Debugging failures: local replay vs. video playback
- Test speed: latency differences
- Use cases where self-hosted is better
- Use cases where cloud is better
- Hybrid strategy: when to use both

---

### 8. [Design] Test Data Management Strategy

**Prompt**: Your E2E tests need specific user accounts, products, and orders to run. Currently the team has hardcoded test accounts that tests fight over in parallel runs. Design a proper test data strategy.

**Discuss**:
- Data creation: in-test (via API) vs. pre-seeded fixtures vs. database snapshots
- Uniqueness: UUID-based emails, timestamps, namespacing
- Cleanup: yield fixture teardown vs. test data TTL vs. nightly cleanup job
- Parallel isolation: per-worker data, per-test data
- Read-only data: shared fixtures for non-mutating tests
- Sensitive data (payment info, PII): test data masking strategy
- Environments: separate test data per environment?

---

### 9. [Design] Integrating Selenium Tests into CI/CD

**Prompt**: Design a CI/CD pipeline integration for a Selenium test suite. The pipeline runs on GitHub Actions. The app is deployed to Kubernetes.

**Requirements**:
- Tests must run on every PR (not just merge to main)
- Full suite on merge to main
- Smoke tests on production after deployment
- Test failures should block the PR merge

**Discuss**:
- Pipeline stages (test ordering, parallelism)
- Container strategy: Selenium in Docker, app in K8s — how do they connect?
- Driver management in containers (headless, shm_size)
- Test results publishing (GitHub status checks, artifact upload)
- Notification strategy (Slack on failure, not on every run)
- What happens when tests fail intermittently in CI?

---

### 10. [Design] Upgrading from Selenium 3 to Selenium 4

**Prompt**: You've inherited a 300-test Selenium 3 codebase. Design the migration plan to Selenium 4.

**Discuss**:
- What changed between Selenium 3 and 4? (API differences, W3C compliance)
- Migration steps — what breaks?
  - `find_element_by_*` deprecated → `find_element(By.*, ...)`
  - `DesiredCapabilities` → `ChromeOptions`
  - `executable_path` → Selenium Manager
  - Relative locators available now
- Do you upgrade all at once or incrementally?
- Testing the migration: how do you verify nothing broke?
- Team training: what do developers need to know?
- New features to adopt: CDP, BiDi, relative locators
