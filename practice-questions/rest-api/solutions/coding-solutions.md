# REST API Coding Solutions

Detailed solutions with explanations. Attempt questions first.

---

## Solution 1: GET Request and Assert Status

```python
import requests

def get_user(base_url: str, user_id: int) -> dict:
    url = f"{base_url}/users/{user_id}"
    response = requests.get(url, timeout=(5, 10))
    assert response.status_code == 200, (
        f"Expected 200, got {response.status_code} for GET {url}\n"
        f"Response: {response.text}"
    )
    return response.json()
```

**Better pattern** — use `raise_for_status()`:
```python
def get_user(base_url: str, user_id: int) -> dict:
    response = requests.get(f"{base_url}/users/{user_id}", timeout=(5, 10))
    response.raise_for_status()  # Raises HTTPError for 4xx/5xx
    return response.json()
```

`raise_for_status()` is better because the HTTPError carries the response object, making debugging easier.

---

## Solution 2: POST to Create a Resource

```python
import requests

def create_user(base_url: str, name: str, email: str) -> dict:
    response = requests.post(
        f"{base_url}/users",
        json={"name": name, "email": email},  # Sets Content-Type: application/json automatically
        timeout=(5, 10),
    )
    assert response.status_code == 201, (
        f"Expected 201 Created, got {response.status_code}\n"
        f"Body: {response.text}"
    )
    return response.json()
```

**Why `json=` not `data=`?**
- `json=`: serializes dict to JSON, sets `Content-Type: application/json`
- `data=`: sends as form-encoded (`application/x-www-form-urlencoded`)

---

## Solution 3: raise_for_status Pattern

```python
import requests
from requests.exceptions import HTTPError

def safe_get(url: str, **kwargs) -> requests.Response:
    response = requests.get(url, timeout=(5, 10), **kwargs)
    try:
        response.raise_for_status()
    except HTTPError as e:
        print(f"HTTP {e.response.status_code} error for GET {url}")
        raise
    return response
```

---

## Solution 4: Authenticated Request

```python
# Using headers directly
def get_protected_resource(url: str, token: str) -> dict:
    response = requests.get(
        url,
        headers={"Authorization": f"Bearer {token}"},
        timeout=(5, 10),
    )
    response.raise_for_status()
    return response.json()


# Using Session (preferred for multiple requests)
def get_protected_resource_with_session(url: str, token: str) -> dict:
    session = requests.Session()
    session.headers.update({"Authorization": f"Bearer {token}"})
    response = session.get(url, timeout=(5, 10))
    response.raise_for_status()
    return response.json()
```

---

## Solution 5: Query Parameters

```python
def search_users(base_url: str, status: str, page: int, per_page: int) -> list:
    response = requests.get(
        f"{base_url}/users",
        params={"status": status, "page": page, "per_page": per_page},
        timeout=(5, 10),
    )
    response.raise_for_status()
    return response.json()["data"]
```

**Why `params=` dict?** `requests` handles URL encoding automatically. String concatenation is:
- Error-prone (forgetting to URL-encode spaces, special chars)
- Harder to read and test
- Doesn't handle lists correctly

---

## Solution 6: Assert Response Headers

```python
def test_content_type(response: requests.Response) -> None:
    content_type = response.headers.get("Content-Type", "").lower()
    assert "application/json" in content_type, (
        f"Expected Content-Type application/json, got: {response.headers.get('Content-Type')}"
    )
    assert "text/html" not in content_type, (
        f"Unexpected HTML response: {response.headers.get('Content-Type')}"
    )
```

**Note**: `response.headers` is a case-insensitive dict — `headers["content-type"]` == `headers["Content-Type"]`.

---

## Solution 7: Parse Nested JSON Safely

```python
def get_user_city(response_body: dict) -> str | None:
    return (
        response_body
        .get("user", {})
        .get("profile", {})
        .get("address", {})
        .get("city")
    )

# Alternative using a path helper:
def deep_get(d: dict, *keys, default=None):
    for key in keys:
        if not isinstance(d, dict):
            return default
        d = d.get(key, {})
    return d if d != {} else default

city = deep_get(body, "user", "profile", "address", "city")
```

---

## Solution 9: JSON Schema Validation Helper

