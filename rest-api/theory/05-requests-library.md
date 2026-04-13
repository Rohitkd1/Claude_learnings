# 05 — `requests` Library: Sessions, Timeouts, Retries

## What Interviewers Ask

- "Why would you use `requests.Session` instead of `requests.get()`?"
- "How do you configure timeouts? What is connect timeout vs read timeout?"
- "How do you implement retry with exponential backoff?"
- "How do you handle SSL certificate verification in tests?"

---

## `requests.get()` vs `requests.Session`

```python
# One-off request — creates a new TCP connection each time
import requests
response = requests.get("https://api.example.com/users")

# Session — reuses TCP connections (connection pooling)
session = requests.Session()
r1 = session.get("https://api.example.com/users")
r2 = session.post("https://api.example.com/users", json={"name": "Alice"})
# Both requests share the same underlying TCP connection
```

### Why use Session

1. **Connection pooling:** Same TCP connection reused → lower latency for sequential requests
2. **Persistent headers:** Set once, applied to all requests
3. **Persistent cookies:** Cookies from responses automatically sent on subsequent requests
4. **Persistent auth:** Set once via `session.auth`
5. **Persistent parameters:** Base URL, params applied to all requests

```python
session = requests.Session()

# Set persistent headers
session.headers.update({
    "Authorization": "Bearer test_token",
    "Accept": "application/json",
    "X-Test-Framework": "pytest",
})

# Set persistent auth
session.auth = ("username", "password")  # Or a custom Auth object

# Set base URL (not built-in, but achievable with BaseUrlSession pattern)
# All requests through this session include the headers above
r1 = session.get("https://api.example.com/users")
r2 = session.get("https://api.example.com/users/123")
r3 = session.delete("https://api.example.com/users/123")
# All three include Authorization header automatically
```

---

## Timeouts — The Critical Detail

**Always set timeouts.** Without a timeout, a request can hang forever, blocking your test suite.

There are two separate timeout values:

```python
# Single value — applies to both connect AND read
response = requests.get("https://api.example.com", timeout=5)

# Tuple — (connect_timeout, read_timeout)
response = requests.get("https://api.example.com", timeout=(3, 10))
# connect_timeout: max time to establish TCP connection (3 seconds)
# read_timeout: max time between bytes received from server (10 seconds)
```

| Timeout Type | Controls | Typical Value |
|-------------|---------|--------------|
| Connect timeout | TCP handshake + server response start | 3–5 seconds |
| Read timeout | Time between received bytes | 10–30 seconds |

```python
from requests.exceptions import (
    ConnectTimeout,
    ReadTimeout,
    ConnectionError,
    Timeout,
)

try:
    response = requests.get("https://api.example.com/slow-operation", timeout=(3, 10))
    response.raise_for_status()  # Raises for 4xx/5xx
except ConnectTimeout:
    print("Could not connect to server within 3 seconds")
except ReadTimeout:
    print("Server stopped responding within 10 seconds")
except ConnectionError:
    print("Network connectivity issue (DNS failure, refused connection)")
except Timeout:
    print("General timeout (covers both connect and read)")
```

---

## `raise_for_status()` — Never Forget This

```python
# WRONG — ignores HTTP errors
response = requests.get("https://api.example.com/users/999")
data = response.json()  # Works even on 404 — you get the error body as dict

# CORRECT — raises HTTPError for 4xx and 5xx
response = requests.get("https://api.example.com/users/999")
response.raise_for_status()  # Raises requests.exceptions.HTTPError if 4xx/5xx
data = response.json()

# With try/except
from requests.exceptions import HTTPError
try:
    response.raise_for_status()
except HTTPError as e:
    print(f"HTTP {response.status_code}: {response.text}")
    raise
```

---

## Retry with Exponential Backoff

### Method 1: `urllib3.util.retry.Retry` (for transient failures)

