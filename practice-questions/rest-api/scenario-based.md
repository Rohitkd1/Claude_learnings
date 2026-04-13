# REST API Scenario-Based Questions

15 real interview dialogue scenarios. Answer as if you're in the interview.
Solutions in: `solutions/framework-solutions.md`

---

### Scenario 1: Debugging a 401 That Should Be 403
**Companies**: Amazon, Auth-heavy SaaS

> **Interviewer**: "A test is sending a valid token for User A, trying to access User B's data. The API returns 401. The security team says it should be 403. Does this distinction matter for testing?"

- What is the semantic difference between 401 and 403?
- What attack does incorrect 401/403 response enable?
- How do you write a test that distinguishes between these?
- How would you report this as a bug — is it a security issue or just semantics?
- Write the test assertion

---

### Scenario 2: Rate Limiting Test Design
**Companies**: Stripe, Twilio, API-first companies

> **Interviewer**: "How do you test that rate limiting is working correctly? You need to verify that the API limits to 100 requests per minute and returns 429 after that."

- How do you generate enough requests in a test without it being slow?
- How do you verify the 429 response structure?
- How do you verify the `Retry-After` header is present and reasonable?
- What's the risk of this test affecting other tests (shared rate limit pool)?
- How do you run this in CI without being permanently rate-limited?

---

### Scenario 3: Flaky Test Due to Async Processing
**Companies**: Event-driven architectures

> **Interviewer**: "You create an order via POST, which triggers an async email. Your test then immediately checks GET /orders/{id}/status — but the status is still 'processing' even though the email was sent. The test fails intermittently."

- Why does this pattern cause flakiness?
- What's wrong with `time.sleep(5)` as a fix?
- Write the correct polling strategy
- What's the right timeout value and how do you decide it?
- Should this test even be at the API integration layer?

---

### Scenario 4: Testing Pagination Correctly
**Companies**: Large dataset APIs

> **Interviewer**: "GET /users returns paginated results. How do you write tests for pagination without knowing how many users are in the database?"

- Test: first page has correct structure (meta fields present)
- Test: data array length ≤ per_page
- Test: page 2 starts after page 1 (no overlap)
- Test: total count is consistent across pages
- What if `total` changes between page fetches (concurrent writes)?
- Write a helper that traverses all pages

---

### Scenario 5: API Returns Different Shapes
**Companies**: Legacy API maintainers

> **Interviewer**: "The API sometimes returns `{ 'user': {...} }` and sometimes returns `{ 'data': {...} }` depending on the endpoint version. How do you write tests that handle this?"

- Is this a bug or a design decision? How do you approach the conversation with the team?
- How do you write assertions that handle multiple valid shapes?
- JSON Schema approach: `anyOf` or `oneOf`?
- When does schema flexibility become a testing liability?
- Versioned schemas: how do you maintain schemas for v1 and v2?

---

### Scenario 6: Testing File Download
**Companies**: Document management systems

> **Interviewer**: "GET /reports/{id}/download returns a PDF file. How do you test this?"

- What assertions are appropriate? (Content-Type, Content-Disposition, file size)
- How do you verify the file content is valid (not just non-empty)?
- How do you test that the PDF is the correct report (not a cached wrong file)?
- Streaming response: how does that affect your test code?
- How do you test that unauthorized users get 403, not the file?

---

### Scenario 7: Schema Drift Between Environments
**Companies**: Multi-environment teams

> **Interviewer**: "Your staging API returns `{ 'user_id': 42 }` but production returns `{ 'id': 42 }`. Your schema tests pass in staging but break in production. How do you handle this?"

- What process failure led to this situation?
- How do you detect this before users hit production?
- Contract testing as a solution — how does it help?
- Environment-specific schemas: when is this acceptable?
- How do you fix the immediate problem without breaking existing consumers?

---

### Scenario 8: Testing Authentication Token Expiry
**Companies**: OAuth2 implementations

> **Interviewer**: "How do you test that the API correctly rejects expired tokens?"