```python
import pytest
from jsonschema import Draft7Validator, FormatChecker
from jsonschema.exceptions import best_match

def assert_valid_schema(data, schema: dict, label: str = "") -> None:
    validator = Draft7Validator(schema, format_checker=FormatChecker())
    errors = list(validator.iter_errors(data))

    if errors:
        primary = best_match(errors)
        path = " → ".join(str(p) for p in primary.path) if primary.path else "root"

        all_errors = "\n".join(
            f"  [{' → '.join(str(p) for p in e.path) or 'root'}] {e.message}"
            for e in errors
        )

        pytest.fail(
            f"Schema validation failed{' for ' + label if label else ''}:\n"
            f"Primary error at '{path}': {primary.message}\n\n"
            f"All errors ({len(errors)}):\n{all_errors}"
        )
```

---

## Solution 10: Create a Configured Session

```python
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

def create_api_session(
    base_url: str,
    token: str,
    timeout: tuple = (5, 30),
) -> requests.Session:
    retry = Retry(
        total=3,
        backoff_factor=0.5,
        status_forcelist=frozenset({429, 500, 502, 503, 504}),
        allowed_methods=frozenset({"GET", "HEAD", "OPTIONS", "PUT", "DELETE"}),
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retry)

    session = requests.Session()
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    session.headers.update({
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
    })
    session.timeout = timeout  # Note: Session doesn't actually use this automatically
    return session

# Usage: always pass timeout explicitly to each call
# session.get(url, timeout=session.timeout)
```

**Gotcha**: `session.timeout` is a convention — it's NOT automatically applied. You must pass it to each request. Use a `SessionWithTimeout` wrapper for automatic timeout.

---

## Solution 11: Retry with Tenacity

```python
import logging
import requests
from tenacity import (
    retry, stop_after_attempt, wait_exponential,
    retry_if_exception_type, retry_if_result, before_sleep_log
)

logger = logging.getLogger(__name__)

def is_rate_limited(response: requests.Response) -> bool:
    return response.status_code == 429

@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=10),
    retry=(
        retry_if_exception_type(requests.exceptions.Timeout) |
        retry_if_result(is_rate_limited)
    ),
    before_sleep=before_sleep_log(logger, logging.WARNING),
    reraise=True,
)
def fetch_with_retry(url: str, max_attempts: int = 3) -> dict:
    response = requests.get(url, timeout=(5, 10))
    response.raise_for_status()
    return response.json()
```

---

## Solution 12: Mock with responses Library

```python
import requests
import responses as responses_lib

def get_user(user_id: int) -> dict:
    response = requests.get(f"https://api.example.com/users/{user_id}")
    response.raise_for_status()
    return response.json()

@responses_lib.activate
def test_get_user_success():
    responses_lib.add(
        responses_lib.GET,
        "https://api.example.com/users/1",
        json={"id": 1, "name": "Alice"},
        status=200,
    )

    result = get_user(1)

    assert result == {"id": 1, "name": "Alice"}
    assert len(responses_lib.calls) == 1
    assert responses_lib.calls[0].request.url == "https://api.example.com/users/1"
```

---

## Solution 13: Custom Auth Class

```python
from requests.auth import AuthBase
from requests.models import PreparedRequest

class ApiKeyAuth(AuthBase):
    def __init__(self, api_key: str):
        self.api_key = api_key

    def __call__(self, request: PreparedRequest) -> PreparedRequest:
        request.headers["X-API-Key"] = self.api_key
        return request


# Test that verifies the header is sent:
import responses as responses_lib

@responses_lib.activate
def test_api_key_header_sent():
    responses_lib.add(
        responses_lib.GET, "https://api.example.com/data",
        json={"ok": True}, status=200
    )

    requests.get(
        "https://api.example.com/data",
        auth=ApiKeyAuth("my-secret-key")
    )

    sent_headers = responses_lib.calls[0].request.headers
    assert sent_headers["X-API-Key"] == "my-secret-key"
```

---

## Solution 14: User JSON Schema

```python
USER_SCHEMA = {
    "$schema": "http://json-schema.org/draft-07/schema#",
    "type": "object",
    "required": ["id", "name", "email", "status"],
    "additionalProperties": False,
    "properties": {
        "id": {
            "type": "integer",
            "minimum": 1,
        },
        "name": {
            "type": "string",
            "minLength": 1,
            "maxLength": 100,
        },
        "email": {
            "type": "string",
            "format": "email",
        },
        "status": {
            "type": "string",
            "enum": ["active", "inactive", "pending"],
        },
        "age": {
            "type": ["integer", "null"],
            "minimum": 0,
            "maximum": 150,
        },
        "tags": {
            "type": "array",
            "items": {"type": "string"},
            "uniqueItems": True,
            "maxItems": 10,
        },
    },
}
```

