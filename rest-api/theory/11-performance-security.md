# 11 — Performance & Security Testing

## What Interviewers Ask

- "How do you do load testing for an API?"
- "What are the OWASP API Security Top 10?"
- "How would you test for SQL injection in an API?"
- "What is the difference between load testing and stress testing?"

---

## Performance Testing Types

| Type | Goal | When to Use |
|------|------|-------------|
| **Load test** | Verify behavior at expected load | Pre-release validation |
| **Stress test** | Find breaking point (max capacity) | Capacity planning |
| **Spike test** | Verify response to sudden traffic spikes | Flash sale / event prep |
| **Soak/Endurance** | Find memory leaks and degradation over time | Long-running service stability |
| **Smoke test** | Basic performance sanity check | Every deployment |

---

## Locust — Python-Native Load Testing

```python
# locustfile.py
from locust import HttpUser, task, between, events
import json

class APIUser(HttpUser):
    """
    Simulates a user making API calls.

    wait_time: random delay between tasks (1-3 seconds simulates real users)
    """
    wait_time = between(1, 3)
    host = "https://api.example.com"

    def on_start(self):
        """Called when a simulated user starts — analogous to test setup."""
        # Authenticate and store token
        response = self.client.post(
            "/auth/token",
            json={"client_id": "load_test_client", "client_secret": "secret"},
            name="/auth/token"  # Group name for statistics
        )
        if response.status_code == 200:
            token = response.json()["access_token"]
            self.client.headers.update({"Authorization": f"Bearer {token}"})
        else:
            self.environment.runner.quit()

    @task(3)  # Weight 3 — this task runs 3x more often than weight-1 tasks
    def get_users_list(self):
        """High-frequency operation: list users."""
        with self.client.get(
            "/users",
            params={"page": 1, "per_page": 20},
            name="/users [list]",  # Group multiple parameterized calls under one name
            catch_response=True
        ) as response:
            if response.status_code == 200:
                response.success()
            elif response.status_code == 429:
                response.failure("Rate limited")
            else:
                response.failure(f"Unexpected {response.status_code}")

    @task(1)
    def get_user_by_id(self):
        """Lower frequency: get specific user."""
        user_id = 1  # Use a fixed ID or pull from a shared pool
        self.client.get(f"/users/{user_id}", name="/users/[id]")

    @task(1)
    def create_user(self):
        """Write operation — lowest weight in read-heavy scenarios."""
        import uuid
        self.client.post(
            "/users",
            json={
                "name": f"LoadTest User {uuid.uuid4().hex[:6]}",
                "email": f"lt-{uuid.uuid4().hex[:8]}@loadtest.com"
            },
            name="/users [create]"
        )


# Run with:
# locust -f locustfile.py --headless -u 100 -r 10 --run-time 60s --host https://api.example.com
# -u 100: 100 concurrent users
# -r 10:  spawn 10 users per second
# --run-time 60s: run for 60 seconds
```

### Key Performance Metrics

```
Response time percentiles:
  p50 (median): 50% of requests are faster than this
  p95: 95% of requests faster — what most users experience
  p99: 99% faster — catches worst-case outliers

Target thresholds (typical):
  p95 < 500ms    (web API response)
  p99 < 2000ms
  Error rate < 1%
  Throughput > X RPS (requests per second)
```

```python
# Locust with custom statistics assertions
@events.quitting.add_listener
def assert_performance(environment, **kwargs):
    """Fail the load test if performance thresholds are breached."""
    stats = environment.stats.total

    if stats.fail_ratio > 0.01:  # > 1% error rate
        environment.process_exit_code = 1
        print(f"FAIL: Error rate {stats.fail_ratio:.1%} > 1%")

    if stats.get_response_time_percentile(0.95) > 500:  # p95 > 500ms
        environment.process_exit_code = 1
        print(f"FAIL: p95 latency {stats.get_response_time_percentile(0.95)}ms > 500ms")
```

---

## OWASP API Security Top 10

