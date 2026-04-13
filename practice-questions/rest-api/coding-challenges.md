# REST API Coding Challenges

25 hands-on coding problems. Write working Python code for each.
Solutions in: `solutions/coding-solutions.md`

---

## Easy [1–8]

### 1. [Easy] [basics] Make a GET Request and Assert Status
**Companies**: All SDET roles

Write a function `get_user(base_url: str, user_id: int) -> dict` that:
- Makes a GET request to `{base_url}/users/{user_id}`
- Raises `AssertionError` if the status code is not 200
- Returns the parsed JSON body

```python
import requests

def get_user(base_url: str, user_id: int) -> dict:
    # Your code here
    pass
```

---

### 2. [Easy] [basics] POST to Create a Resource
**Companies**: All SDET roles

Write a function `create_user(base_url: str, name: str, email: str) -> dict` that:
- Makes a POST request to `{base_url}/users` with JSON body `{"name": ..., "email": ...}`
- Asserts status code is 201
- Returns the created resource as a dict
- Sets `Content-Type: application/json` header

---

### 3. [Easy] [basics] raise_for_status Pattern

Write a function `safe_get(url: str, **kwargs) -> requests.Response` that:
- Makes a GET request
- Calls `raise_for_status()` before returning
- Catches `HTTPError` and prints the status code and URL, then re-raises

```python
from requests.exceptions import HTTPError

def safe_get(url: str, **kwargs) -> requests.Response:
    # Your code here
    pass
```

---

### 4. [Easy] [auth] Make an Authenticated Request

Write a function `get_protected_resource(url: str, token: str) -> dict` that:
- Makes a GET request with `Authorization: Bearer {token}` header
- Returns the JSON body

Also: write the equivalent using a `requests.Session` with the token set once.

---

### 5. [Easy] [params] Query Parameters

Write a function `search_users(base_url: str, status: str, page: int, per_page: int) -> list` that:
- Calls `GET /users` with `status`, `page`, `per_page` as query parameters
- Returns the `data` list from the JSON response
- Uses `params=` dict, NOT string concatenation

---

### 6. [Easy] [headers] Assert Response Headers

Write a test function `test_content_type(response)` that:
- Asserts `Content-Type` header contains `application/json`
- Asserts `Content-Type` is NOT `text/html`
- Case-insensitive comparison (header names are case-insensitive in HTTP)

---

### 7. [Easy] [json] Parse Nested JSON

Given this response body:
```json
{
  "user": {
    "id": 42,
    "profile": {
      "address": {
        "city": "London",
        "country": "GB"
      }
    }
  }
}
```

Write a function `get_user_city(response_body: dict) -> str` that extracts the city using safe access (returns `None` if any nested key is missing, not `KeyError`).

---

### 8. [Easy] [status] Verify All 2xx Status Codes

Write a function `is_success(response: requests.Response) -> bool` that:
- Returns `True` for status codes 200–299
- Returns `False` otherwise
- Does NOT use `response.ok` (implement manually)
- Then explain when you'd prefer `response.ok` vs this manual check

---

## Medium [9–19]

### 9. [Medium] [schema] JSON Schema Validation Helper

Write `assert_valid_schema(data, schema, label="")` that:
- Uses `Draft7Validator` and `FormatChecker`
- Collects ALL validation errors (not just the first)
- Formats them clearly: each on its own line with the field path
- Calls `pytest.fail()` with the formatted message (not `raise`)

---

### 10. [Medium] [session] Create a Configured Session

Write `create_api_session(base_url: str, token: str, timeout=(5, 30)) -> requests.Session` that:
- Creates a `requests.Session`
- Sets `Authorization: Bearer {token}` header
- Sets `Accept: application/json` header
- Sets default timeout
- Mounts a retry adapter: 3 retries, 0.5s backoff, retry on 429/500/502/503/504
- Returns the configured session

---

### 11. [Medium] [retry] Retry with Tenacity

Implement `fetch_with_retry(url: str, max_attempts: int = 3) -> dict` using `tenacity`:
- Retries on `requests.exceptions.Timeout`
- Retries on 429 response (rate limited)
- Uses exponential backoff: 1s, 2s, 4s (multiplier=1, max=10)
- Logs each retry attempt
- Returns the response JSON

```python
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

def fetch_with_retry(url: str, max_attempts: int = 3) -> dict:
    # Your code here
    pass
```

---

### 12. [Medium] [mocking] Mock an API with responses Library

Using the `responses` library, write a test `test_get_user_success`:
- Mocks `GET https://api.example.com/users/1` to return JSON `{"id": 1, "name": "Alice"}`
- Calls a `get_user` function
- Asserts the function returns the correct data
- Verifies exactly 1 HTTP request was made

```python
import responses as responses_lib

@responses_lib.activate
def test_get_user_success():
    # Your code here
    pass
```

---

### 13. [Medium] [auth] Custom Auth Class

Implement `ApiKeyAuth(AuthBase)` that:
- Takes an `api_key` in `__init__`
- Adds `X-API-Key: {api_key}` header to every request
- Works with both `requests.Session` and individual `requests.get()` calls

Then write a test that verifies the header is sent:
```python
from requests.auth import AuthBase

class ApiKeyAuth(AuthBase):
    # Your code here
    pass
```

---

### 14. [Medium] [schema] Write a User JSON Schema

