"""
Demonstrates: Core requests library operations for REST API testing.

Topics covered:
- GET, POST, PUT, PATCH, DELETE
- Full response inspection (status, headers, body, timing)
- raise_for_status() pattern
- Sending different body types (JSON, form data)
- Query parameters

Expected behavior:
- All examples use httpbin.org (a public HTTP testing service)
- Expected outputs shown in comments
"""

import json
import pytest
import requests
from requests.exceptions import HTTPError, Timeout


BASE_URL = "https://httpbin.org"


# ─── 1. GET Request ──────────────────────────────────────────────────────────

def test_get_request():
    """
    GET /get — basic read operation.

    httpbin.org echoes back your request details.
    """
    response = requests.get(f"{BASE_URL}/get", params={"user_id": 42, "format": "json"})

    # Always check status first
    assert response.status_code == 200

    # Content-Type tells you how to parse the body
    assert "application/json" in response.headers["Content-Type"]

    body = response.json()

    # httpbin echoes request details
    assert body["args"]["user_id"] == "42"  # Query params are always strings in URL
    assert body["args"]["format"] == "json"

    # Timing info — useful for performance assertions
    print(f"Request completed in: {response.elapsed.total_seconds():.3f}s")

    # Full response inspection
    print(f"Status: {response.status_code}")
    print(f"Headers: {dict(response.headers)}")
    print(f"URL: {response.url}")  # Final URL after redirects


# ─── 2. POST Request ─────────────────────────────────────────────────────────

def test_post_json_body():
    """
    POST /post with JSON body.

    requests.post(url, json=...) automatically:
    - Serializes the dict to JSON
    - Sets Content-Type: application/json
    """
    payload = {
        "name": "Alice Smith",
        "email": "alice@example.com",
        "role": "admin",
        "metadata": {"department": "Engineering", "level": 5}
    }

    response = requests.post(f"{BASE_URL}/post", json=payload)

    assert response.status_code == 200  # httpbin always returns 200

    body = response.json()

    # httpbin echoes the JSON body
    assert body["json"]["name"] == "Alice Smith"
    assert body["json"]["metadata"]["department"] == "Engineering"

    # Verify Content-Type was set correctly by requests
    assert body["headers"]["Content-Type"] == "application/json"


def test_post_form_data():
    """
    POST with application/x-www-form-urlencoded (HTML form submission style).

    Use `data=` (not `json=`) for form data.
    requests sets Content-Type: application/x-www-form-urlencoded automatically.
    """
    payload = {"username": "alice", "password": "secret", "remember": "true"}

    response = requests.post(f"{BASE_URL}/post", data=payload)

    body = response.json()
    # Form data appears in "form" key in httpbin response
    assert body["form"]["username"] == "alice"
    assert body["headers"]["Content-Type"] == "application/x-www-form-urlencoded"


# ─── 3. PUT Request ──────────────────────────────────────────────────────────

def test_put_replaces_entire_resource():
    """
    PUT /put — idempotent full resource replacement.

    Key point: PUT replaces the entire resource. Fields not in the payload
    are removed (or reset to defaults). Use PATCH for partial updates.
    """
    # First version of the user resource
    full_user = {
        "id": 1,
        "name": "Alice",
        "email": "alice@example.com",
        "role": "admin",
        "department": "Engineering"
    }
    response = requests.put(f"{BASE_URL}/put", json=full_user)
    assert response.status_code == 200

    # Idempotency check — calling PUT with same payload must produce same result
    response2 = requests.put(f"{BASE_URL}/put", json=full_user)
    assert response.json()["json"] == response2.json()["json"]


# ─── 4. PATCH Request ────────────────────────────────────────────────────────

def test_patch_partial_update():
    """
    PATCH /patch — partial update of a resource.

    Only the fields in the payload are updated; other fields remain unchanged.
    This is NOT idempotent in general (e.g., incrementing a counter twice changes state).
    """
    # Only update the name, leave everything else unchanged
    patch_payload = {"name": "Alice Updated"}

    response = requests.patch(f"{BASE_URL}/patch", json=patch_payload)

    body = response.json()
    assert body["json"]["name"] == "Alice Updated"
    # In a real API: other fields (email, role) would be preserved


# ─── 5. DELETE Request ───────────────────────────────────────────────────────

def test_delete_resource():
    """
    DELETE /delete — remove a resource.

    Expected behavior:
    - 204 No Content on success (no body)
    - 404 on second delete (resource already gone — still idempotent)
    """
    response = requests.delete(f"{BASE_URL}/delete")

    # httpbin returns 200 for DELETE (real APIs use 204)
    assert response.status_code == 200


# ─── 6. raise_for_status() ───────────────────────────────────────────────────