```python
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import requests

def create_retry_session(
    total: int = 3,
    backoff_factor: float = 0.5,
    status_forcelist: tuple[int, ...] = (500, 502, 503, 504),
) -> requests.Session:
    """
    Create a session that automatically retries on transient failures.

    backoff_factor: sleep time = backoff_factor * (2 ** (retry_number - 1))
    With backoff_factor=0.5: 0.5, 1, 2 seconds between retries.

    status_forcelist: HTTP status codes to retry on.
    Note: Only retries on IDEMPOTENT methods by default (GET, HEAD, etc.).
    POST is NOT retried automatically (could cause duplicates).
    """
    retry = Retry(
        total=total,
        read=total,
        connect=total,
        backoff_factor=backoff_factor,
        status_forcelist=status_forcelist,
        allowed_methods=["GET", "HEAD", "PUT", "DELETE", "OPTIONS"],  # NOT POST
    )
    adapter = HTTPAdapter(max_retries=retry)
    session = requests.Session()
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session


# Usage
session = create_retry_session(total=3, backoff_factor=1)
response = session.get("https://api.example.com/users")  # Retries up to 3x on 5xx
```

### Method 2: `tenacity` for custom retry logic

```python
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
    retry_if_result,
)
import requests

@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=10),
    retry=retry_if_exception_type(requests.exceptions.Timeout),
)
def get_with_retry(url: str, **kwargs):
    """GET with retry on timeout."""
    response = requests.get(url, timeout=(3, 10), **kwargs)
    response.raise_for_status()
    return response

# Retry on specific status codes
@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=30),
    retry=retry_if_result(lambda r: r.status_code in (429, 503)),
    before_sleep=lambda retry_state: print(f"Retrying (attempt {retry_state.attempt_number})..."),
)
def get_with_rate_limit_retry(url: str, **kwargs) -> requests.Response:
    """GET with retry on rate limiting (429) and service unavailable (503)."""
    response = requests.get(url, timeout=(3, 10), **kwargs)
    return response
```

---

## Request/Response Hooks

```python
import time

def log_request(response, *args, **kwargs):
    """Hook: log every request and its duration."""
    elapsed = response.elapsed.total_seconds()
    print(f"{response.request.method} {response.url} → {response.status_code} ({elapsed:.3f}s)")

def assert_json_content_type(response, *args, **kwargs):
    """Hook: verify all responses have JSON content type."""
    if response.request.method != "OPTIONS":  # Skip preflight
        content_type = response.headers.get("Content-Type", "")
        assert "application/json" in content_type, \
            f"Expected JSON content type, got: {content_type}"

session = requests.Session()
session.hooks["response"].append(log_request)
session.hooks["response"].append(assert_json_content_type)

# All requests through this session trigger the hooks automatically
response = session.get("https://httpbin.org/get")
# Output: GET https://httpbin.org/get → 200 (0.234s)
```

---

## SSL Certificate Handling

```python
# NEVER disable SSL verification in production tests
# BAD — vulnerable to MITM attacks
response = requests.get("https://api.example.com", verify=False)

# Acceptable for internal test environments with self-signed certs
# (only if you understand the security trade-off)
response = requests.get("https://internal-api.company.com", verify=False)

# CORRECT — specify custom CA bundle for internal certs
response = requests.get(
    "https://internal-api.company.com",
    verify="/path/to/company-ca-bundle.crt"
)

# Client certificate authentication (mTLS)
response = requests.get(
    "https://api.example.com",
    cert=("/path/to/client.crt", "/path/to/client.key")
)
```

---

## Sending Different Body Types

```python
# JSON (most common for REST APIs)
response = requests.post(url, json={"key": "value"})
# Automatically sets Content-Type: application/json

# Form data (application/x-www-form-urlencoded)
response = requests.post(url, data={"key": "value"})
# Automatically sets Content-Type: application/x-www-form-urlencoded

# Raw body (you control Content-Type)
response = requests.post(
    url,
    data='{"key": "value"}',
    headers={"Content-Type": "application/json"}
)

# Multipart file upload (multipart/form-data)
with open("file.pdf", "rb") as f:
    response = requests.post(url, files={"file": f})

# Binary data
response = requests.post(
    url,
    data=b"\x89PNG\r\n",
    headers={"Content-Type": "image/png"}
)
```

