# REST API Framework & Scenario Solutions

Solutions for framework design and scenario-based questions.

---

## Framework Design Solution 1: Framework Architecture

### Layer Architecture

```
┌─────────────────────────────────┐
│           Tests                 │  test_users.py, test_orders.py
│   (what, not how)               │  Assertions, business logic verification
├─────────────────────────────────┤
│        Service Clients          │  UserClient, OrderClient
│   (endpoint-specific methods)   │  list_users(), create_user(), etc.
├─────────────────────────────────┤
│          BaseClient             │  HTTP verb methods (get, post, patch...)
│    (session, retry, logging)    │  Auth, correlation IDs, error handling
├─────────────────────────────────┤
│         requests.Session        │  urllib3 + connection pooling
└─────────────────────────────────┘
```

### What Belongs at Each Layer

**BaseClient**: HTTP concerns only. Auth header, retry adapter, correlation ID, request/response logging, timeout defaults, `APIError` on 4xx/5xx.

**ServiceClient**: API resource semantics. URL path construction, request payload serialization, response deserialization into typed objects.

**Tests**: Business assertions. Status codes, response field values, side effects (created resource exists), error messages.

### Separate Files for Schemas

```
schemas/
├── user_schema.json          # Validated against every /users response
├── order_schema.json
└── error_schema.json         # Consistent error response shape
```

Load schemas from files — don't embed in test code. When the API schema changes, update the file, not every test.

---

## Framework Design Solution 3: Test Data Management

### Recommended Pattern: API-Created, UUID-Named, Fixture-Cleaned

```python
import uuid
import pytest

def unique_email() -> str:
    return f"test-{uuid.uuid4().hex[:8]}@example.com"

@pytest.fixture
def created_user(api_client):
    """Creates user before test, deletes after — even on failure."""
    user = api_client.create_user({
        "name": f"Test User {uuid.uuid4().hex[:6]}",
        "email": unique_email(),
    })
    yield user
    # Teardown: runs even if test fails
    try:
        api_client.delete_user(user["id"])
    except Exception as e:
        print(f"Cleanup warning: {e}")  # Don't let cleanup failure hide test failure
```

### Scope Matrix

| Data Type | Scope | Reason |
|-----------|-------|--------|
| Auth token | session | Expensive to obtain, read-only |
| Admin user | session | Read-only, shared safely |
| Created user for write test | function | Must be isolated per test |
| Created order | function | Write operation, isolation needed |
| Reference data (product catalog) | session | Read-only reference data |

### Parallel Safety

Each worker gets its own data namespace:
```python
import os
import pytest

@pytest.fixture
def worker_namespace():
    """Unique prefix for test data per parallel worker."""
    worker_id = os.environ.get("PYTEST_XDIST_WORKER", "main")
    return f"worker-{worker_id}-{uuid.uuid4().hex[:4]}"
```

---

## Framework Design Solution 5: Mocking Strategy

### Comparison Table

| Approach | Isolation | Speed | Fidelity | Maintenance |
|----------|-----------|-------|----------|-------------|
| `responses` library | Module level | Fast | Partial | Manual sync |
| `pytest-mock` | Function level | Fastest | Lowest | Manual sync |
| WireMock server | Process level | Slower | High | Low |
| Contract tests (Pact) | Per interaction | Medium | Highest | Auto-sync |

### When to Use Each

**`responses` library**: Unit testing client code; no real HTTP hits; mock exact request/response pairs.

**`pytest-mock`**: Mock internal methods of client classes; test error handling without making HTTP calls at all.

**WireMock**: Integration tests where multiple services need to be mocked; stateful mock scenarios; simulating failure modes (delays, random errors).

**Contract tests**: Cross-service compatibility; ensuring providers don't break consumers.

### Mock Drift Prevention

```python
# ANTI-PATTERN: mock defined independently, drifts from reality
responses.add(GET, "/users", json={"users": []})  # API actually returns {"data": []}

# BETTER: mock from the actual API response schema
from schemas.user_schema import USERS_LIST_SCHEMA

def mock_users_list(users: list) -> dict:
    """Build mock response that matches the actual API schema."""
    return {
        "data": users,
        "meta": {"total": len(users), "page": 1, "per_page": 20}
    }
```

---

## Scenario Solution 1: 401 vs 403 Distinction

### Why It Matters for Security

- **401 Unauthorized**: "I don't know who you are" — unauthenticated
- **403 Forbidden**: "I know who you are, but you can't do this" — authenticated but unauthorized

Returning 401 when it should be 403 is a security information leak:
- Tells an attacker "this resource exists, but you're not authenticated"
- May cause clients to incorrectly retry with different auth (re-login instead of giving up)
- OWASP API Security Top 10: Broken Authentication (A2)

### Test That Distinguishes

```python
def test_user_a_cannot_access_user_b_returns_403(api_client_user_a, created_user_b):
    """Authenticated as User A, trying to access User B's data → 403."""
    response = api_client_user_a.get(f"/users/{created_user_b['id']}/profile")

    # MUST be 403, not 401 (user is authenticated)
    assert response.status_code == 403, (
        f"Expected 403 (authenticated but unauthorized), "
        f"got {response.status_code}. "
        f"{'401 means the server thinks we are not authenticated — auth bug!' if response.status_code == 401 else ''}"
    )

    # Error body should have meaningful code
    error = response.json().get("error", {})
    assert error.get("code") in ("FORBIDDEN", "INSUFFICIENT_PERMISSIONS", "ACCESS_DENIED")
```

---

## Scenario Solution 3: Flaky Test Due to Async Processing

### Wrong Fix

