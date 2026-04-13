# 02 — Headers & Content Types

## What Interviewers Ask

- "What is the difference between `Content-Type` and `Accept`?"
- "How do you test content negotiation?"
- "What caching headers should your API test assertions include?"
- "What is CORS and how do you test it?"

---

## Essential Request Headers

| Header | Purpose | Example |
|--------|---------|---------|
| `Content-Type` | Format of the request body | `application/json; charset=utf-8` |
| `Accept` | Formats the client can handle | `application/json, text/xml;q=0.9` |
| `Authorization` | Authentication credentials | `Bearer eyJ...` |
| `Host` | Target server (required in HTTP/1.1) | `api.example.com` |
| `User-Agent` | Client identification | `MyTestFramework/1.0` |
| `X-Correlation-ID` | Distributed tracing request ID | `550e8400-e29b-41d4-a716` |
| `X-Request-ID` | Per-request unique ID (for logs) | `req-abc123` |
| `If-None-Match` | Conditional GET with ETag | `"33a64df551..."` |
| `If-Modified-Since` | Conditional GET with timestamp | `Wed, 21 Oct 2024 07:28:00 GMT` |

---

## `Content-Type` vs `Accept`

This is a very common interview question.

- **`Content-Type`**: What format am I sending in the request body?
- **`Accept`**: What format(s) can I handle in the response body?

```
→ Client sends:  Content-Type: application/json  (I'm sending JSON)
                 Accept: application/json          (I want JSON back)

← Server sends:  Content-Type: application/json  (I'm responding with JSON)
```

```python
import requests

# Both set
response = requests.post(
    "https://api.example.com/users",
    json={"name": "Alice"},           # requests sets Content-Type: application/json automatically
    headers={"Accept": "application/json"}
)

# Only Content-Type (server sends default format)
response = requests.post(
    "https://api.example.com/users",
    headers={"Content-Type": "application/json"},
    data='{"name": "Alice"}'  # Manual body — no automatic header
)

# Content negotiation test
response = requests.get(
    "https://api.example.com/report",
    headers={"Accept": "text/csv"}    # Ask for CSV instead of JSON
)
assert response.headers["Content-Type"].startswith("text/csv")
```

---

## Common Content Types

| Content-Type | Use Case | Notes |
|-------------|---------|-------|
| `application/json` | REST API requests/responses | Most common |
| `application/x-www-form-urlencoded` | HTML form submissions | `key=value&key2=value2` |
| `multipart/form-data` | File uploads | Includes binary data |
| `text/plain` | Plain text | Avoid for APIs |
| `text/csv` | CSV data export | |
| `application/xml` | XML APIs (SOAP legacy) | |
| `application/pdf` | PDF downloads | |
| `application/octet-stream` | Generic binary | |

---

## Caching Headers

Understanding caching is essential for writing idempotent tests that don't break due to cached responses.

### Response Headers (server → client)

```
Cache-Control: no-cache               # Must revalidate before using cached copy
Cache-Control: no-store               # Don't cache at all (sensitive data)
Cache-Control: max-age=3600           # Cache for 1 hour
Cache-Control: private                # Cache only in browser, not CDN/proxy
Cache-Control: public, max-age=86400  # Cache in CDN/proxy for 24 hours
ETag: "33a64df551425fcc55e4d42a148795d9f25f89d4"  # Version hash
Last-Modified: Wed, 21 Oct 2024 07:28:00 GMT
```

### Request Headers (client → server)

```
If-None-Match: "33a64df551425fcc55e4d42a148795d9f25f89d4"  # Return 304 if not changed
If-Modified-Since: Wed, 21 Oct 2024 07:28:00 GMT           # Return 304 if not changed
Cache-Control: no-cache                                      # Force fresh response
```

```python
def test_etag_caching():
    """Verify that ETag-based caching works correctly."""
    # First request — get the ETag
    r1 = requests.get("https://api.example.com/users/1")
    assert r1.status_code == 200
    etag = r1.headers.get("ETag")
    assert etag, "Server should return ETag for cacheable resources"

    # Second request with ETag — expect 304 Not Modified
    r2 = requests.get(
        "https://api.example.com/users/1",
        headers={"If-None-Match": etag}
    )
    assert r2.status_code == 304
    assert r2.text == ""  # 304 has no body

def test_no_cache_for_sensitive_data():
    """Verify that sensitive endpoints are not cacheable."""
    response = requests.get("https://api.example.com/account/balance",
                           headers={"Authorization": "Bearer token"})
    cache_control = response.headers.get("Cache-Control", "")
    assert "no-store" in cache_control or "private" in cache_control, \
        "Account balance should not be cached by CDN/proxies"
```

---

## CORS Headers

Cross-Origin Resource Sharing — controls which origins can access your API from a browser.

Relevant for testing API endpoints called by frontend apps.