---

## Response Inspection

```python
response = requests.get("https://api.example.com/users/1")

# Status
print(response.status_code)        # 200
print(response.ok)                  # True if 200-299

# Headers
print(response.headers)             # CaseInsensitiveDict
print(response.headers["Content-Type"])

# Body
print(response.text)               # String (decoded with response encoding)
print(response.content)            # Bytes (raw)
print(response.json())             # Parsed JSON → dict/list
print(response.encoding)           # "utf-8"

# Request info (for debugging)
print(response.request.url)
print(response.request.headers)
print(response.request.body)

# Timing
print(response.elapsed.total_seconds())  # Total request time in seconds
```

---

## `httpx` — The Modern Alternative

```python
# httpx has the same interface as requests but supports async
import httpx

# Sync (drop-in replacement for requests in most cases)
response = httpx.get("https://api.example.com/users", timeout=10)
print(response.json())

# Async (for high-throughput testing)
import asyncio

async def test_concurrent_requests():
    async with httpx.AsyncClient() as client:
        tasks = [
            client.get("https://api.example.com/users/1"),
            client.get("https://api.example.com/users/2"),
            client.get("https://api.example.com/users/3"),
        ]
        responses = await asyncio.gather(*tasks)
    
    for r in responses:
        assert r.status_code == 200
    # All 3 requests ran concurrently!

asyncio.run(test_concurrent_requests())
```

---

## Gotchas & Common Mistakes

| Mistake | Impact | Fix |
|---------|--------|-----|
| No timeout set | Tests hang indefinitely on network issues | Always set `timeout=(3, 10)` |
| Not calling `raise_for_status()` | 4xx/5xx silently pass | Call it on every response before parsing body |
| Retry on POST | Duplicate records created | Only auto-retry idempotent methods |
| `verify=False` without comment | Security vulnerability | Add comment explaining why; use custom CA instead |
| Using `requests.get()` in a loop | New TCP connection each time | Use `Session` for multiple requests to same host |

---

## Interview Questions on This Topic

**Q1: Why would you use `requests.Session` instead of module-level functions?**  
A: Sessions provide connection pooling (reusing TCP connections = lower latency), persistent headers/auth (set once, used everywhere), and automatic cookie handling. For test frameworks, sessions ensure consistent auth across all requests and reduce setup overhead. A session-based test client is a first-class object you can pass around, configure, and share across related tests.

**Q2: What is the difference between connect timeout and read timeout?**  
A: Connect timeout limits how long to wait for the TCP connection to be established (server must respond to the handshake). Read timeout limits how long to wait between bytes being received from the server (after the connection is open). Set connect low (3-5s) since a server that doesn't respond quickly is unreachable. Set read higher (10-30s) for endpoints that legitimately take time to generate responses.

**Q3: How do you implement retry with exponential backoff in Python?**  
A: Two approaches. (1) `urllib3.util.retry.Retry` + `HTTPAdapter`: handles transport-level retries, retries idempotent methods on 5xx and timeouts, backoff configurable. Best for simple cases. (2) `tenacity`: more flexible, handles arbitrary retry conditions (e.g., specific status codes, custom exceptions), supports `wait_exponential`, `retry_if_result`, before/after sleep hooks. Use for complex retry logic.

**Q4: When should you NOT retry a request?**  
A: Never auto-retry POST (not idempotent — creates duplicate resources). Don't retry 400/401/403/404 — these are client errors that won't change with retry. Do retry: 408 (timeout), 429 (rate limit — with Retry-After delay), 500/502/503/504 (transient server errors). Only retry idempotent methods automatically; require explicit retry logic for non-idempotent methods.
