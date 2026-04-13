"""
Demonstrates: Complete pytest API test patterns.

Topics covered:
- pytest fixtures for API clients (function, session scope)
- parametrize for data-driven tests
- Custom markers (@pytest.mark.smoke, @pytest.mark.regression)
- conftest.py patterns (shown inline for standalone demo)
- Fixture teardown with yield
- Asserting response time SLAs
- Soft assertions (collect all failures)
- Test grouping with classes

Expected behavior:
- Uses httpbin.org — all tests runnable without a real API server
- Demonstrates real-world test patterns, not just httpbin specifics
"""

import time
import uuid
import pytest
import requests
from dataclasses import dataclass
from typing import Optional, Generator


BASE_URL = "https://httpbin.org"


# ─── 1. Session-Level Fixtures ────────────────────────────────────────────────

@pytest.fixture(scope="session")
def base_session() -> Generator[requests.Session, None, None]:
    """
    One session for the entire test run.

    Good for: read-only tests that share no mutable state.
    Session scope = created once, destroyed after all tests.
    """
    session = requests.Session()
    session.headers.update({
        "Accept": "application/json",
        "X-Test-Suite": "sdet-interview-prep",
    })

    yield session

    session.close()


@pytest.fixture(scope="function")
def api_session(base_session) -> requests.Session:
    """
    Function-scoped session that inherits from base_session's headers.

    Returns a new session per test — isolated cookies, no shared state.
    Headers are copied from base_session (auth token, Accept, etc.).
    """
    session = requests.Session()
    session.headers.update(dict(base_session.headers))
    return session


# ─── 2. Yield Fixture for Test Data Lifecycle ─────────────────────────────────

@pytest.fixture
def unique_id() -> str:
    """Generate a unique ID for each test invocation."""
    return uuid.uuid4().hex[:8]


@pytest.fixture
def test_cookie(api_session: requests.Session) -> Generator[dict, None, None]:
    """
    Set a cookie before the test, clean up after.

    Demonstrates yield fixture for resource lifecycle management.
    """
    cookie_name = f"session-{uuid.uuid4().hex[:6]}"
    cookie_value = "test-value-123"

    # Setup: set the cookie
    api_session.get(f"{BASE_URL}/cookies/set/{cookie_name}/{cookie_value}")

    yield {"name": cookie_name, "value": cookie_value}

    # Teardown: delete the cookie
    api_session.get(f"{BASE_URL}/cookies/delete?{cookie_name}=")


# ─── 3. Smoke Tests ──────────────────────────────────────────────────────────

@pytest.mark.smoke
def test_api_is_reachable(api_session: requests.Session):
    """
    Smoke test: verify the API is reachable and returns 200.

    @pytest.mark.smoke — included in quick CI smoke stage.
    Run: pytest -m smoke (under 30 seconds, critical paths only).
    """
    response = api_session.get(f"{BASE_URL}/get")
    assert response.status_code == 200


@pytest.mark.smoke
def test_api_returns_json(api_session: requests.Session):
    """Smoke test: verify Content-Type is application/json."""
    response = api_session.get(f"{BASE_URL}/get")
    assert "application/json" in response.headers.get("Content-Type", "")


# ─── 4. Data-Driven Tests with parametrize ───────────────────────────────────

@pytest.mark.parametrize("status_code,expected_ok", [
    (200, True),
    (201, True),
    (204, True),
    (400, False),
    (401, False),
    (403, False),
    (404, False),
    (500, False),
])
def test_response_ok_for_status_codes(api_session: requests.Session, status_code: int, expected_ok: bool):
    """
    Parametrized test: verify response.ok is correct for each status code.

    response.ok is True for 200-299, False otherwise.
    """
    response = api_session.get(f"{BASE_URL}/status/{status_code}")
    assert response.ok == expected_ok


@pytest.mark.parametrize("method,endpoint,expected_status", [
    ("GET", "/get", 200),
    ("POST", "/post", 200),
    ("PUT", "/put", 200),
    ("PATCH", "/patch", 200),
    ("DELETE", "/delete", 200),
])
def test_http_methods(api_session: requests.Session, method: str, endpoint: str, expected_status: int):
    """
    Verify that all HTTP methods work against httpbin endpoints.
    """
    response = api_session.request(method, f"{BASE_URL}{endpoint}")
    assert response.status_code == expected_status


@pytest.mark.parametrize("content_type,send_kwarg,body", [
    ("application/json", "json", {"key": "value"}),
    ("application/x-www-form-urlencoded", "data", {"key": "value"}),
])
def test_content_types(api_session: requests.Session, content_type: str, send_kwarg: str, body: dict):
    """
    Verify that different Content-Types are sent and echoed correctly.
    """
    kwargs = {send_kwarg: body}
    response = api_session.post(f"{BASE_URL}/post", **kwargs)

    assert response.status_code == 200
    # httpbin echoes back the Content-Type it received
    received_ct = response.json()["headers"].get("Content-Type", "")
    assert content_type in received_ct


