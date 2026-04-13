# 04 — REST Principles & HATEOAS

## What Interviewers Ask

- "What are the 6 REST constraints?"
- "What is HATEOAS and does any real API actually implement it?"
- "What's the difference between REST and RESTful?"
- "What is the Richardson Maturity Model?"

---

## What is REST?

REST (Representational State Transfer) is an **architectural style** defined by Roy Fielding in his 2000 PhD dissertation. It's not a protocol, standard, or specification — it's a set of constraints.

An API is **RESTful** if it adheres to the REST architectural style.  
Most APIs called "REST APIs" are actually **REST-ish** — they use HTTP correctly but don't implement all constraints.

---

## The 6 REST Constraints

### 1. Client-Server Separation
Clients and servers evolve independently. The UI doesn't care how the server stores data; the server doesn't care what UI technology the client uses.

```
Client (React SPA) ←── HTTP ──→ Server (Django/Node)
                  Don't know each other's internals
```

### 2. Statelessness
Each request contains all information needed to process it. The server stores no client session state between requests.

```python
# STATEFUL (NOT REST) — server tracks session
login()  # Server creates session
get_data()  # Server uses stored session

# STATELESS (REST) — every request is complete
get_data(headers={"Authorization": "Bearer <token>"})  # Auth on every request
```

### 3. Cacheability
Responses must declare whether they are cacheable. Cacheable responses can be reused, reducing load.

```
Cache-Control: max-age=3600  → cacheable for 1 hour
Cache-Control: no-store       → never cache (sensitive data)
ETag: "abc123"               → cache by version hash
```

### 4. Uniform Interface
The most important constraint. Four sub-constraints:
- **Resource identification:** Resources identified by URI (`/users/123`)
- **Manipulation through representations:** Clients work with representations (JSON/XML), not the resource itself
- **Self-descriptive messages:** Each message includes enough info to describe how to process it (Content-Type, methods)
- **HATEOAS:** (see below)

### 5. Layered System
Clients don't know if they're connected to the actual server or an intermediary (CDN, proxy, load balancer, API gateway). Each layer only sees the adjacent layer.

### 6. Code on Demand (Optional)
Server can send executable code to the client (JavaScript). The only optional constraint.

---

## HATEOAS

**Hypermedia As The Engine Of Application State** — the most misunderstood REST constraint.

HATEOAS means the client navigates the API by following hypermedia links in responses, not by constructing URLs from documentation.

```json
// HATEOAS response: the server tells the client what it can do next
{
  "id": 123,
  "status": "pending",
  "amount": 50.00,
  "_links": {
    "self": { "href": "/orders/123" },
    "confirm": { "href": "/orders/123/confirm", "method": "POST" },
    "cancel": { "href": "/orders/123/cancel", "method": "POST" }
  }
}
```

The client doesn't need to know the URL for "confirm order" — the server provides it. If the server changes the URL, clients automatically adapt.

**Reality check:** Very few production APIs implement HATEOAS. It significantly increases response size and complexity. Know it for interviews; don't expect to see it in practice unless working with HAL, JSON:API, or Siren formats.

---

## Richardson Maturity Model (RMM)

A way to grade how RESTful an API is.

```
Level 0 — The Swamp of POX
  Single URI, single HTTP method (usually POST)
  POST /api {"action": "getUser", "id": 123}
  POST /api {"action": "createUser", "name": "Alice"}

Level 1 — Resources
  Multiple URIs, still single HTTP method
  POST /users
  POST /users/123

Level 2 — HTTP Verbs (what most "REST APIs" achieve)
  Multiple URIs, correct HTTP methods, proper status codes
  GET /users/123        → 200 with user
  POST /users           → 201 with new user
  DELETE /users/123     → 204

Level 3 — Hypermedia Controls (true REST)
  Level 2 + HATEOAS links
  Responses contain links to next possible actions
```

Most commercial APIs are at Level 2. True REST (Level 3) is rare.

---

## REST URL Design Best Practices