---

## Solution 15: pytest Fixtures for API Testing

```python
import os
import uuid
import pytest
import requests

def unique_email() -> str:
    return f"test-{uuid.uuid4().hex[:8]}@example.com"

@pytest.fixture(scope="session")
def api_session() -> requests.Session:
    token = os.environ["API_TEST_TOKEN"]
    session = requests.Session()
    session.headers.update({
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
    })
    yield session
    session.close()

@pytest.fixture
def created_user(api_session: requests.Session):
    """Create user before test, delete after."""
    email = unique_email()
    response = api_session.post(
        f"{os.environ['API_BASE_URL']}/users",
        json={"name": "Test User", "email": email},
    )
    assert response.status_code == 201, f"Failed to create user: {response.text}"
    user = response.json()

    yield user

    # Teardown — runs even on test failure
    user_id = user.get("id")
    if user_id:
        api_session.delete(f"{os.environ['API_BASE_URL']}/users/{user_id}")
```

---

## Solution 20: BaseClient Class

```python
import logging
import time
import uuid
from dataclasses import dataclass
from typing import Optional

import requests
from requests.auth import AuthBase

logger = logging.getLogger(__name__)

@dataclass
class APIError(Exception):
    status_code: int
    message: str
    response: requests.Response

    def __str__(self):
        return f"APIError {self.status_code}: {self.message}"

class BaseClient:
    def __init__(self, base_url: str, timeout=(5, 30), auth=None, raise_on_error=True):
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._raise_on_error = raise_on_error
        self._session = requests.Session()
        if auth:
            self._session.auth = auth
        self._session.headers.update({"Accept": "application/json"})

    def _request(self, method: str, path: str, **kwargs) -> requests.Response:
        url = f"{self._base_url}/{path.lstrip('/')}"
        request_id = str(uuid.uuid4())
        headers = kwargs.pop("headers", {})
        headers["X-Request-ID"] = request_id

        start = time.perf_counter()
        logger.info("→ %s %s [%s]", method, path, request_id[:8])

        response = self._session.request(
            method, url, headers=headers, timeout=self._timeout, **kwargs
        )

        elapsed_ms = (time.perf_counter() - start) * 1000
        logger.info("← %s %s [%s] %.0fms", response.status_code, path, request_id[:8], elapsed_ms)

        if self._raise_on_error and not response.ok:
            try:
                message = response.json().get("message", response.reason)
            except Exception:
                message = response.reason
            raise APIError(response.status_code, message, response)

        return response

    def get(self, path: str, **kwargs): return self._request("GET", path, **kwargs)
    def post(self, path: str, **kwargs): return self._request("POST", path, **kwargs)
    def put(self, path: str, **kwargs): return self._request("PUT", path, **kwargs)
    def patch(self, path: str, **kwargs): return self._request("PATCH", path, **kwargs)
    def delete(self, path: str, **kwargs): return self._request("DELETE", path, **kwargs)
```

---

## Solution 21: Thread-Safe Token Manager

```python
import time
import threading
import requests

class OAuthTokenManager:
    def __init__(self, token_url: str, client_id: str, client_secret: str):
        self._token_url = token_url
        self._client_id = client_id
        self._client_secret = client_secret
        self._token: Optional[str] = None
        self._expiry: float = 0.0
        self._lock = threading.Lock()  # Prevents simultaneous refreshes

    def get_token(self) -> str:
        with self._lock:
            if self._token and time.time() < self._expiry - 60:
                return self._token
            return self._fetch()

    def _fetch(self) -> str:
        response = requests.post(
            self._token_url,
            data={
                "grant_type": "client_credentials",
                "client_id": self._client_id,
                "client_secret": self._client_secret,
            },
            timeout=(5, 10),
        )
        response.raise_for_status()
        data = response.json()
        self._token = data["access_token"]
        self._expiry = time.time() + data["expires_in"]
        return self._token

    def invalidate(self) -> None:
        with self._lock:
            self._token = None
            self._expiry = 0.0
```

**Why `threading.Lock()`?** Without it, two threads could both see the token as expired and both start a refresh. With the lock, only one thread refreshes while others wait for it.
