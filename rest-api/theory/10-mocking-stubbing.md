# 10 — Mocking & Stubbing

## What Interviewers Ask

- "What is the difference between a mock and a stub?"
- "When would you mock vs when would you do a real HTTP call in tests?"
- "How do you use the `responses` library to mock API calls?"
- "What is WireMock?"

---

## Test Double Taxonomy (Meszaros Definitions)

```
Dummy  — passed around but never used (just fills a parameter slot)
Stub   — provides pre-configured answers to calls (no verification)
Mock   — pre-programmed with expectations; verified after test (spy on calls)
Spy    — records interactions; verified after the fact
Fake   — working implementation (but simpler); e.g., in-memory DB
```

In practice, "mock" is used colloquially to mean any test double. Know the precise definitions for interviews.

---

## `responses` Library — Mock `requests` Calls

`responses` intercepts calls to the `requests` library and returns configured fakes.

```python
import responses
import requests

# Method 1: Decorator
@responses.activate
def test_get_user_success():
    responses.add(
        method=responses.GET,
        url="https://api.example.com/users/1",
        json={"id": 1, "name": "Alice", "email": "alice@example.com"},
        status=200,
    )

    response = requests.get("https://api.example.com/users/1")

    assert response.status_code == 200
    assert response.json()["name"] == "Alice"
    # Real HTTP was never made — responses intercepted it

# Method 2: Context manager
def test_get_user_404():
    with responses.RequestsMock() as rsps:
        rsps.add(
            responses.GET,
            "https://api.example.com/users/999",
            json={"error": "User not found"},
            status=404,
        )
        response = requests.get("https://api.example.com/users/999")
        assert response.status_code == 404

# Dynamic response (different response per call count)
@responses.activate
def test_retry_on_server_error():
    # First two calls fail, third succeeds
    responses.add(responses.GET, "https://api.example.com/data",
                 json={"error": "Server Error"}, status=500)
    responses.add(responses.GET, "https://api.example.com/data",
                 json={"error": "Server Error"}, status=500)
    responses.add(responses.GET, "https://api.example.com/data",
                 json={"data": "success"}, status=200)

    # A client with retry logic should succeed
    session = create_retry_session(total=3)
    response = session.get("https://api.example.com/data")
    assert response.status_code == 200
    assert len(responses.calls) == 3  # Verify retry happened
```

---

## Response Callbacks (Dynamic Mocking)

```python
import responses
import requests

def request_callback(request):
    """Generate dynamic response based on the request."""
    import json
    body = json.loads(request.body)
    user_id = body.get("id", 1)

    # Return different responses based on request content
    if user_id < 0:
        return (400, {}, json.dumps({"error": "Invalid ID"}))
    if user_id > 1000:
        return (404, {}, json.dumps({"error": "Not found"}))
    return (200, {"Content-Type": "application/json"},
            json.dumps({"id": user_id, "name": f"User {user_id}"}))

@responses.activate
def test_dynamic_response():
    responses.add_callback(
        responses.POST,
        "https://api.example.com/users/lookup",
        callback=request_callback,
        content_type="application/json",
    )

    r1 = requests.post("https://api.example.com/users/lookup", json={"id": 1})
    assert r1.status_code == 200

    r2 = requests.post("https://api.example.com/users/lookup", json={"id": -1})
    assert r2.status_code == 400
```

---

## `pytest-mock` — Mock Python Functions

For mocking Python functions, methods, and objects (not HTTP calls).

```python
from unittest.mock import MagicMock, patch
import pytest

# System under test
class UserService:
    def __init__(self, api_client):
        self.api_client = api_client

    def get_user_name(self, user_id: int) -> str:
        response = self.api_client.get_user(user_id)
        if response["status"] == "active":
            return response["name"]
        raise ValueError(f"User {user_id} is not active")

# Tests using pytest-mock
def test_get_active_user_name(mocker):
    """Mock the API client — test only the service logic."""
    mock_client = mocker.MagicMock()
    mock_client.get_user.return_value = {
        "id": 1,
        "name": "Alice",
        "status": "active"
    }

    service = UserService(api_client=mock_client)
    name = service.get_user_name(1)

    assert name == "Alice"
    # Verify the client was called correctly
    mock_client.get_user.assert_called_once_with(1)

def test_inactive_user_raises_error(mocker):
    mock_client = mocker.MagicMock()
    mock_client.get_user.return_value = {
        "id": 2, "name": "Bob", "status": "inactive"
    }

    service = UserService(api_client=mock_client)
    with pytest.raises(ValueError, match="is not active"):
        service.get_user_name(2)

# Patching at the module level (for code you don't control)
def test_external_call_mocked(mocker):
    mock_get = mocker.patch("requests.get")
    mock_get.return_value.status_code = 200
    mock_get.return_value.json.return_value = {"id": 1, "name": "Alice"}

    response = requests.get("https://api.example.com/users/1")
    assert response.json()["name"] == "Alice"
    mock_get.assert_called_with("https://api.example.com/users/1")
```

---

## `respx` — Mock `httpx` Calls

Same concept as `responses` but for `httpx`.