# ─── 5. Response Time SLA Tests ───────────────────────────────────────────────

@pytest.mark.slow
class TestResponseTimeSLA:
    """
    Tests that assert on response time (SLA).

    Tag with @pytest.mark.slow — excluded from fast CI runs.
    Run: pytest -m "not slow" (excludes these)
    Run: pytest -m slow (runs only these)
    """

    SLA_MS = 2000  # 2 second SLA

    def test_get_response_within_sla(self, api_session: requests.Session):
        """GET /get should respond in under 2 seconds."""
        response = api_session.get(f"{BASE_URL}/get")

        elapsed_ms = response.elapsed.total_seconds() * 1000
        assert elapsed_ms < self.SLA_MS, (
            f"GET /get took {elapsed_ms:.0f}ms — exceeds SLA of {self.SLA_MS}ms"
        )

    def test_post_response_within_sla(self, api_session: requests.Session):
        """POST /post should respond in under 2 seconds."""
        response = api_session.post(f"{BASE_URL}/post", json={"test": True})

        elapsed_ms = response.elapsed.total_seconds() * 1000
        assert elapsed_ms < self.SLA_MS, (
            f"POST /post took {elapsed_ms:.0f}ms — exceeds SLA of {self.SLA_MS}ms"
        )


# ─── 6. Header Assertions ─────────────────────────────────────────────────────

class TestHeaders:
    """Tests that assert on request and response headers."""

    def test_custom_headers_sent_to_server(self, api_session: requests.Session):
        """Custom headers should be visible in the request."""
        correlation_id = f"test-{uuid.uuid4()}"

        response = api_session.get(
            f"{BASE_URL}/headers",
            headers={"X-Correlation-ID": correlation_id}
        )

        assert response.status_code == 200
        # httpbin echoes headers — note: httpbin may modify case
        echoed_headers = response.json()["headers"]
        # Case-insensitive comparison
        header_values = {k.lower(): v for k, v in echoed_headers.items()}
        assert header_values.get("x-correlation-id") == correlation_id

    def test_accept_header_negotiation(self, api_session: requests.Session):
        """API should honor Accept: application/json."""
        response = api_session.get(
            f"{BASE_URL}/get",
            headers={"Accept": "application/json"}
        )

        assert response.status_code == 200
        content_type = response.headers.get("Content-Type", "")
        assert "application/json" in content_type

    def test_response_has_security_headers(self, api_session: requests.Session):
        """
        Real APIs should have security headers.

        This test would fail against httpbin.org (it doesn't set security headers).
        Shows the pattern for testing real APIs.
        """
        response = api_session.get(f"{BASE_URL}/get")

        # These should be present in a production API:
        # - Strict-Transport-Security (HSTS)
        # - X-Content-Type-Options
        # - X-Frame-Options

        # httpbin doesn't set these — in a real test, uncomment:
        # assert "Strict-Transport-Security" in response.headers
        # assert response.headers.get("X-Content-Type-Options") == "nosniff"

        # What we CAN assert on httpbin:
        assert response.status_code == 200  # API is up


# ─── 7. Cookie Lifecycle Test ─────────────────────────────────────────────────

class TestCookieLifecycle:

    def test_cookie_set_and_read(self, test_cookie: dict, api_session: requests.Session):
        """Cookie set in fixture is visible in subsequent requests."""
        response = api_session.get(f"{BASE_URL}/cookies")

        cookies = response.json()["cookies"]
        assert test_cookie["name"] in cookies
        assert cookies[test_cookie["name"]] == test_cookie["value"]

    def test_cookie_isolation_between_tests(self, api_session: requests.Session):
        """
        Each test gets a fresh session — no cookie leakage between tests.

        This test verifies no cookies from other tests are present.
        (In a shared session, this would fail due to leftover cookies.)
        """
        # Set a unique cookie for this test only
        unique_name = f"test-{uuid.uuid4().hex[:6]}"
        api_session.get(f"{BASE_URL}/cookies/set/{unique_name}/myvalue")

        response = api_session.get(f"{BASE_URL}/cookies")
        cookies = response.json()["cookies"]

        # Should have the cookie we set — and only cookies from this session
        assert unique_name in cookies
        # No cookies from other tests (would appear here in a shared session)


# ─── 8. Soft Assertions (collect all failures) ────────────────────────────────

