# 07 — API Test Design

## What Interviewers Ask

- "How do you design a test suite for a new API endpoint?"
- "What categories of tests should you write for a REST API?"
- "How do you apply boundary value analysis to API testing?"
- "Walk me through how you'd test a user creation endpoint."

---

## Test Categories for APIs

### 1. Functional Tests (Happy Path)
Basic verification that the endpoint works as designed.

```python
def test_create_user_returns_201():
def test_get_user_by_id_returns_200():
def test_update_user_name():
def test_delete_user_removes_resource():
```

### 2. Negative Tests (Error Handling)
Verify that the API handles bad inputs gracefully.

```python
def test_create_user_missing_required_fields_returns_400():
def test_get_nonexistent_user_returns_404():
def test_create_duplicate_email_returns_409():
def test_invalid_json_body_returns_400():
```

### 3. Boundary Tests (Edge Cases)
Test at and around the boundaries of valid inputs.

```python
def test_create_user_with_minimum_name_length():    # 1 character
def test_create_user_with_maximum_name_length():    # 255 characters
def test_create_user_with_name_at_limit_plus_1():  # 256 characters → 400
def test_pagination_at_zero_offset():
def test_pagination_at_last_page():
def test_pagination_beyond_last_page():
```

### 4. Authorization Tests (Security Layer)
Verify that access control is enforced correctly.

```python
def test_unauthenticated_request_returns_401():
def test_user_cannot_delete_other_users_resources():
def test_admin_can_access_all_resources():
def test_read_only_token_cannot_create():
```

### 5. Contract Tests
Verify the response structure matches the documented API contract.

```python
def test_user_response_matches_schema():     # jsonschema validation
def test_error_response_has_required_fields():  # error schema
def test_pagination_response_has_meta_block():
```

### 6. State Transition Tests
Verify state machine rules are enforced.

```python
def test_cannot_activate_already_active_user():
def test_cannot_delete_user_with_active_orders():
def test_order_flow_pending_to_confirmed_to_shipped():
```

### 7. Idempotency Tests
Verify idempotent methods behave correctly when called multiple times.

```python
def test_put_user_is_idempotent():     # same result on 2nd PUT
def test_delete_user_idempotency():    # 2nd DELETE returns 404, not 500
```

---

## Test Design: Creating a User Endpoint

Let's apply systematic test design to `POST /users`:

```
POST /users
Body: {"name": string, "email": string, "role": "admin"|"user"|"viewer"}
Returns: 201 with created user object
```

### Equivalence Partitions

```python
# Valid partitions (should return 201)
VALID_CASES = [
    {"name": "Alice", "email": "alice@test.com", "role": "user"},     # Standard user
    {"name": "Bob", "email": "bob@test.com", "role": "admin"},        # Admin role
    {"name": "C", "email": "c@t.co", "role": "viewer"},              # Minimum valid name
    {"name": "A" * 255, "email": "long@test.com", "role": "user"},   # Max name length
]

# Invalid partitions (should return 400 or 422)
INVALID_CASES = [
    ({}, 400),                                           # Empty body
    ({"name": "Alice"}, 400),                           # Missing email
    ({"email": "alice@test.com"}, 400),                 # Missing name
    ({"name": "", "email": "alice@test.com"}, 422),     # Empty name
    ({"name": "Alice", "email": "not-email"}, 422),     # Invalid email format
    ({"name": "Alice", "email": "alice@test.com", "role": "superadmin"}, 422),  # Invalid enum
]
```

