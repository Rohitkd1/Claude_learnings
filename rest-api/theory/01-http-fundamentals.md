# 01 — HTTP Fundamentals

## What Interviewers Ask

- "What is the difference between a safe and an idempotent HTTP method?"
- "Which HTTP methods are idempotent? Why does it matter for testing?"
- "When would you use PUT vs PATCH?"
- "What does a 422 status code mean vs 400?"

---

## HTTP Methods: Safety and Idempotency

These are the two most important concepts for API testing interviews.

### Safe
A method is **safe** if it does not modify server state. The client can call it as many times as it wants without side effects.

### Idempotent
A method is **idempotent** if calling it multiple times produces the same result as calling it once. The first call may change state; subsequent identical calls leave state unchanged.

| Method  | Safe? | Idempotent? | Body Allowed? | Use Case |
|---------|-------|-------------|--------------|---------|
| GET     | ✅ Yes | ✅ Yes      | No (technically) | Read resource |
| HEAD    | ✅ Yes | ✅ Yes      | No           | Check if resource exists |
| OPTIONS | ✅ Yes | ✅ Yes      | No           | CORS preflight, capability check |
| DELETE  | ❌ No  | ✅ Yes      | Optional     | Delete resource (2nd call returns 404, state is same: deleted) |
| PUT     | ❌ No  | ✅ Yes      | Yes          | Replace entire resource |
| PATCH   | ❌ No  | ❌ No*     | Yes          | Partial update (usually not idempotent) |
| POST    | ❌ No  | ❌ No      | Yes          | Create resource, trigger action |

*PATCH can be made idempotent (e.g., `PATCH /users/1 {status: "active"}` called twice has same result) but is not guaranteed to be.

### Why idempotency matters for testing
- **Retry logic:** Only retry idempotent methods automatically. Auto-retrying a POST could create duplicate records.
- **Test setup:** GET tests can be run multiple times; POST tests may need cleanup.
- **Fault tolerance:** Clients can safely retry GET/PUT/DELETE on network errors.

---

## HTTP Status Codes — The Complete Picture

### 2xx — Success

| Code | Name | When to use |
|------|------|-------------|
| 200 | OK | General success for GET, PUT, PATCH, DELETE with body |
| 201 | Created | Resource successfully created (POST). Include `Location` header. |
| 202 | Accepted | Request queued for async processing (eventual consistency) |
| 204 | No Content | Success but no body (DELETE, PUT when no response needed) |
| 206 | Partial Content | Paginated or range response |

### 3xx — Redirection

| Code | Name | When to use |
|------|------|-------------|
| 301 | Moved Permanently | URL changed permanently; update bookmarks |
| 302 | Found | Temporary redirect |
| 304 | Not Modified | Conditional GET; cached version is still valid |

### 4xx — Client Errors (test these heavily)

| Code | Name | When to use |
|------|------|-------------|
| 400 | Bad Request | Invalid syntax, malformed JSON, missing required field |
| 401 | Unauthorized | Missing or invalid authentication credentials |
| 403 | Forbidden | Valid auth, but insufficient permissions |
| 404 | Not Found | Resource doesn't exist |
| 405 | Method Not Allowed | Endpoint exists, but method not supported |
| 408 | Request Timeout | Client took too long to send |
| 409 | Conflict | State conflict (duplicate create, version mismatch) |
| 410 | Gone | Resource existed but was permanently deleted |
| 422 | Unprocessable Entity | Syntactically valid but semantically wrong (field value fails business rule) |
| 429 | Too Many Requests | Rate limit exceeded. Include `Retry-After` header. |

**Key distinctions:**
- **400 vs 422:** 400 = malformed request syntax (missing bracket, wrong content-type). 422 = valid JSON but business rule violation (email already taken, date in past).
- **401 vs 403:** 401 = "I don't know who you are." 403 = "I know who you are, but no."
- **404 vs 410:** 404 = doesn't exist (maybe never did). 410 = existed but was deleted.

### 5xx — Server Errors

| Code | Name | When to use |
|------|------|-------------|
| 500 | Internal Server Error | Unhandled exception on server |
| 502 | Bad Gateway | Upstream service returned invalid response |
| 503 | Service Unavailable | Server overloaded or in maintenance |
| 504 | Gateway Timeout | Upstream service timed out |

---

## Testing HTTP Methods Systematically