```
# Preflight (OPTIONS) response headers:
Access-Control-Allow-Origin: https://app.example.com  (or * for open APIs)
Access-Control-Allow-Methods: GET, POST, PUT, DELETE, OPTIONS
Access-Control-Allow-Headers: Content-Type, Authorization
Access-Control-Max-Age: 86400   # Cache preflight for 24 hours
Access-Control-Allow-Credentials: true  # Allow cookies/auth headers

# Simple request response headers:
Access-Control-Allow-Origin: https://app.example.com
```

```python
def test_cors_preflight():
    """Verify CORS preflight response for cross-origin requests."""
    response = requests.options(
        "https://api.example.com/users",
        headers={
            "Origin": "https://myapp.example.com",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Content-Type, Authorization"
        }
    )
    assert response.status_code in (200, 204)
    assert "Access-Control-Allow-Origin" in response.headers
    assert "POST" in response.headers.get("Access-Control-Allow-Methods", "")

def test_cors_restricts_unauthorized_origins():
    """Verify that unauthorized origins are rejected."""
    response = requests.options(
        "https://api.example.com/users",
        headers={"Origin": "https://malicious.com"}
    )
    # Should not include the malicious origin in Allow-Origin
    allowed_origin = response.headers.get("Access-Control-Allow-Origin", "")
    assert allowed_origin != "https://malicious.com"
    assert allowed_origin != "*"  # Depending on API design
```

---

## Rate Limiting Headers

```
X-RateLimit-Limit: 100        # Requests allowed per window
X-RateLimit-Remaining: 75    # Requests left in current window
X-RateLimit-Reset: 1735689600  # Unix timestamp when window resets
Retry-After: 60               # Seconds to wait (used with 429)
```

```python
def test_rate_limit_headers_present():
    """Verify that rate limiting metadata is exposed to clients."""
    response = requests.get("https://api.example.com/data",
                           headers={"Authorization": "Bearer token"})
    # Rate limit headers help clients self-throttle
    assert "X-RateLimit-Limit" in response.headers
    assert "X-RateLimit-Remaining" in response.headers

def test_rate_limit_returns_429():
    """Verify that rate limiting kicks in and provides Retry-After."""
    # Exhaust rate limit (be careful in real tests — use a dedicated test account)
    responses = []
    for _ in range(101):  # One more than the limit
        r = requests.get("https://api.example.com/data",
                        headers={"Authorization": "Bearer test-token"})
        responses.append(r)

    last_response = responses[-1]
    assert last_response.status_code == 429
    assert "Retry-After" in last_response.headers
    retry_after = int(last_response.headers["Retry-After"])
    assert retry_after > 0
```

---

## Response Headers to Always Assert

```python
def assert_response_headers(response):
    """Standard header assertions for every API response."""
    # Content type must match what was requested
    assert "application/json" in response.headers.get("Content-Type", "")

    # Security headers (check with your security team)
    headers = response.headers
    # assert "X-Content-Type-Options" in headers    # Prevent MIME sniffing
    # assert "X-Frame-Options" in headers           # Prevent clickjacking
    # assert "Strict-Transport-Security" in headers # Force HTTPS

    # Tracing / observability
    # assert "X-Correlation-ID" in headers or "X-Request-ID" in headers
```

---

## Gotchas & Common Mistakes

| Mistake | Impact | Fix |
|---------|--------|-----|
| `requests.post(url, json=data)` but also manually setting Content-Type to wrong value | Wrong content type sent | Trust `requests` to set Content-Type when using `json=` |
| Not asserting Content-Type in responses | API returns wrong format, test doesn't catch it | Add `Content-Type` assertion to every test |
| Testing with `Accept: */*` only | Misses content negotiation bugs | Explicitly test with `Accept: application/json` |
| Ignoring caching headers | Tests pass with stale data | Verify Cache-Control headers on sensitive endpoints |

---

## Interview Questions on This Topic

**Q1: What is the difference between Content-Type and Accept headers?**  
A: `Content-Type` describes the format of the request body being sent. `Accept` describes what response format the client can handle. The server reads `Accept` to decide what format to respond with (content negotiation). If the server can't produce an acceptable format, it returns 406 Not Acceptable.

**Q2: How do you test caching behavior?**  
A: (1) First request: verify ETag or Last-Modified is in the response. (2) Second request with If-None-Match/If-Modified-Since: verify 304 Not Modified with empty body. (3) After updating the resource: verify a fresh GET returns 200 with new ETag. (4) For sensitive data: verify Cache-Control has no-store or private.

**Q3: What CORS headers should an API return and when?**  
A: For public APIs: `Access-Control-Allow-Origin: *`. For private APIs: the specific allowed origin. For APIs supporting credentials (cookies, auth headers): `Access-Control-Allow-Credentials: true` AND must specify exact origin (not `*`). The preflight (OPTIONS) response must include `Access-Control-Allow-Methods` and `Access-Control-Allow-Headers`.