These are the most critical security risks for APIs. Know them for interviews.

### API1: Broken Object Level Authorization (BOLA/IDOR)
Accessing another user's resources by guessing/incrementing IDs.

```python
def test_user_cannot_access_other_users_data(auth_headers_user_a, auth_headers_user_b):
    """BOLA test: User A cannot read User B's private data."""
    # Get User B's ID (from their own response)
    user_b_id = get_user_b_id()

    # User A tries to access User B's private profile
    response = requests.get(
        f"https://api.example.com/users/{user_b_id}/private-profile",
        headers=auth_headers_user_a
    )
    assert response.status_code in (403, 404)  # Must not be 200

def test_incremental_id_access_denied(auth_headers):
    """Test that sequential resource IDs are not accessible across users."""
    # Get current user's ID
    my_id = requests.get("/users/me", headers=auth_headers).json()["id"]

    # Try adjacent IDs (IDOR attack simulation)
    for test_id in [my_id - 1, my_id + 1, my_id - 100]:
        if test_id <= 0:
            continue
        response = requests.get(
            f"https://api.example.com/users/{test_id}/private",
            headers=auth_headers
        )
        assert response.status_code in (403, 404), \
            f"User data for ID {test_id} should not be accessible"
```

### API2: Broken Authentication
```python
def test_no_brute_force_protection():
    """Verify account lockout or rate limiting after failed logins."""
    for i in range(10):
        response = requests.post("/auth/login",
                                json={"email": "admin@example.com", "password": f"wrong{i}"})

    # After N failed attempts, should return 429 or lock account
    assert response.status_code in (429, 423), \
        "API should rate-limit or lock after repeated failed logins"

def test_weak_password_rejected():
    response = requests.post("/users",
                            json={"email": "test@test.com", "password": "123"})
    assert response.status_code in (400, 422)
```

### API3: Broken Object Property Level Authorization (Mass Assignment)
```python
def test_cannot_set_privileged_fields_via_api(auth_headers_user):
    """Users should not be able to set admin=true via mass assignment."""
    response = requests.patch(
        "/users/me",
        json={
            "name": "Updated Name",
            "is_admin": True,           # Should be ignored or rejected
            "role": "admin",            # Should be ignored or rejected
            "balance": 999999           # Should be ignored or rejected
        },
        headers=auth_headers_user
    )
    # Either 200 with the privileged fields unchanged, or 422
    if response.status_code == 200:
        user = response.json()
        assert user.get("is_admin") is not True
        assert user.get("role") != "admin"
```

### API4: Unrestricted Resource Consumption (DoS / Rate Limiting)
```python
def test_rate_limiting_enforced():
    """Verify rate limiting is applied to prevent abuse."""
    responses = []
    for _ in range(150):  # Well above typical rate limit
        responses.append(requests.get("/api/data", headers=auth_headers))

    assert any(r.status_code == 429 for r in responses), \
        "Rate limiting must be applied"

    rate_limited = [r for r in responses if r.status_code == 429]
    assert "Retry-After" in rate_limited[0].headers, \
        "429 response must include Retry-After"
```

### API5: Broken Function Level Authorization
```python
def test_non_admin_cannot_access_admin_endpoints(auth_headers_user):
    """Verify user cannot access admin-only operations."""
    admin_endpoints = [
        ("GET", "/admin/users"),
        ("DELETE", "/admin/users/1"),
        ("POST", "/admin/config"),
    ]
    for method, path in admin_endpoints:
        response = requests.request(method, f"https://api.example.com{path}",
                                  headers=auth_headers_user)
        assert response.status_code in (403, 404), \
            f"User should not access {method} {path}"
```