```python
import requests

BASE_URL = "https://api.example.com"

def test_get_returns_200():
    response = requests.get(f"{BASE_URL}/users/1")
    assert response.status_code == 200
    assert response.headers["Content-Type"] == "application/json"

def test_post_creates_resource_and_returns_201():
    response = requests.post(f"{BASE_URL}/users", json={"name": "Alice", "email": "alice@test.com"})
    assert response.status_code == 201
    assert "Location" in response.headers  # RFC 7231 requirement
    assert response.json()["id"]            # ID was assigned

def test_put_is_idempotent():
    payload = {"name": "Alice", "email": "alice@test.com", "status": "active"}
    # PUT same payload twice
    r1 = requests.put(f"{BASE_URL}/users/1", json=payload)
    r2 = requests.put(f"{BASE_URL}/users/1", json=payload)
    # Both should succeed and result in same state
    assert r1.status_code == r2.status_code
    assert r1.json() == r2.json()

def test_delete_idempotency():
    # First DELETE returns 204
    r1 = requests.delete(f"{BASE_URL}/users/999")
    assert r1.status_code == 204
    # Second DELETE returns 404 (already gone) — still idempotent because state is same
    r2 = requests.delete(f"{BASE_URL}/users/999")
    assert r2.status_code == 404

def test_method_not_allowed():
    # Can't DELETE on collection endpoint
    response = requests.delete(f"{BASE_URL}/users")
    assert response.status_code == 405
    assert "Allow" in response.headers  # RFC requires listing allowed methods
```

---

## HTTP Request Anatomy

```
POST /api/v2/users HTTP/1.1         ← Request line: method + path + version
Host: api.example.com               ← Required header (tells server the target)
Content-Type: application/json      ← Body format
Authorization: Bearer eyJ...        ← Authentication
Accept: application/json            ← Desired response format
X-Correlation-ID: abc-123           ← Request tracing

{                                   ← Body
    "name": "Alice",
    "email": "alice@example.com"
}
```

## HTTP Response Anatomy

```
HTTP/1.1 201 Created                ← Status line: version + code + reason
Content-Type: application/json      ← Body format
Location: /api/v2/users/456        ← Where the new resource lives
X-RateLimit-Remaining: 99          ← Rate limit info
Retry-After: 60                    ← Used with 429 responses

{                                   ← Body
    "id": 456,
    "name": "Alice",
    "email": "alice@example.com",
    "created_at": "2024-01-15T10:30:00Z"
}
```

---

## Stateless Requirement

HTTP is stateless — each request must contain all information needed to process it. The server does not store client state between requests.

This means:
- Authentication must be on EVERY request (no "we're already logged in")
- Pagination parameters must be in the request
- Server cannot assume knowledge of previous requests

```python
# WRONG assumption — stateful thinking
session_id = login()           # Establishes state on server
get_user_data()                # Relies on server remembering session_id → WRONG for pure REST

# CORRECT — stateless
auth_token = login()["token"]
get_user_data(headers={"Authorization": f"Bearer {auth_token}"})  # Auth on every request
```

---

## Gotchas & Common Mistakes

| Mistake | Impact | Fix |
|---------|--------|-----|
| Using 200 for all successes | API consumers can't distinguish created vs updated | Use 201 for creation, 200/204 for update/delete |
| Returning 200 with `{"status": "error"}` in body | Forces clients to parse body to detect errors | Use proper status codes |
| Returning 500 for client errors | Hides root cause | Use 400/422 for client-caused errors |
| Not including `Location` header on 201 | Clients don't know where the resource is | Add `Location: /resources/{id}` |
| Using DELETE for soft delete and returning 200 | Inconsistent with HTTP semantics | 204 for delete; use PATCH to change `status` for soft delete |

---

## Interview Questions on This Topic

**Q1: What is the difference between safe and idempotent HTTP methods?**  
A: A safe method doesn't modify server state (GET, HEAD). An idempotent method can be called multiple times with the same result — the server state after the 2nd call is the same as after the 1st (GET, PUT, DELETE). POST is neither safe nor idempotent. This matters for retry logic: never auto-retry non-idempotent methods like POST.

**Q2: When would you use 422 vs 400?**  
A: 400 (Bad Request) is for malformed requests — invalid JSON syntax, wrong Content-Type, missing required header. 422 (Unprocessable Entity) is for requests that are syntactically valid but semantically invalid — the JSON is parseable but a field value violates a business rule (e.g., `"age": -5`, or an email address that's already registered). The distinction helps clients understand whether to fix their request format (400) or their data (422).

**Q3: What's the difference between 401 and 403?**  
A: 401 means authentication is missing or invalid — "I don't know who you are; please send credentials." 403 means the user is authenticated but doesn't have permission — "I know who you are, but you're not allowed to do this." A common bug is returning 403 when you should return 401 (missing token), which confuses clients about whether to retry with auth.

**Q4: Why is PUT considered idempotent but PATCH is not?**  
A: PUT replaces the entire resource. Sending the same PUT payload twice results in the same state. PATCH modifies part of a resource — if the operation is "increment counter by 1", calling it twice increments by 2. Some PATCH operations are idempotent (e.g., `set status to active`) but the method itself carries no idempotency guarantee.
