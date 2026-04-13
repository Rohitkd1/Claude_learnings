# REST API Test Framework Design Questions

10 open-ended system design questions. Spend 20–30 minutes per question.
Solutions in: `solutions/framework-solutions.md`

---

### 1. [Design] Design a REST API Test Framework from Scratch

**Prompt**: A new microservice API (`/users`, `/orders`, `/products`) is being built. You're the SDET on the team. Design a test framework for it before a single line of code is written.

**Requirements to address**:
- Layer architecture: what layers exist and what does each own?
- How test code calls the API (raw requests vs. client class?)
- Where schemas/contracts live
- Test data: creation, isolation, teardown
- Authentication in tests
- Running against different environments (dev/staging/prod)
- CI/CD integration
- What NOT to test at this layer (belongs at unit level)

**Bonus**: How does the framework change if the API is async (FastAPI + async endpoints)?

---

### 2. [Design] API Client Layer Design

**Prompt**: You have 3 service clients (`UserClient`, `OrderClient`, `ProductClient`). They all share common behavior (auth, retry, logging, timeout). Design the inheritance/composition structure.

**Choose and justify**:
- `BaseClient` inheritance vs. `HTTPSession` composition
- Where does auth live: in BaseClient, in each client, or in a fixture?
- Where do timeouts live: per-request, per-client, in config?
- How do you handle different auth for different clients?
- Error handling: raise custom exception vs. return Response object?
- How do you test the BaseClient itself?

---

### 3. [Design] Test Data Management for REST API Tests

**Prompt**: Your test suite for a User API has 200 tests. Each test needs user data. Currently, tests use a shared test database that gets corrupted between runs. Design a proper test data strategy.

**Discuss**:
- Data creation strategies: via API, direct DB, test fixtures in code
- Uniqueness: how do you prevent email conflicts?
- Isolation: what scope should test data have (function, session)?
- Teardown: yield fixtures vs. finally blocks vs. cleanup job
- Parallel test data: how do worker 1 and worker 2 avoid sharing data?
- Read-only data: when is it OK to share?
- Soft-delete vs. hard-delete in teardown

---

### 4. [Design] Contract Testing Strategy

**Prompt**: You have 5 microservices. Each service has its own API tests, but cross-service integration failures are common — service A changes its response shape and breaks service B's tests. Design a contract testing strategy.

**Discuss**:
- Consumer-driven contracts: who owns the contract?
- Pact: consumer tests → pact file → provider verification
- Pact Broker: what it stores, how CI uses it
- Provider states: what are they, who sets them up?
- Can you can-i-deploy to check compatibility before deployment?
- What happens when the consumer needs a new field the provider doesn't have yet?
- JSON Schema as a lightweight alternative to Pact — when to use each?

---

### 5. [Design] Mocking Strategy for API Tests

**Prompt**: Your UserClient makes API calls to an external payment provider. In testing, you don't want to call the real payment API. Design the mocking strategy.

**Compare**:
- `responses` library (mock at requests level) — pros/cons
- `pytest-mock` / `unittest.mock.patch` — pros/cons
- WireMock (separate mock server) — pros/cons
- Test doubles in test code (hand-written fake) — pros/cons

**Discuss**:
- At what layer do you apply the mock?
- How do you keep mocks in sync with the real API?
- What do you test with mocks vs. what needs a real integration test?
- The danger of "mock drift" — how do you prevent it?

---

### 6. [Design] Multi-Environment API Testing

**Prompt**: Your tests run against DEV, STAGING, and PROD. The same test code must work in all three. Design the configuration system.

**Cover**:
- Environment variable structure (naming conventions, required vs optional)
- `.env` files — what they contain, what must NOT be in them
- How tests select the environment at runtime
- Environment-specific test data accounts
- Smoke tests on PROD — how do you avoid creating real data?
- Feature flags: tests that are only valid when a flag is on
- Secrets management in CI (GitHub Actions secrets, Vault, SSM)

---

### 7. [Design] Async API Testing with httpx

**Prompt**: The team is migrating the API from sync Flask to async FastAPI. Your test suite uses `requests`. How do you handle async API testing?

**Discuss**:
- Does an async server require async test code? (It does not if you use `httpx` sync)
- `httpx.AsyncClient` with `pytest-asyncio` — when is this appropriate?
- `anyio` vs `asyncio` — what's the difference in pytest context?
- Async fixture patterns: `async def` fixtures with `@pytest_asyncio.fixture`
- Testing WebSocket endpoints
- Streaming responses — how do you test chunked responses?
- When would you choose `httpx` over `requests` for sync tests?

---

### 8. [Design] Reporting and Observability for API Tests

**Prompt**: The QA team needs to present API test results to non-technical stakeholders. Design the reporting and observability system.

**Cover**:
- Test reports: pytest-html vs. Allure — when to use each
- What belongs in a test report for an API test failure: request, response, body, headers
- Correlation IDs: how do you trace a test's requests through server logs?
- Metrics: pass rate, duration trends, flakiness rate — what tool?
- Failure notifications: when to alert (Slack, PagerDuty), when not to
- Historical trend analysis: which tests are getting slower over time?
- Integration with Jira/GitHub Issues for failed test → bug workflow

---

### 9. [Design] Security Testing Strategy

**Prompt**: Security has asked you to add OWASP API Top 10 checks to the CI pipeline. Design the security test strategy for the API test suite.

**Cover** (from OWASP API Top 10):
1. BOLA (Broken Object Level Authorization): how do you test it?
2. Broken Authentication: how do you test expired/missing tokens?
3. Excessive Data Exposure: how do you detect it?
4. Rate Limiting: how do you verify 429 behavior?
5. Mass Assignment: how do you test that extra fields are rejected?

**Also discuss**:
- Automated vs. manual security testing — what's appropriate here?
- How often should security tests run (every PR vs. weekly)?
- What tools augment manual security testing (OWASP ZAP, Burp Suite in CI)?
- False positives — how do you handle them?

---

### 10. [Design] API Testing in a CI/CD Pipeline

**Prompt**: Design the complete CI/CD pipeline for API tests for a team deploying to production 10 times per day.

**Cover**:
- Pipeline stages and what runs in each
- Test selection strategy: which tests run on every PR? every merge? pre-prod?
- Parallel test execution: how do you split the suite across jobs?
- Test environment management: who creates/destroys the test environment?
- Preventing bad deployments: what test failures block deployment?
- Rollback strategy: if tests fail post-deployment, how does that work?
- Test results feedback: how fast does a developer see results?
- Special considerations for 10 deploys/day (test suite runtime constraints)
