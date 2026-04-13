# 09 — API Framework Design

## What Interviewers Ask

- "How would you design a test framework for a REST API from scratch?"
- "What layers should an API test framework have?"
- "How do you avoid code duplication across API tests?"
- "How do you handle authentication in your API test framework?"

---

## Framework Layers

A well-designed API test framework has three layers:

```
┌──────────────────────────────────────────────────────────┐
│  Tests                                                    │
│  (test logic, assertions, test data)                     │
│  test_users.py, test_orders.py                           │
└──────────────────────┬───────────────────────────────────┘
                       │ uses
┌──────────────────────▼───────────────────────────────────┐
│  API Clients (Service Layer)                             │
│  (business operations, parameter handling)               │
│  UserClient, OrderClient, AuthClient                     │
└──────────────────────┬───────────────────────────────────┘
                       │ inherits from
┌──────────────────────▼───────────────────────────────────┐
│  Base Client (Transport Layer)                           │
│  (HTTP mechanics, auth, retry, logging)                  │
│  BaseClient                                              │
└──────────────────────────────────────────────────────────┘
```

---

## Base Client

```python
# clients/base_client.py
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import logging

logger = logging.getLogger(__name__)


class BaseClient:
    """
    Transport layer: handles HTTP mechanics, auth, retry, logging.

    All service clients inherit from this. Tests never instantiate BaseClient.
    """

    def __init__(
        self,
        base_url: str,
        auth_token: str | None = None,
        timeout: tuple[float, float] = (5.0, 30.0),
        retries: int = 3,
    ):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

        self.session = requests.Session()
        self._configure_headers(auth_token)
        self._configure_retry(retries)

    def _configure_headers(self, auth_token: str | None) -> None:
        """Set headers that apply to every request."""
        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "User-Agent": "APITestFramework/1.0",
        }
        if auth_token:
            headers["Authorization"] = f"Bearer {auth_token}"
        self.session.headers.update(headers)

    def _configure_retry(self, total: int) -> None:
        """Configure retry on transient server errors."""
        retry = Retry(
            total=total,
            backoff_factor=0.5,
            status_forcelist=(500, 502, 503, 504),
            allowed_methods=("GET", "HEAD", "PUT", "DELETE"),
        )
        adapter = HTTPAdapter(max_retries=retry)
        self.session.mount("https://", adapter)
        self.session.mount("http://", adapter)

    def _url(self, path: str) -> str:
        return f"{self.base_url}/{path.lstrip('/')}"

    def _log_request(self, response: requests.Response) -> None:
        elapsed = response.elapsed.total_seconds()
        logger.debug(
            "%s %s → %s (%.3fs)",
            response.request.method,
            response.url,
            response.status_code,
            elapsed,
        )

    def get(self, path: str, **kwargs) -> requests.Response:
        response = self.session.get(self._url(path), timeout=self.timeout, **kwargs)
        self._log_request(response)
        return response

    def post(self, path: str, **kwargs) -> requests.Response:
        response = self.session.post(self._url(path), timeout=self.timeout, **kwargs)
        self._log_request(response)
        return response

    def put(self, path: str, **kwargs) -> requests.Response:
        response = self.session.put(self._url(path), timeout=self.timeout, **kwargs)
        self._log_request(response)
        return response

    def patch(self, path: str, **kwargs) -> requests.Response:
        response = self.session.patch(self._url(path), timeout=self.timeout, **kwargs)
        self._log_request(response)
        return response

    def delete(self, path: str, **kwargs) -> requests.Response:
        response = self.session.delete(self._url(path), timeout=self.timeout, **kwargs)
        self._log_request(response)
        return response
```

---

## Service Client (API Layer)