```python
import pytest
import requests

BASE_URL = "https://api.example.com"

@pytest.mark.parametrize("payload", VALID_CASES)
def test_create_user_valid_inputs(payload, auth_headers, api_cleanup):
    response = requests.post(f"{BASE_URL}/users", json=payload, headers=auth_headers)
    
    assert response.status_code == 201
    body = response.json()
    
    # Structure assertions
    assert "id" in body
    assert isinstance(body["id"], int)
    
    # Value assertions
    assert body["name"] == payload["name"]
    assert body["email"] == payload["email"]
    assert body["role"] == payload.get("role", "user")
    
    # Side effect: resource is findable
    get_response = requests.get(f"{BASE_URL}/users/{body['id']}", headers=auth_headers)
    assert get_response.status_code == 200

@pytest.mark.parametrize("payload, expected_status", INVALID_CASES)
def test_create_user_invalid_inputs(payload, expected_status, auth_headers):
    response = requests.post(f"{BASE_URL}/users", json=payload, headers=auth_headers)
    
    assert response.status_code == expected_status
    
    # Error responses should have consistent structure
    error = response.json()
    assert "error" in error or "message" in error or "errors" in error
```

---

## Boundary Value Analysis

For string fields:
```python
# Name field: minLength=1, maxLength=255
@pytest.mark.parametrize("name,expected_status", [
    ("",        422),   # Below minimum
    ("A",       201),   # At minimum
    ("A" * 254, 201),   # One below maximum
    ("A" * 255, 201),   # At maximum
    ("A" * 256, 422),   # Above maximum
])
def test_user_name_boundaries(name, expected_status, auth_headers):
    response = requests.post(f"{BASE_URL}/users",
                            json={"name": name, "email": "test@test.com"},
                            headers=auth_headers)
    assert response.status_code == expected_status

# Numeric field: age: minimum=0, maximum=150
@pytest.mark.parametrize("age,expected_status", [
    (-1,  422),  # Below minimum
    (0,   201),  # At minimum
    (75,  201),  # Middle (valid)
    (150, 201),  # At maximum
    (151, 422),  # Above maximum
])
def test_user_age_boundaries(age, expected_status, auth_headers):
    response = requests.post(f"{BASE_URL}/users",
                            json={"name": "Test", "email": "t@t.com", "age": age},
                            headers=auth_headers)
    assert response.status_code == expected_status
```

---

## Pagination Test Design

```python
BASE_URL = "https://api.example.com"

def test_pagination_first_page(auth_headers):
    response = requests.get(f"{BASE_URL}/users", params={"page": 1, "per_page": 5},
                           headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    
    assert len(data["data"]) <= 5
    assert data["meta"]["page"] == 1
    assert "total" in data["meta"]
    assert data["meta"]["prev"] is None  # No previous page on first page

def test_pagination_last_page(auth_headers):
    # Get total count first
    r = requests.get(f"{BASE_URL}/users", params={"page": 1, "per_page": 100},
                    headers=auth_headers)
    total = r.json()["meta"]["total"]
    last_page = (total + 9) // 10  # Ceiling division for 10 per page
    
    response = requests.get(f"{BASE_URL}/users",
                           params={"page": last_page, "per_page": 10},
                           headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["meta"]["next"] is None  # No next on last page

def test_pagination_beyond_last_page(auth_headers):
    response = requests.get(f"{BASE_URL}/users",
                           params={"page": 999999, "per_page": 10},
                           headers=auth_headers)
    # Options: 200 with empty data, or 404 — depends on API design
    assert response.status_code in (200, 404)
    if response.status_code == 200:
        assert response.json()["data"] == []

@pytest.mark.parametrize("per_page", [-1, 0, 101, 1000])
def test_invalid_per_page_values(per_page, auth_headers):
    response = requests.get(f"{BASE_URL}/users",
                           params={"per_page": per_page},
                           headers=auth_headers)
    assert response.status_code in (400, 422)
```

---

## Error Response Contract

```python
ERROR_SCHEMA = {
    "type": "object",
    "required": ["error"],
    "properties": {
        "error": {
            "type": "object",
            "required": ["code", "message"],
            "properties": {
                "code": {"type": "string"},       # Machine-readable code
                "message": {"type": "string"},    # Human-readable message
                "details": {                      # Optional field-level errors
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": ["field", "message"],
                        "properties": {
                            "field": {"type": "string"},
                            "message": {"type": "string"}
                        }
                    }
                }
            }
        }
    }
}

def test_validation_error_response_structure(auth_headers):
    """All validation errors should follow the same error structure."""
    response = requests.post(f"{BASE_URL}/users",
                            json={"name": "", "email": "invalid"},
                            headers=auth_headers)
    assert response.status_code == 422
    
    from jsonschema import validate
    validate(instance=response.json(), schema=ERROR_SCHEMA)
    
    # Check field-level errors
    errors = response.json()["error"].get("details", [])
    error_fields = [e["field"] for e in errors]
    assert "name" in error_fields
    assert "email" in error_fields
```