Write a JSON Schema (as a Python dict) for a `User` resource with:
- Required: `id` (integer ≥ 1), `name` (string, 1–100 chars), `email` (string, email format), `status` (enum: active/inactive/pending)
- Optional: `age` (integer, nullable, 0–150), `tags` (array of unique strings, max 10)
- `additionalProperties: false`

---

### 15. [Medium] [fixtures] pytest Fixtures for API Testing

Write these pytest fixtures:
- `api_session` (scope="session"): configured session with test token from `os.environ`
- `created_user` (scope="function"): creates a user via API, yields the user dict, deletes in teardown
- `unique_email`: returns a unique email string using UUID

Make `created_user` depend on `api_session`.

---

### 16. [Medium] [pagination] Paginate Through All Results

Write `get_all_items(client, endpoint: str, page_size: int = 100) -> list[dict]` that:
- Fetches page 1 with `per_page=page_size`
- Checks the `meta.total` field in the response
- Fetches subsequent pages until all items are retrieved
- Returns a flat list of all items
- Handles the case where total is 0

---

### 17. [Medium] [parametrize] Parametrized Validation Tests

Write a parametrized pytest test `test_create_user_validation` that tests these invalid inputs:
- Missing `name` → expect 422
- Missing `email` → expect 422
- Invalid email format → expect 422
- `name` too long (200 chars) → expect 422
- Invalid `role` value → expect 422

Use `@pytest.mark.parametrize` with a list of `(payload, expected_status, error_field)` tuples.

---

### 18. [Medium] [file] Upload a File in a Test

Write a test that:
- Creates a test file in memory (`BytesIO`) with content `"test,data\n1,2\n"`
- Posts it to `{base_url}/upload` as `multipart/form-data`
- Includes form field `description="test file"` alongside the file
- Asserts status code is 200 and response contains the file name

---

### 19. [Medium] [timeout] Timeout Configuration Test

Write a test `test_slow_endpoint_timeout` that:
- Uses `httpbin.org/delay/5` (responds after 5 seconds)
- Sets `read_timeout=2` seconds
- Verifies that `ReadTimeout` is raised
- Verifies the request completes in approximately 2 seconds (not 5)

---

## Hard [20–25]

### 20. [Hard] [framework] Design a BaseClient Class

Implement a `BaseClient` class that:
- Takes `base_url`, `timeout`, `auth` in `__init__`
- Has `get()`, `post()`, `put()`, `patch()`, `delete()` methods
- Each method takes a `path` (relative) and `**kwargs`
- Adds `X-Request-ID` (UUID) to every request
- Logs `→ METHOD /path [request_id]` before each request
- Logs `← STATUS /path [request_id] {elapsed}ms` after each response
- Raises a custom `APIError(status_code, message, response)` for 4xx/5xx when `raise_on_error=True`

---

### 21. [Hard] [oauth] Implement Token Manager with Caching

Implement `OAuthTokenManager` that:
- Fetches a token via Client Credentials grant to a given `token_url`
- Caches the token with its expiry
- Refreshes 60 seconds before expiry
- Is thread-safe (multiple test threads can call `get_token()` safely)
- Has `invalidate()` method to force refresh

```python
import threading

class OAuthTokenManager:
    def __init__(self, token_url: str, client_id: str, client_secret: str):
        self._lock = threading.Lock()
        # Your code here
    
    def get_token(self) -> str:
        # Your code here — must be thread-safe
        pass
```

---

### 22. [Hard] [mocking] Mock with pytest-mock

Write a test that mocks the `requests.Session.get` method using `pytest-mock`:
- The mock returns a fake response with status_code=200 and json data
- Verifies the mocked method was called with the correct URL
- Verifies the response headers are set correctly on the mock

```python
def test_api_client_calls_correct_url(mocker):
    # Your code here — use mocker.patch
    pass
```

---

### 23. [Hard] [contract] Write a Pact Consumer Test

Write a Pact consumer test for `GET /users/{id}`:
- Consumer: `UserService`
- Provider: `UserAPI`
- Interaction: "a request for user 1"
- Given: "user 1 exists"
- Expected response: 200, body with `id=1`, `name` as a string, `email` as email-format string
- Use `Like()` and `Term()` matchers

---

### 24. [Hard] [performance] Write a Basic Load Test with Locust

Write a Locust `User` class that:
- Has `wait_time` of 1–3 seconds between requests
- Has a task `get_user_list` that GET /users with page=1
- Has a task `create_user` (weight 1 vs get's weight 5) that POSTs a new user
- Uses `on_start` to authenticate (get a token)
- Checks response times: fails the task if p95 > 500ms

---

### 25. [Hard] [security] OWASP API Security Tests

Write pytest tests that check for:

**A. Mass Assignment**:
- POST /users with extra field `is_admin: true`  
- Assert the created user does NOT have `is_admin` in the response

**B. BOLA (Broken Object Level Authorization)**:
- Create user A with `user_a_token`
- Try to GET user A's profile using `user_b_token`
- Assert 403 (not 200)

**C. Rate Limiting**:
- Send 20 rapid requests to `GET /users`
- Assert that at some point a 429 response is returned
- Assert the response includes `Retry-After` header

**D. Sensitive Data in URL**:
- Assert that API tokens are never passed as query parameters
- Check that the request URL does NOT contain `token=` or `api_key=`