```python
# clients/user_client.py
from dataclasses import dataclass
from typing import Any
import requests
from clients.base_client import BaseClient


@dataclass
class CreateUserRequest:
    """Type-safe request builder — no raw dicts in tests."""
    name: str
    email: str
    role: str = "user"
    age: int | None = None

    def to_dict(self) -> dict:
        data = {"name": self.name, "email": self.email, "role": self.role}
        if self.age is not None:
            data["age"] = self.age
        return data


class UserClient(BaseClient):
    """
    API operations for the /users resource.

    Encapsulates all user-related HTTP calls.
    Tests call these methods — never raw HTTP.
    """

    BASE_PATH = "/users"

    def get_all(
        self,
        page: int = 1,
        per_page: int = 20,
        role: str | None = None,
        status: str | None = None,
    ) -> requests.Response:
        """GET /users — list users with optional filters."""
        params: dict[str, Any] = {"page": page, "per_page": per_page}
        if role:
            params["role"] = role
        if status:
            params["status"] = status
        return self.get(self.BASE_PATH, params=params)

    def get_by_id(self, user_id: int) -> requests.Response:
        """GET /users/{id}"""
        return self.get(f"{self.BASE_PATH}/{user_id}")

    def create(self, request: CreateUserRequest) -> requests.Response:
        """POST /users"""
        return self.post(self.BASE_PATH, json=request.to_dict())

    def update(self, user_id: int, **fields) -> requests.Response:
        """PATCH /users/{id} — partial update."""
        return self.patch(f"{self.BASE_PATH}/{user_id}", json=fields)

    def replace(self, user_id: int, request: CreateUserRequest) -> requests.Response:
        """PUT /users/{id} — full replacement."""
        return self.put(f"{self.BASE_PATH}/{user_id}", json=request.to_dict())

    def delete(self, user_id: int) -> requests.Response:
        """DELETE /users/{id}"""
        return super().delete(f"{self.BASE_PATH}/{user_id}")

    # ─── Convenience methods for tests ────────────────────────────────────

    def create_and_get_id(self, request: CreateUserRequest) -> int:
        """Create a user and return the ID. Raises on failure."""
        response = self.create(request)
        response.raise_for_status()
        return response.json()["id"]

    def exists(self, user_id: int) -> bool:
        """Return True if user exists."""
        return self.get_by_id(user_id).status_code == 200
```

---

## pytest Fixtures (conftest.py)

```python
# conftest.py
import uuid
import os
import pytest
import requests
from clients.user_client import UserClient, CreateUserRequest


BASE_URL = os.getenv("API_BASE_URL", "https://api.example.com")


@pytest.fixture(scope="session")
def auth_token() -> str:
    """
    Session-scoped: get auth token once for the entire test session.

    Token is reused across all tests. If token expires during a long session,
    add refresh logic here.
    """
    response = requests.post(
        f"{BASE_URL}/auth/token",
        json={"client_id": os.environ["TEST_CLIENT_ID"],
              "client_secret": os.environ["TEST_CLIENT_SECRET"],
              "grant_type": "client_credentials"}
    )
    response.raise_for_status()
    return response.json()["access_token"]


@pytest.fixture(scope="function")
def user_client(auth_token) -> UserClient:
    """Function-scoped user client — creates new Session per test."""
    return UserClient(base_url=BASE_URL, auth_token=auth_token)


@pytest.fixture(scope="function")
def created_user(user_client) -> dict:
    """
    Create a unique user for the test, yield its data, delete after test.

    The unique email ensures no conflicts in parallel execution.
    Teardown always runs — even if the test fails.
    """
    unique_suffix = uuid.uuid4().hex[:8]
    request = CreateUserRequest(
        name=f"Test User {unique_suffix}",
        email=f"test-{unique_suffix}@example.com"
    )

    response = user_client.create(request)
    response.raise_for_status()
    user = response.json()

    yield user  # Provide user data to the test

    # Teardown: clean up the created user
    try:
        user_client.delete(user["id"])
    except Exception:
        pass  # Ignore cleanup failures — test data will expire anyway
```

---

## Test Layer