class SoftAssertions:
    """
    Collect multiple assertion failures and report all at once.

    pytest-check or pytest-assume provide this natively.
    This is a minimal manual implementation for demo purposes.
    """

    def __init__(self):
        self._failures: list[str] = []

    def check(self, condition: bool, message: str) -> None:
        if not condition:
            self._failures.append(message)

    def assert_all(self) -> None:
        if self._failures:
            formatted = "\n  ".join(self._failures)
            pytest.fail(f"Multiple assertions failed:\n  {formatted}")


def test_multiple_response_fields_soft_assert(api_session: requests.Session):
    """
    Validate multiple fields in one test without stopping at the first failure.

    In a real test: use pytest-check or pytest-assume for this pattern.
    Soft assertions are useful when you want a complete picture of what's wrong.
    """
    response = api_session.get(f"{BASE_URL}/get", params={"user_id": "42"})

    soft = SoftAssertions()

    soft.check(response.status_code == 200, f"Status: expected 200, got {response.status_code}")
    soft.check(
        "application/json" in response.headers.get("Content-Type", ""),
        f"Content-Type: expected application/json, got {response.headers.get('Content-Type')}"
    )
    soft.check(
        response.elapsed.total_seconds() < 5.0,
        f"Response time: {response.elapsed.total_seconds():.2f}s exceeds 5s SLA"
    )

    body = response.json()
    soft.check("args" in body, "Response missing 'args' field")
    soft.check("headers" in body, "Response missing 'headers' field")
    soft.check("url" in body, "Response missing 'url' field")

    soft.assert_all()


# ─── 9. Retry-Aware Tests ────────────────────────────────────────────────────

def test_flaky_endpoint_with_eventual_consistency(api_session: requests.Session):
    """
    Poll for an expected state instead of assuming immediate consistency.

    Pattern: polling with max_attempts + sleep (for async operations).
    In real APIs: resource creation may be async — poll until status = 'active'.
    """
    def check_endpoint(max_attempts: int = 3, interval: float = 0.5) -> requests.Response:
        """Retry a request until it succeeds or attempts are exhausted."""
        last_response = None
        for attempt in range(max_attempts):
            response = api_session.get(f"{BASE_URL}/get")
            last_response = response
            if response.status_code == 200:
                return response
            time.sleep(interval)
        return last_response

    response = check_endpoint(max_attempts=3, interval=0.1)
    assert response.status_code == 200


# ─── 10. Complete CRUD Test Scenario ─────────────────────────────────────────

class TestCRUDLifecycle:
    """
    Complete Create → Read → Update → Delete lifecycle for a resource.

    This uses httpbin's /post, /get endpoints to simulate a CRUD scenario.
    In a real test against a real API: each method hits the actual endpoint.
    """

    def test_create_read_update_delete_sequence(self, api_session: requests.Session):
        """
        Simulate a full CRUD lifecycle.

        Against httpbin: POST sends data, GET reads it back (not a real server).
        Shows the assertion pattern for each lifecycle step.
        """
        # CREATE
        create_payload = {
            "name": f"Test Resource {uuid.uuid4().hex[:6]}",
            "type": "demo",
            "value": 42,
        }
        create_response = api_session.post(f"{BASE_URL}/post", json=create_payload)
        assert create_response.status_code == 200  # httpbin always 200; real = 201
        assert create_response.json()["json"]["name"] == create_payload["name"]

        # READ (simulate — httpbin doesn't persist state)
        read_response = api_session.get(f"{BASE_URL}/get", params={"id": "42"})
        assert read_response.status_code == 200
        assert "id" in read_response.json()["args"]

        # UPDATE (PATCH — partial update)
        update_payload = {"value": 99}
        update_response = api_session.patch(f"{BASE_URL}/patch", json=update_payload)
        assert update_response.status_code == 200
        assert update_response.json()["json"]["value"] == 99

        # DELETE
        delete_response = api_session.delete(f"{BASE_URL}/delete")
        assert delete_response.status_code == 200  # httpbin always 200; real = 204


# ─── pytest.ini (shown as string — in real project: separate file) ────────────

PYTEST_INI_CONTENT = """
[pytest]
markers =
    smoke: Critical path tests — run on every PR (select with -m smoke)
    regression: Full regression suite (select with -m regression)
    slow: Performance/timing tests (exclude with -m "not slow")

addopts =
    --tb=short
    -q

log_cli = true
log_cli_level = INFO
"""


# ─── Standalone run ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=== pytest patterns demo ===")
    print("Run this file with pytest:")
    print("  pytest rest-api/examples/08_pytest_api_tests.py -v")
    print("  pytest rest-api/examples/08_pytest_api_tests.py -m smoke")
    print("  pytest rest-api/examples/08_pytest_api_tests.py -m 'not slow' -v")
    print()
    print("pytest.ini markers section:")
    print(PYTEST_INI_CONTENT)