```python
import httpx
import respx
import pytest

@pytest.mark.anyio
async def test_async_api_call():
    with respx.mock:
        respx.get("https://api.example.com/users/1").mock(
            return_value=httpx.Response(200, json={"id": 1, "name": "Alice"})
        )
        respx.post("https://api.example.com/users").mock(
            return_value=httpx.Response(201, json={"id": 2, "name": "Bob"})
        )

        async with httpx.AsyncClient() as client:
            r1 = await client.get("https://api.example.com/users/1")
            assert r1.json()["name"] == "Alice"
```

---

## WireMock — External HTTP Stub Server

WireMock is a Java-based HTTP stub/mock server. Use it when:
- You need stubs accessible from multiple processes
- You need stubs in Docker/CI without code changes
- You want to simulate third-party APIs (payment gateways, etc.)

```yaml
# docker-compose.yml
services:
  wiremock:
    image: wiremock/wiremock:3.3.1
    ports:
      - "8080:8080"
    volumes:
      - ./wiremock/mappings:/home/wiremock/mappings

# wiremock/mappings/get-user.json
{
  "request": {
    "method": "GET",
    "urlPattern": "/users/[0-9]+"
  },
  "response": {
    "status": 200,
    "jsonBody": {
      "id": "{{request.pathSegments.[1]}}",
      "name": "Stub User"
    },
    "headers": {
      "Content-Type": "application/json"
    }
  }
}
```

```python
import requests

# WireMock admin API — configure stubs at runtime
def setup_wiremock_stub(wiremock_url: str):
    """Create a dynamic stub via WireMock Admin API."""
    stub = {
        "request": {
            "method": "POST",
            "url": "/payments",
            "bodyPatterns": [{"matchesJsonPath": "$.amount"}]
        },
        "response": {
            "status": 201,
            "jsonBody": {"transaction_id": "txn_test_001", "status": "pending"},
            "headers": {"Content-Type": "application/json"}
        }
    }
    requests.post(f"{wiremock_url}/__admin/mappings", json=stub)

# Verify calls in WireMock
def verify_payment_called(wiremock_url: str, expected_amount: float):
    verification = {
        "request": {
            "method": "POST",
            "url": "/payments",
            "bodyPatterns": [
                {"matchesJsonPath": f"$.amount[?(@ == {expected_amount})]"}
            ]
        },
        "count": {"equalTo": 1}
    }
    response = requests.post(f"{wiremock_url}/__admin/requests/count",
                            json={"method": "POST", "url": "/payments"})
    assert response.json()["count"] == 1
```

---

## When to Mock vs When Not to Mock

```
Mock when:
✅ Unit testing service logic independent of HTTP transport
✅ Testing error handling for conditions hard to reproduce (network timeout, 503)
✅ Testing code that calls third-party paid APIs (Stripe, Twilio)
✅ Testing in environments without access to real dependencies
✅ Making tests fast and deterministic

Don't mock when:
❌ Testing the actual HTTP client configuration (timeouts, retry, headers)
❌ Integration tests — you want to verify real service interaction
❌ Contract verification — must test against real provider
❌ Just mocking to make a test pass (covering up real integration bugs)
```

---

## Gotchas & Common Mistakes

| Mistake | Impact | Fix |
|---------|--------|-----|
| Mocking what you don't own | Mocks drift from real behavior | Mock at the boundary you control |
| Over-mocking (mock everything) | Tests pass but integration fails | Only mock true external dependencies |
| Not verifying mock was called | Tests pass even if code doesn't call the dependency | Use `assert_called_once_with()` |
| Forgetting `@responses.activate` | Real HTTP made; test is slow or fails | Add decorator/context manager |
| Mock returns wrong structure | Service code fails on correct mock | Keep mock response structure in sync with real API |

---

## Interview Questions on This Topic

**Q1: What is the difference between a mock and a stub?**  
A: A stub provides pre-configured answers to calls — it returns fixed responses without caring about how many times it's called or with what arguments. A mock is pre-programmed with expectations and verifies after the test that it was called correctly (right method, right arguments, right number of times). In Python: `mocker.MagicMock()` starts as a stub; calling `.assert_called_once_with(args)` after the test makes it behave as a mock.

**Q2: When should you mock HTTP calls in API tests?**  
A: Mock when testing service/business logic independent of the network (unit tests), when testing error handling for conditions you can't reproduce in integration (e.g., network timeouts, 503s from a payment gateway), when calling expensive third-party APIs in tests. Don't mock in integration tests, contract verification, or when you're actually testing the HTTP client behavior (timeout config, retry logic, header injection).

**Q3: How does the `responses` library work?**  
A: `responses` installs a request interceptor that captures calls to the `requests` library before they reach the network. When a call matches a registered mock URL and method, it returns the configured response. If a call doesn't match, it raises `ConnectionError` (by default) — preventing accidental real HTTP calls. The `@responses.activate` decorator sets up and tears down the interceptor per test.

**Q4: What is WireMock and when would you use it over `responses`?**  
A: WireMock is a standalone HTTP stub server (Docker image available). Use it when multiple processes need access to the same stubs (e.g., a service under test and your test suite are separate processes), when you want to test with stubs without modifying test code (static mapping files), or when simulating third-party API behavior in a shared test environment. `responses` is simpler for unit/integration tests within a single Python process.