- How do you get an expired token in a test? (time travel, short TTL, backdated JWT)
- What should the response be? (401, specific error code)
- How do you test token refresh behavior?
- How do you test that a refreshed token works?
- Should these be unit tests or integration tests?

---

### Scenario 9: Testing Idempotency
**Companies**: Payment APIs, financial systems

> **Interviewer**: "The payment API supports idempotency keys — sending the same request with the same `Idempotency-Key` header should never create duplicate payments. How do you test this?"

- What does an idempotency test look like?
- How many requests do you send?
- What do you compare between the responses?
- How do you clean up after the test?
- What's the test for the negative case (different keys = different payments)?
- Write the test

---

### Scenario 10: Handling API Versioning in Tests
**Companies**: APIs with long-lived clients

> **Interviewer**: "The API has v1 and v2. v1 is deprecated but still supported. How do you structure tests for both versions?"

- Separate test files vs. parametrize over version?
- How do you share test helpers between v1 and v2?
- v2 has new required fields: how do you test both create payloads?
- How long do you maintain v1 tests after it's deprecated?
- Migration guide: testing that v2 responses are backward-compatible with v1?

---

### Scenario 11: Debugging a 500 That's Hard to Reproduce
**Companies**: All backend API products

> **Interviewer**: "A 500 Internal Server Error is happening intermittently — maybe 1 in 200 requests. You can't reproduce it locally. How do you debug it?"

- What information do you capture from the test when it happens?
- How do you use correlation IDs to find the server logs?
- How do you write a test that reproduces the condition probabilistically?
- Load testing angle: does it happen under concurrent load?
- Reproduction strategy: can you add an endpoint or flag for testing?

---

### Scenario 12: Testing a PATCH Endpoint Correctly
**Companies**: REST API teams

> **Interviewer**: "You're testing `PATCH /users/{id}`. What's the complete test plan?"

Write out specific test cases covering:
- Normal update (single field)
- Update multiple fields at once
- Update with same value (no-op)
- Cannot update read-only fields (id, created_at)
- Partial update: unset fields preserved
- Invalid value for a field
- Missing authorization
- Non-existent resource ID
- Request ID idempotency (if supported)

---

### Scenario 13: GraphQL API Testing
**Companies**: Companies using GraphQL (GitHub, Shopify, Airbnb)

> **Interviewer**: "You're used to REST API testing. The team is switching to GraphQL. What changes in your testing approach?"

- How does testing GraphQL queries differ from GET requests?
- How do you test mutations (create/update/delete)?
- Error handling: GraphQL always returns 200 — how do you check for errors?
- Schema validation: `__schema` introspection
- N+1 query performance issues — how do you detect in tests?
- Tools: plain requests vs. `gql` library vs. `sgqlc`

---

### Scenario 14: API Contract Breakage by a New Deployment
**Companies**: CI/CD-heavy orgs

> **Interviewer**: "A backend deployment removed the `phone` field from the user response. It was optional, so the backend team didn't think it was breaking. Three days later, you discover the mobile app is broken because it depended on `phone`. How do you prevent this?"

- What process failed here?
- Consumer-driven contract testing: how does it catch this?
- JSON Schema with `additionalProperties: false` on the consumer side
- API changelog / deprecation policy: what should it look like?
- Design the contract test that would have caught this
- How do you add contract tests retroactively to an existing service?

---

### Scenario 15: Measuring API Test Suite Quality
**Companies**: QA Managers, Senior SDETs

> **Interviewer**: "How do you know if your API test suite is good? What does 'good coverage' mean for API tests?"

Answer these specific questions:
- What does coverage mean for API tests? (Hint: not line coverage)
- Endpoint coverage: how do you measure what % of endpoints have tests?
- Method × endpoint: are you testing all HTTP methods?
- Status code coverage: do you have tests for each expected status code?
- Schema coverage: do you validate every response structure?
- What defects would your suite NOT catch?
- How do you communicate test quality to engineering leadership?