def test_raise_for_status_on_4xx():
    """
    raise_for_status() raises HTTPError for 4xx and 5xx responses.

    CRITICAL: Always call this before accessing response.json() in production
    test code. Without it, a 404 with a JSON error body would silently "pass"
    and you'd be asserting on error response data.
    """
    # httpbin /status/{code} returns the requested status code
    response = requests.get(f"{BASE_URL}/status/404")

    try:
        response.raise_for_status()
        assert False, "Should have raised HTTPError"
    except HTTPError as e:
        assert e.response.status_code == 404
        assert "404" in str(e)


def test_raise_for_status_on_5xx():
    """
    Test retry logic with raise_for_status().
    """
    response = requests.get(f"{BASE_URL}/status/500")

    with pytest.raises(HTTPError) as exc_info:
        response.raise_for_status()

    assert exc_info.value.response.status_code == 500


# ─── 7. Custom Headers ────────────────────────────────────────────────────────

def test_custom_request_headers():
    """
    Sending custom headers with a request.

    Common headers to add:
    - Authorization
    - Accept (desired response format)
    - X-Correlation-ID (tracing)
    - X-API-Key
    """
    custom_headers = {
        "Authorization": "Bearer test_token_123",
        "Accept": "application/json",
        "X-Correlation-ID": "test-run-abc123",
        "X-Test-Env": "automation",
    }

    response = requests.get(f"{BASE_URL}/headers", headers=custom_headers)

    body = response.json()
    # httpbin echoes all headers back
    assert body["headers"]["Authorization"] == "Bearer test_token_123"
    assert body["headers"]["X-Correlation-Id"] == "test-run-abc123"


# ─── 8. Query Parameters ─────────────────────────────────────────────────────

def test_query_parameters():
    """
    Passing query parameters (URL encoding handled automatically by requests).

    Always use params= dict, not string concatenation:
    - requests handles URL encoding (&, ?, spaces → %20, etc.)
    - Easier to read and maintain
    """
    params = {
        "page": 2,
        "per_page": 25,
        "status": "active",
        "sort": "created_at",
        "order": "desc",
        "tags[]": ["python", "testing"],  # Multi-value parameter
    }

    response = requests.get(f"{BASE_URL}/get", params=params)

    # requests.url shows the final URL with encoded params
    print(f"URL with params: {response.url}")
    # Expected: .../get?page=2&per_page=25&status=active&...

    assert response.status_code == 200
    body = response.json()
    assert body["args"]["page"] == "2"  # All URL params are strings
    assert body["args"]["status"] == "active"


# ─── 9. Timeout Handling ──────────────────────────────────────────────────────

def test_timeout_handling():
    """
    Demonstrate timeout configuration and exception handling.

    timeout=(connect_timeout, read_timeout)
    - connect_timeout: max time to establish TCP connection
    - read_timeout: max time between received bytes (after connection)

    httpbin /delay/{seconds} responds after N seconds — triggers timeout.
    """
    try:
        # This request takes 10 seconds, but we only wait 2
        response = requests.get(f"{BASE_URL}/delay/10", timeout=(3, 2))
        response.raise_for_status()
    except Timeout:
        print("Request timed out as expected")
    except Exception as e:
        print(f"Other error: {e}")


# ─── 10. Response Inspection ─────────────────────────────────────────────────

def test_full_response_inspection():
    """
    Complete response inspection — all attributes you might need in tests.
    """
    response = requests.get(f"{BASE_URL}/get")

    # Status
    print(f"Status code: {response.status_code}")       # 200
    print(f"Reason: {response.reason}")                  # "OK"
    print(f"OK: {response.ok}")                          # True if 200-299

    # Headers (case-insensitive dict)
    print(f"Content-Type: {response.headers['Content-Type']}")
    print(f"Server: {response.headers.get('Server', 'Not set')}")

    # Body — choose the right format
    print(f"Text: {response.text[:100]}")          # String (decoded)
    print(f"Bytes: {response.content[:20]}")       # Raw bytes
    body = response.json()                          # Parsed JSON

    # Request info (for debugging)
    print(f"Request URL: {response.request.url}")
    print(f"Request method: {response.request.method}")
    print(f"Request headers sent: {dict(response.request.headers)}")

    # Timing
    print(f"Elapsed: {response.elapsed.total_seconds():.3f}s")

    # Encoding
    print(f"Encoding: {response.encoding}")  # "utf-8"

    assert response.status_code == 200
    assert isinstance(body, dict)


# ─── Standalone run ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=== Basic GET ===")
    r = requests.get(f"{BASE_URL}/get", params={"q": "test"})
    print(f"Status: {r.status_code}")
    print(f"Body: {json.dumps(r.json(), indent=2)}")

    print("\n=== POST JSON ===")
    r = requests.post(f"{BASE_URL}/post", json={"name": "Alice", "role": "admin"})
    print(f"Status: {r.status_code}")
    print(f"Echoed JSON: {r.json()['json']}")

    print("\n=== Headers ===")
    r = requests.get(f"{BASE_URL}/headers",
                    headers={"X-Test": "automation", "Authorization": "Bearer token"})
    print(f"Headers seen by server: {r.json()['headers']}")