```
# Collections (plural nouns)
GET  /users          → list all users
POST /users          → create a user

# Individual resources
GET    /users/{id}   → get specific user
PUT    /users/{id}   → replace user
PATCH  /users/{id}   → partial update
DELETE /users/{id}   → delete user

# Nested resources (relationships)
GET  /users/{id}/orders        → orders for a specific user
POST /users/{id}/orders        → create order for user
GET  /users/{id}/orders/{oid}  → specific order of a specific user

# Actions (when HTTP verbs don't fit)
POST /users/{id}/activate      → activate user
POST /orders/{id}/cancel       → cancel order
POST /payments/{id}/refund     → refund payment

# Avoid verbs in URLs
WRONG: GET /getUsers, POST /createUser
RIGHT: GET /users,    POST /users

# Versioning
/api/v1/users    → version in URL (most common)
/api/users       → version in Accept header: Accept: application/vnd.api+json;version=1
```

---

## Testing REST Principles

```python
def test_api_is_stateless():
    """Verify that each request is independent — no session dependency."""
    base_url = "https://api.example.com"
    auth = {"Authorization": "Bearer token"}

    # Request 1
    r1 = requests.get(f"{base_url}/users/1", headers=auth)
    assert r1.status_code == 200

    # Clear all local state — use a fresh session
    fresh_session = requests.Session()
    fresh_session.headers.update(auth)

    # Request 2 with fresh session — should work identically
    r2 = fresh_session.get(f"{base_url}/users/1")
    assert r2.status_code == 200
    assert r1.json() == r2.json()

def test_uniform_interface_resource_identification():
    """Verify resources are identified by URI."""
    response = requests.get("https://api.example.com/users/123")
    # Resource is identified by /users/123, not by body or query parameter
    assert response.status_code in (200, 404)
    # Not: POST /api {"resource": "user", "id": 123}

def test_cacheability_headers():
    """Verify appropriate caching headers are set."""
    response = requests.get("https://api.example.com/products/1")
    cache_control = response.headers.get("Cache-Control", "")
    # Public data should be cacheable
    assert cache_control, "Products should have Cache-Control header"

def test_hateoas_links_present():
    """If API claims HATEOAS, verify links are present."""
    response = requests.get("https://api.example.com/orders/123",
                           headers={"Accept": "application/hal+json"})
    data = response.json()
    # HAL format uses _links
    assert "_links" in data, "HAL+JSON response should include _links"
    assert "self" in data["_links"], "_links.self should always be present"
```

---

## Gotchas & Common Mistakes

| Mistake | Impact | Fix |
|---------|--------|-----|
| Using POST for every operation | Not RESTful, hard to cache/retry | Use GET (read), PUT/PATCH (update), DELETE (delete) |
| Verbs in URLs (getUser, createOrder) | Not REST — should use nouns | `/users`, `/orders` with HTTP verb |
| Returning 200 for everything | Clients can't tell success from failure | Use proper 2xx/4xx/5xx codes |
| Singular resource names | Inconsistent, harder to reason about | Use plurals consistently: `/users`, `/orders` |
| No versioning strategy | Breaking changes break clients | Plan versioning from day 1: `/api/v1/` |

---

## Interview Questions on This Topic

**Q1: What are the 6 REST constraints?**  
A: Client-server separation, Statelessness, Cacheability, Uniform Interface (with HATEOAS as a sub-constraint), Layered System, and Code on Demand (optional). The Uniform Interface is the most important and the one that makes REST distinctive from other distributed system styles.

**Q2: What is the Richardson Maturity Model?**  
A: A way to grade REST API maturity. Level 0: single endpoint, single method (SOAP-like). Level 1: multiple resource URLs. Level 2: multiple URLs + correct HTTP methods + proper status codes (what most "REST APIs" achieve). Level 3: Level 2 + HATEOAS (links to possible next actions in the response). True REST requires Level 3, but most practical APIs stop at Level 2.

**Q3: What is HATEOAS and why is it rarely implemented?**  
A: Hypermedia as the Engine of Application State — responses include links to related resources and available actions, so clients navigate by following links rather than constructing URLs. It makes APIs self-describing and allows server-side URL changes without breaking clients. It's rarely implemented because it significantly increases payload size, requires client-side link parsing, and the tooling/frameworks are less mature. Teams typically prefer API documentation (OpenAPI/Swagger) instead.

**Q4: Can you have a RESTful API without HATEOAS?**  
A: Technically, no — HATEOAS is part of the Uniform Interface constraint, which is fundamental to REST. In practice, the industry calls Level 2 (correct HTTP verbs + status codes) "REST" and rarely implements Level 3 (HATEOAS). It's more accurate to say most APIs are HTTP APIs or REST-ish rather than truly RESTful. In interviews, acknowledge this nuance.