```python
# tests/test_users.py
import pytest
from clients.user_client import CreateUserRequest


class TestGetUser:
    def test_get_existing_user_returns_200(self, user_client, created_user):
        response = user_client.get_by_id(created_user["id"])
        assert response.status_code == 200
        assert response.json()["id"] == created_user["id"]

    def test_get_nonexistent_user_returns_404(self, user_client):
        response = user_client.get_by_id(user_id=9999999)
        assert response.status_code == 404

    def test_get_user_response_has_required_fields(self, user_client, created_user):
        response = user_client.get_by_id(created_user["id"])
        user = response.json()
        # Schema validation or field checks
        assert all(field in user for field in ["id", "name", "email", "created_at"])


class TestCreateUser:
    def test_create_user_returns_201(self, user_client):
        request = CreateUserRequest(
            name="Create Test User",
            email=f"create-{__import__('uuid').uuid4().hex[:8]}@test.com"
        )
        response = user_client.create(request)
        assert response.status_code == 201

        # Cleanup
        if response.status_code == 201:
            user_client.delete(response.json()["id"])

    def test_create_user_returns_location_header(self, user_client):
        request = CreateUserRequest(
            name="Header Test",
            email=f"header-{__import__('uuid').uuid4().hex[:8]}@test.com"
        )
        response = user_client.create(request)
        assert "Location" in response.headers
        assert str(response.json()["id"]) in response.headers["Location"]

        if response.status_code == 201:
            user_client.delete(response.json()["id"])
```

---

## Multi-Environment Support

```python
# config/settings.py
import os
from dataclasses import dataclass

@dataclass(frozen=True)
class Environment:
    name: str
    base_url: str
    auth_url: str
    client_id: str
    client_secret: str

ENVIRONMENTS: dict[str, Environment] = {
    "local": Environment(
        name="local",
        base_url="http://localhost:8000",
        auth_url="http://localhost:8000/auth/token",
        client_id=os.getenv("LOCAL_CLIENT_ID", "local_client"),
        client_secret=os.getenv("LOCAL_CLIENT_SECRET", "local_secret"),
    ),
    "staging": Environment(
        name="staging",
        base_url="https://staging-api.example.com",
        auth_url="https://staging-auth.example.com/token",
        client_id=os.getenv("STAGING_CLIENT_ID", ""),
        client_secret=os.getenv("STAGING_CLIENT_SECRET", ""),
    ),
    "production": Environment(
        name="production",
        base_url="https://api.example.com",
        auth_url="https://auth.example.com/token",
        client_id=os.getenv("PROD_CLIENT_ID", ""),
        client_secret=os.getenv("PROD_CLIENT_SECRET", ""),
    ),
}

def get_env() -> Environment:
    env_name = os.getenv("TEST_ENV", "staging")
    return ENVIRONMENTS[env_name]

# Usage: TEST_ENV=production pytest tests/ -m smoke
```

---

## Gotchas & Common Mistakes

| Mistake | Impact | Fix |
|---------|--------|-----|
| Raw HTTP in test methods | Duplication; hard to maintain | Use client layer |
| Session-scoped clients with function-scoped data | State leaks between tests | Match fixture scope: function-scoped client for isolated tests |
| Hardcoded base URL | Tests fail in other environments | Use `TEST_ENV` env var |
| No teardown for created resources | Test pollution accumulates | Use `yield` fixtures with cleanup |
| Passwords/tokens in test code | Security leak | Use environment variables |

---

## Interview Questions on This Topic

**Q1: Walk me through the layers of an API test framework.**  
A: Three layers. (1) Transport/Base layer: HTTP mechanics, authentication, retry, logging — `BaseClient`. (2) Service layer: business-level API operations mapped to typed methods — `UserClient.create()`, `OrderClient.place()`. (3) Test layer: test scenarios, assertions, test data. Each layer has a single responsibility. Tests don't know about HTTP; clients don't know about test scenarios.

**Q2: How do you handle multi-environment testing?**  
A: Environment configuration is driven by an environment variable (`TEST_ENV=staging`). Each environment has its own base URL, auth credentials, and configuration. A session-scoped `auth_token` fixture fetches credentials from env vars specific to the target environment. Tests never reference URLs or credentials directly — they go through the client layer.

**Q3: Why use typed request objects instead of raw dicts?**  
A: Type safety — IDE autocomplete, type checkers catch missing/wrong fields. Readability — `CreateUserRequest(name="Alice", email="alice@test.com")` is self-documenting vs `{"name": "Alice", "email": "alice@test.com"}`. Reuse — the same `CreateUserRequest` dataclass is used across all user creation tests. Consistency — ensures the API is always called the same way.