---

## CRUD Lifecycle Test

```python
def test_full_user_lifecycle(auth_headers):
    """
    Test the complete CRUD lifecycle for a user resource.

    This is one coherent scenario, not four independent tests.
    Use this pattern for integration tests that verify state transitions.
    """
    # CREATE
    create_response = requests.post(
        f"{BASE_URL}/users",
        json={"name": "Lifecycle User", "email": f"lifecycle-{uuid.uuid4().hex[:6]}@test.com"},
        headers=auth_headers
    )
    assert create_response.status_code == 201
    user_id = create_response.json()["id"]

    # READ
    get_response = requests.get(f"{BASE_URL}/users/{user_id}", headers=auth_headers)
    assert get_response.status_code == 200
    assert get_response.json()["name"] == "Lifecycle User"

    # UPDATE
    update_response = requests.patch(
        f"{BASE_URL}/users/{user_id}",
        json={"name": "Updated Name"},
        headers=auth_headers
    )
    assert update_response.status_code == 200
    assert update_response.json()["name"] == "Updated Name"

    # Verify update persisted
    verify_response = requests.get(f"{BASE_URL}/users/{user_id}", headers=auth_headers)
    assert verify_response.json()["name"] == "Updated Name"

    # DELETE
    delete_response = requests.delete(f"{BASE_URL}/users/{user_id}", headers=auth_headers)
    assert delete_response.status_code == 204

    # Verify deletion
    not_found_response = requests.get(f"{BASE_URL}/users/{user_id}", headers=auth_headers)
    assert not_found_response.status_code == 404
```

---

## Gotchas & Common Mistakes

| Mistake | Impact | Fix |
|---------|--------|-----|
| Testing only happy path | Bug-hiding | Always write negative tests |
| Asserting exact error messages | Tests break on message wording changes | Assert on error code or field name, not message text |
| Not cleaning up created resources | Test pollution; later tests see stale data | Use pytest fixtures with teardown to delete created resources |
| Hardcoded IDs in tests | Tests fail when database is reset | Create resources in test; use returned IDs |
| No boundary tests | Off-by-one bugs missed | Test N-1, N, N+1 for every limit |

---

## Interview Questions on This Topic

**Q1: How do you design a test suite for a new `POST /orders` endpoint?**  
A: Start with happy path (valid order, correct items, valid user). Then negative: missing required fields, invalid item IDs, item out of stock, user has no credit card. Boundary tests: order with 1 item, max items, quantity at max. Authorization: unauthenticated (401), wrong user's address (403). State tests: can't order if account is suspended. Contract: schema validation on both success (201) and error (400/422) responses. Idempotency check if there's an idempotency key header.

**Q2: What is equivalence partitioning and how do you apply it to API testing?**  
A: Equivalence partitioning groups inputs into classes that should produce the same behavior. For a `status` field that accepts `["active", "inactive", "pending"]`: three valid partitions (one value from each), one invalid partition (e.g., `"banned"`). Test one representative from each partition instead of testing every possible string. Combined with boundary value analysis (test exact limits), this gives good coverage with minimal tests.

**Q3: How do you test that an API correctly enforces authorization?**  
A: Four key scenarios: (1) No auth → 401. (2) Valid auth + correct permission → 200. (3) Valid auth + wrong role → 403. (4) Valid auth + correct role + wrong resource (e.g., accessing another user's data) → 403. Also test: expired tokens (401), tokens with insufficient scope (403), cross-tenant access (403 or 404 depending on API design — 404 reveals less info).