### API8: Security Misconfiguration
```python
def test_no_sensitive_data_in_response_headers(auth_headers):
    """Check for server information disclosure."""
    response = requests.get("/api/data", headers=auth_headers)

    # Should not expose server version
    server = response.headers.get("Server", "")
    assert "Apache/" not in server
    assert "nginx/" not in server

def test_no_stack_trace_in_error_response():
    """Internal errors should not expose stack traces."""
    # Send malformed request to trigger an error
    response = requests.post("/users", data="not valid json",
                            headers={"Content-Type": "application/json"})
    error_text = response.text.lower()
    assert "traceback" not in error_text
    assert "exception" not in error_text
    assert "at line" not in error_text

def test_https_enforced():
    """HTTP requests should redirect to HTTPS."""
    response = requests.get("http://api.example.com/users", allow_redirects=False)
    assert response.status_code in (301, 302, 307, 308)
    assert response.headers["Location"].startswith("https://")
```

### Injection Testing
```python
INJECTION_PAYLOADS = [
    "'; DROP TABLE users; --",      # SQL injection
    "1' OR '1'='1",                 # SQL boolean injection
    "<script>alert('xss')</script>",  # XSS
    "../../../../etc/passwd",       # Path traversal
    "${7*7}",                       # Template injection (Jinja2/etc.)
    "{{7*7}}",                      # Template injection (Twig/Handlebars)
]

@pytest.mark.parametrize("payload", INJECTION_PAYLOADS)
def test_injection_payloads_rejected_or_sanitized(payload, auth_headers):
    """API should not execute injected code or expose system info."""
    response = requests.post(
        "/users/search",
        json={"query": payload},
        headers=auth_headers
    )
    # Should not return 500 (which might indicate the injection executed)
    assert response.status_code != 500, \
        f"Injection payload '{payload}' caused a 500 error"

    # Response should not contain the raw payload (if it does, it might be reflected XSS)
    if response.status_code == 200:
        assert payload not in response.text or "sanitized" in response.text.lower()
```

---

## Gotchas & Common Mistakes

| Mistake | Impact | Fix |
|---------|--------|-----|
| Load testing with production data | Privacy/legal issues; corrupts prod data | Use dedicated load test environment |
| Not warming up before measuring | First requests have cold cache — misleading p50 | Add ramp-up period (`-r` in Locust) |
| Testing only unauthorized access | Misses BOLA/IDOR within same user tier | Test cross-user access with two accounts |
| Injection testing only with GET params | POST body injection missed | Test all input vectors (body, headers, path params) |
| Using admin account for all tests | Never catches authz bugs | Test with appropriately privileged accounts |

---

## Interview Questions on This Topic

**Q1: What is the difference between load testing and stress testing?**  
A: Load testing verifies that an API performs acceptably at expected/peak traffic levels — it validates that p95 response time and error rate are within thresholds under realistic load. Stress testing increases load beyond expected levels to find the breaking point — where does the system fail, and does it fail gracefully? Load testing answers "can we handle today's traffic?" Stress testing answers "what's our capacity ceiling?"

**Q2: What is BOLA and how do you test for it?**  
A: BOLA (Broken Object Level Authorization), also called IDOR (Insecure Direct Object Reference), is when a user can access another user's resources by guessing/manipulating an ID. Test with two user accounts: User A tries to access User B's private resources using User B's ID. The API should return 403 or 404. Also test sequential ID access: if my ID is 100, can I access 99 and 101?

**Q3: How would you test for SQL injection in an API?**  
A: Send SQL injection payloads in all user-controlled inputs: query parameters, JSON body fields, path parameters, headers. Payloads include: `' OR '1'='1`, `'; DROP TABLE users; --`, `1; SELECT * FROM users`. The API should return 400/422 (rejected input) or return the expected empty result — never 500 (which could indicate the injection executed), never expose database error messages, and never return more data than expected.

**Q4: How do you integrate performance testing into CI/CD?**  
A: Run a lightweight smoke performance test on every merge to main (20 users, 30 seconds). Run full load tests on a weekly schedule or before major releases. Set failure thresholds (p95 < 500ms, error rate < 1%) and fail the CI step if exceeded. Store results over time in a dashboard to detect gradual performance regressions.
