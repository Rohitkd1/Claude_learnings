# 12 — Best Practices & Anti-Patterns

## What Interviewers Ask

- "What makes an API test suite maintainable?"
- "What are common anti-patterns you've seen in API test suites?"
- "How do you keep test data clean in integration tests?"
- "How would you structure API tests in a CI/CD pipeline?"

---

## The 10 Most Important API Testing Best Practices

### 1. Test at the Right Level

```
Unit tests         → Test service logic with mocked dependencies
Contract tests     → Verify API shape (JSON Schema, Pact)
Integration tests  → Verify actual HTTP behavior end-to-end
E2E tests          → Verify complete user flows
```

API integration tests should verify:
- Status codes
- Response structure (schema)
- Business logic (created resource has correct values)
- Error handling (correct 4xx/5xx with proper error format)

NOT:
- Unit-level business logic (that's for unit tests)
- UI behavior (that's for E2E tests)

### 2. Test Data Isolation

```python
# WRONG — relies on existing data (brittle, order-dependent)
def test_get_user():
    response = requests.get("/users/1")  # Assumes user 1 exists!
    assert response.status_code == 200

# CORRECT — creates its own data
def test_get_user(api_client, created_user):
    response = api_client.get(f"/users/{created_user['id']}")
    assert response.status_code == 200
```

### 3. Always Clean Up

```python
@pytest.fixture
def created_user(api_client):
    """Create user for test, always delete after."""
    user = api_client.create_user({"name": "Temp User", "email": f"tmp-{uuid()}@test.com"})
    yield user
    api_client.delete_user(user["id"])  # Teardown — runs even on failure
```

### 4. One Assertion Type Per Test (mostly)

```python
# WRONG — multiple unrelated assertions make failure diagnosis hard
def test_create_user(api_client):
    r = api_client.create_user(...)
    assert r.status_code == 201                    # Status
    assert r.json()["name"] == "Alice"             # Business logic
    assert "Location" in r.headers                 # Header
    assert r.elapsed.total_seconds() < 1.0         # Performance
    # If this fails — which assertion? Why?

# BETTER — focused tests
def test_create_user_returns_201(api_client): ...
def test_create_user_body_has_correct_name(api_client): ...
def test_create_user_has_location_header(api_client): ...
```

### 5. Use Unique Test Data

```python
import uuid

def unique_email() -> str:
    return f"test-{uuid.uuid4().hex[:8]}@example.com"

# Prevents conflicts when tests run in parallel or rerun
response = api_client.create({"email": unique_email()})
```

### 6. Assert Response Structure + Values

```python
def test_create_user(api_client):
    response = api_client.create({"name": "Alice", "email": "alice@test.com"})

    # 1. Status code
    assert response.status_code == 201

    body = response.json()

    # 2. Structure (key types)
    assert isinstance(body["id"], int)
    assert isinstance(body["name"], str)
    assert isinstance(body["created_at"], str)

    # 3. Values (from input)
    assert body["name"] == "Alice"
    assert body["email"] == "alice@test.com"

    # 4. Server-assigned values (just check they exist and are reasonable)
    assert body["id"] > 0
    assert body["created_at"]  # Non-empty
```

### 7. Never Hardcode IDs or URLs in Tests

```python
# WRONG
response = requests.get("https://prod-api.example.com/users/42")
assert response.json()["name"] == "John Doe"

# CORRECT
response = api_client.get_user(user_id=created_user["id"])
assert response.json()["name"] == created_user["name"]
```

### 8. Test Error Responses Too

```python
# Complete test for an error scenario
def test_create_user_missing_email_returns_422(api_client):
    response = api_client.create({"name": "Alice"})  # Missing email

    assert response.status_code == 422

    error = response.json()
    assert "error" in error                           # Standard error structure
    error_fields = [e["field"] for e in error.get("details", [])]
    assert "email" in error_fields                   # Field-level error
```

### 9. Schema Validate All Responses

```python
from jsonschema import validate

USER_SCHEMA = {
    "type": "object",
    "required": ["id", "name", "email"],
    "properties": {
        "id": {"type": "integer"},
        "name": {"type": "string"},
        "email": {"type": "string", "format": "email"}
    }
}

def test_user_response_schema(api_client, created_user):
    response = api_client.get_user(created_user["id"])
    validate(instance=response.json(), schema=USER_SCHEMA)
```

### 10. Configure for Multiple Environments

```python
import os

BASE_URL = os.getenv("API_BASE_URL", "https://staging-api.example.com")
AUTH_TOKEN = os.getenv("API_AUTH_TOKEN")  # Never hardcode

# Run against different environments:
# API_BASE_URL=https://prod-api.example.com pytest -m smoke
```

---

## Common Anti-Patterns

### 1. Test Chaining (Order Dependency)

```python
# ANTI-PATTERN: tests that must run in order
test_1_create_user()    → creates user with id=42
test_2_update_user()    → updates user 42 (fails if test_1 didn't run!)
test_3_delete_user()    → deletes user 42

# CORRECT: Use fixtures for shared setup
@pytest.fixture
def user(api_client):
    user = api_client.create_user(...)
    yield user
    api_client.delete_user(user["id"])

def test_update_user(api_client, user):  # Independent
    response = api_client.update(user["id"], name="Updated")
    assert response.status_code == 200
```

### 2. Asserting Exact Error Messages

```python
# ANTI-PATTERN: breaks when message wording changes
assert response.json()["error"] == "The user with the provided email already exists in our system."

# CORRECT: assert on code or field, not message text
assert response.json()["error"]["code"] == "DUPLICATE_EMAIL"
# or
assert "email" in [e["field"] for e in response.json()["error"]["details"]]
```

### 3. Using Admin Credentials for All Tests

```python
# ANTI-PATTERN: admin bypasses authz checks
def test_get_user(admin_token):
    response = requests.get("/users/1", headers={"Authorization": f"Bearer {admin_token}"})
    assert response.status_code == 200  # ALWAYS 200 for admin — authz bugs hidden

# CORRECT: test with appropriate role
def test_user_can_get_own_profile(user_token, user_id):
    response = requests.get(f"/users/{user_id}", headers={"Authorization": f"Bearer {user_token}"})
    assert response.status_code == 200

def test_user_cannot_get_other_users_profile(user_a_token, user_b_id):
    response = requests.get(f"/users/{user_b_id}", headers={"Authorization": f"Bearer {user_a_token}"})
    assert response.status_code == 403
```

### 4. Ignoring Response Bodies on Errors

```python
# ANTI-PATTERN: check only status code
def test_create_user_missing_name():
    response = requests.post("/users", json={"email": "test@test.com"})
    assert response.status_code == 400  # Passes but gives no info

# CORRECT: verify the error body too
def test_create_user_missing_name():
    response = requests.post("/users", json={"email": "test@test.com"})
    assert response.status_code in (400, 422)
    error = response.json()
    assert "name" in str(error)  # Error mentions the missing field
```

---

## CI/CD Pipeline Structure

```yaml
# Recommended pipeline stages
stages:
  - test:unit          # Fast, mocked, run on every push
  - test:contract      # Pact consumer tests, generate contracts
  - test:smoke         # 5-10 critical tests, < 5 minutes, every PR
  - test:integration   # Full API test suite, every merge to main
  - test:security      # OWASP checks, weekly or pre-release
  - test:performance   # Load test, pre-release or weekly

# Smoke test markers
@pytest.mark.smoke
def test_api_is_reachable():
    response = requests.get(f"{BASE_URL}/health")
    assert response.status_code == 200

@pytest.mark.smoke
def test_auth_works():
    response = requests.post(f"{BASE_URL}/auth/token", ...)
    assert response.status_code == 200
```

---

## Test Reporting

```python
# pytest.ini
[pytest]
addopts =
    --html=reports/test-report.html  # HTML report
    --self-contained-html             # Single file report
    --json-report                     # JSON for dashboards
    --tb=short                        # Short traceback

# For Allure reporting
# addopts = --alluredir=allure-results

# Run: allure serve allure-results (after test run)
```

---

## Gotchas & Common Mistakes

| Mistake | Impact | Fix |
|---------|--------|-----|
| Hardcoded sleep() for async operations | Slow, fragile | Poll with retry + timeout |
| Not checking Content-Type of response | Wrong format silently accepted | Assert Content-Type on every response |
| Tests pass when API is down (wrong assertion) | False positives | Separate connectivity check; use `raise_for_status()` |
| No correlation IDs | Hard to trace requests in logs | Add `X-Request-ID` header to every request |
| 100% happy-path coverage, 0% error paths | Real-world failures untested | Require negative tests for every endpoint |

---

## Interview Questions on This Topic

**Q1: How do you keep API integration tests from polluting each other?**  
A: Test data isolation: each test creates its own data (unique IDs/emails via UUID), yields it to the test, deletes it in teardown. Never share mutable state between tests. For read-only tests, use predictable shared fixtures (e.g., a pre-seeded test user that no test modifies). For write tests, always clean up in a `finally` or pytest `yield` fixture.

**Q2: How would you structure an API test CI/CD pipeline?**  
A: Multi-stage: (1) Unit tests — every push, under 60 seconds. (2) Contract tests — every push, publish pacts to broker. (3) Smoke tests — every PR, 5-10 tests covering critical paths, under 5 minutes. (4) Integration tests — every merge to main, full suite with retry. (5) Performance tests — weekly or pre-release gate with p95/error-rate thresholds. (6) Security tests — OWASP checks weekly or pre-release.

**Q3: What makes an API test suite maintainable over 12 months?**  
A: (1) Client layer isolates HTTP from test logic — URL changes affect one file. (2) Fixtures manage test data lifecycle — no manual cleanup in tests. (3) Schema validation from a central schema file — contract changes propagate automatically. (4) Environment variables for all configuration — no hardcoded URLs or credentials. (5) Markers for categorization — run subsets quickly. (6) Clear naming conventions — test name describes what it tests, not how.