```python
# BAD: brittle, incorrect in fast/slow environments
def test_order_email_sent():
    response = client.post("/orders", json={...})
    time.sleep(5)  # Hope it's done by now
    status = client.get(f"/orders/{response.json()['id']}/status").json()
    assert status["email_sent"] is True
```

### Correct Fix: Poll Until State Reached

```python
import time

def wait_for_status(client, order_id: int, expected_status: str, timeout: float = 30) -> dict:
    """Poll order status until expected_status reached or timeout."""
    deadline = time.monotonic() + timeout
    
    while time.monotonic() < deadline:
        response = client.get(f"/orders/{order_id}/status")
        order = response.json()
        
        if order["status"] == expected_status:
            return order
        
        # Don't poll too fast — be a polite client
        time.sleep(0.5)
    
    raise TimeoutError(
        f"Order {order_id} did not reach status '{expected_status}' "
        f"within {timeout}s. Last status: {order.get('status', 'unknown')}"
    )

def test_order_email_sent():
    response = client.post("/orders", json={...})
    order_id = response.json()["id"]
    
    # Wait up to 30 seconds for async processing
    order = wait_for_status(client, order_id, "completed", timeout=30)
    assert order["email_sent"] is True
```

### Right Timeout Value

Poll timeout should be: `(max observed processing time in staging) × 3`

Never use `time.sleep(N)` where N is a guess. Use monitoring data.

---

## Scenario Solution 9: Testing Idempotency

```python
import uuid
import pytest

def test_payment_idempotency(payment_client, created_order):
    """Same idempotency key → same payment, not duplicate."""
    idempotency_key = str(uuid.uuid4())
    payment_payload = {
        "order_id": created_order["id"],
        "amount": 100,
        "currency": "USD",
    }

    # First request
    response1 = payment_client.post(
        "/payments",
        json=payment_payload,
        headers={"Idempotency-Key": idempotency_key},
    )
    assert response1.status_code == 201
    payment1 = response1.json()

    # Second request — same key, same payload
    response2 = payment_client.post(
        "/payments",
        json=payment_payload,
        headers={"Idempotency-Key": idempotency_key},
    )
    assert response2.status_code == 200  # Not 201 — already exists
    payment2 = response2.json()

    # Same payment returned
    assert payment1["id"] == payment2["id"]
    assert payment1["amount"] == payment2["amount"]

    # Negative case: different key = different payment
    response3 = payment_client.post(
        "/payments",
        json=payment_payload,
        headers={"Idempotency-Key": str(uuid.uuid4())},  # Different key!
    )
    assert response3.status_code == 201
    payment3 = response3.json()
    assert payment3["id"] != payment1["id"]  # New payment created
```

---

## Scenario Solution 13: GraphQL API Testing

### Key Differences from REST

| REST | GraphQL |
|------|---------|
| Multiple endpoints | Single `/graphql` endpoint |
| HTTP method matters | Always POST |
| 4xx/5xx for errors | Always 200, errors in `errors` field |
| Response shape fixed | Response shape = query shape |

### Query Pattern

```python
import requests

def graphql_query(url: str, query: str, variables: dict = None, token: str = None) -> dict:
    """Execute a GraphQL query and return the data or raise on errors."""
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    response = requests.post(
        url,
        json={"query": query, "variables": variables or {}},
        headers=headers,
        timeout=(5, 30),
    )
    response.raise_for_status()

    body = response.json()
    if "errors" in body:
        raise AssertionError(f"GraphQL errors: {body['errors']}")

    return body.get("data", {})


# Test example
def test_get_user_graphql(graphql_client):
    data = graphql_query(
        url="https://api.example.com/graphql",
        query="""
            query GetUser($id: ID!) {
                user(id: $id) {
                    id
                    name
                    email
                }
            }
        """,
        variables={"id": "1"},
    )
    assert data["user"]["id"] == "1"
    assert isinstance(data["user"]["name"], str)
```

### Error Handling

```python
# WRONG: checking HTTP status only
assert response.status_code == 200  # Always 200 in GraphQL!

# CORRECT: check the GraphQL errors field
body = response.json()
assert "errors" not in body, f"GraphQL returned errors: {body['errors']}"
```

---

## Scenario Solution 15: API Test Coverage Metrics

### Coverage Dimensions (not line coverage)

**1. Endpoint × Method Coverage**
```
Endpoints tested: 12/15
Methods per endpoint:
  GET /users: ✓ | POST /users: ✓ | ... 
```

**2. Status Code Coverage**
```
GET /users: 200 ✓, 401 ✓, 403 ✓
POST /users: 201 ✓, 400 ✓, 409 ✓, 422 ✓
```

**3. Schema Validation Coverage**
- Every response that returns JSON should be schema-validated
- Error response schema should be consistent (same structure for all errors)

**4. Business Rule Coverage**
- Each constraint in the API spec should have a test:
  - `name` max 100 chars → test with 101 chars
  - Email must be unique → test with duplicate email

### What Your Suite Won't Catch

- Performance under load (need Locust)
- Race conditions in concurrent writes (need multi-threaded test)
- Cross-service contract violations (need Pact)
- Security misconfigurations at infrastructure level (need DAST tools)
- Business flows spanning multiple endpoints (need E2E tests)

### Reporting to Leadership

Frame in business terms:
- "We have 85% endpoint coverage — 2 of 15 endpoints have no tests"
- "We caught 3 API contract bugs this quarter before they reached production"
- "Test suite runs in 8 minutes — gives developers fast feedback on PRs"
- "Flakiness rate: 1.5% — 3 tests under investigation"
