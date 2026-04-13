"""
Demonstrates: Session management and authentication patterns.

Topics covered:
- requests.Session: connection pooling, persistent headers, cookies
- Basic Auth (HTTPBasicAuth)
- Bearer token auth
- Custom auth class (for complex auth schemes)
- Session-based cookie auth (login → cookie → reuse)
- Auth in pytest fixtures

Expected behavior:
- Uses httpbin.org for real HTTP testing
- Demonstrates each auth pattern with working code
"""

import pytest
import requests
from requests.auth import HTTPBasicAuth, AuthBase
from requests.models import PreparedRequest


BASE_URL = "https://httpbin.org"


# ─── 1. requests.Session — Why and How ───────────────────────────────────────

def demo_session_benefits():
    """
    Demonstrates the three main benefits of Session over one-off requests.

    1. Connection pooling — reuses TCP connections
    2. Persistent headers — set once, apply everywhere
    3. Automatic cookie handling — login → cookie → subsequent requests
    """
    session = requests.Session()

    # Benefit 1: Set headers once — applied to all requests automatically
    session.headers.update({
        "Authorization": "Bearer session_token_xyz",
        "Accept": "application/json",
        "X-Client-Version": "1.0.0",
    })

    # Benefit 2: Set base params that apply to all requests
    # (requests doesn't have built-in base_url, but this is a common pattern)

    # Both requests use the same TCP connection (connection pooling)
    r1 = session.get(f"{BASE_URL}/headers")
    r2 = session.get(f"{BASE_URL}/get")

    # Both include the Authorization header set on the session
    assert "Authorization" in r1.json()["headers"]
    assert "Authorization" in r2.json()["headers"]

    # Override a header for one specific request (doesn't affect other requests)
    r3 = session.get(f"{BASE_URL}/headers",
                    headers={"Authorization": "Bearer different_token"})
    assert r3.json()["headers"]["Authorization"] == "Bearer different_token"

    # r1 and r2's auth is unchanged — only r3 was overridden
    assert r1.json()["headers"]["Authorization"] == "Bearer session_token_xyz"


# ─── 2. Basic Authentication ──────────────────────────────────────────────────

def test_basic_auth_correct_credentials():
    """
    Basic Auth: credentials encoded as Base64(username:password) in header.

    httpbin.org/basic-auth/{user}/{passwd} verifies Basic Auth.
    """
    # Method 1: HTTPBasicAuth object (most explicit)
    response = requests.get(
        f"{BASE_URL}/basic-auth/testuser/testpass",
        auth=HTTPBasicAuth("testuser", "testpass")
    )
    assert response.status_code == 200
    assert response.json()["authenticated"] is True

    # Method 2: Tuple shorthand (equivalent)
    response2 = requests.get(
        f"{BASE_URL}/basic-auth/testuser/testpass",
        auth=("testuser", "testpass")
    )
    assert response2.status_code == 200


def test_basic_auth_wrong_credentials():
    """
    Verify that incorrect credentials return 401 with WWW-Authenticate header.
    """
    response = requests.get(
        f"{BASE_URL}/basic-auth/testuser/testpass",
        auth=("testuser", "wrong_password")
    )
    assert response.status_code == 401
    # WWW-Authenticate tells the client what auth scheme is required
    assert "WWW-Authenticate" in response.headers


def test_basic_auth_in_session():
    """
    Set Basic Auth on a session — applied to all requests.
    """
    session = requests.Session()
    session.auth = ("testuser", "testpass")

    r1 = session.get(f"{BASE_URL}/basic-auth/testuser/testpass")
    r2 = session.get(f"{BASE_URL}/basic-auth/testuser/testpass")

    assert r1.status_code == 200
    assert r2.status_code == 200
    # Both used the same auth without repeating it


# ─── 3. Bearer Token Auth ────────────────────────────────────────────────────

def test_bearer_token_auth():
    """
    Bearer tokens are the most common auth mechanism for REST APIs.

    httpbin.org/bearer verifies that Authorization: Bearer <token> is present.
    """
    token = "eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9.test"

    response = requests.get(
        f"{BASE_URL}/bearer",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 200
    assert response.json()["authenticated"] is True
    assert response.json()["token"] == token


def test_missing_bearer_token_returns_401():
    """Verify that missing auth returns 401."""
    response = requests.get(f"{BASE_URL}/bearer")
    assert response.status_code == 401


# ─── 4. Custom Auth Class ─────────────────────────────────────────────────────

class BearerTokenAuth(AuthBase):
    """
    Custom auth class for Bearer token authentication.

    Implements the `AuthBase` interface — requests calls __call__ on each request.

    Benefits of custom auth class:
    - Reusable across test suite
    - Can add token refresh logic
    - Works with requests.Session
    """

    def __init__(self, token: str):
        self.token = token

    def __call__(self, request: PreparedRequest) -> PreparedRequest:
        """Called by requests for every request using this auth."""
        request.headers["Authorization"] = f"Bearer {self.token}"
        return request


class AutoRefreshTokenAuth(AuthBase):
    """
    Advanced: Bearer auth that automatically refreshes expired tokens.

    This is the pattern used in production test frameworks where tokens
    expire and you don't want to re-authenticate manually.
    """

    def __init__(self, token_url: str, client_id: str, client_secret: str):
        self.token_url = token_url
        self.client_id = client_id
        self.client_secret = client_secret
        self._token: str | None = None
        self._token_expiry: float = 0

    import time

    def _get_token(self) -> str:
        import time
        if self._token and time.time() < self._token_expiry - 60:
            return self._token  # Use cached token

        # Fetch new token
        response = requests.post(
            self.token_url,
            data={
                "grant_type": "client_credentials",
                "client_id": self.client_id,
                "client_secret": self.client_secret,
            }
        )
        response.raise_for_status()
        data = response.json()
        self._token = data["access_token"]
        self._token_expiry = time.time() + data.get("expires_in", 3600)
        return self._token

    def __call__(self, request: PreparedRequest) -> PreparedRequest:
        request.headers["Authorization"] = f"Bearer {self._get_token()}"
        return request


def test_custom_auth_class():
    """Using BearerTokenAuth with session."""
    session = requests.Session()
    session.auth = BearerTokenAuth("my_test_token")

    response = session.get(f"{BASE_URL}/bearer")
    assert response.status_code == 200


# ─── 5. Cookie-Based Auth ────────────────────────────────────────────────────

def test_cookie_auth_pattern():
    """
    Cookie-based auth: login to get session cookie, reuse cookie.

    httpbin.org/cookies supports setting and reading cookies.
    This simulates a web app login flow where the server returns a session cookie.
    """
    session = requests.Session()

    # Simulate login — server sets session cookie
    # httpbin.org/cookies/set sets a cookie and redirects
    session.get(f"{BASE_URL}/cookies/set?session_id=abc123&user_role=admin")
    # After this, session.cookies contains the set cookies

    # All subsequent requests automatically include the cookies
    response = session.get(f"{BASE_URL}/cookies")

    cookies = response.json()["cookies"]
    assert cookies.get("session_id") == "abc123"
    assert cookies.get("user_role") == "admin"
    print(f"Active cookies: {session.cookies.get_dict()}")


# ─── 6. pytest Fixtures for Auth ──────────────────────────────────────────────

@pytest.fixture(scope="session")
def auth_session() -> requests.Session:
    """
    Session-scoped auth fixture: authenticate once, reuse session.

    Session scope = one session for the entire test run.
    Appropriate when authentication is expensive (OAuth token fetch).

    For tests that need isolation: use function scope.
    """
    session = requests.Session()

    # In a real project: fetch token from auth server
    # token_response = requests.post(AUTH_URL, data={...})
    # token = token_response.json()["access_token"]

    # For this demo: use a fixed test token
    token = "test_bearer_token_for_demo"
    session.auth = BearerTokenAuth(token)
    session.headers.update({
        "Accept": "application/json",
        "X-Test-Run": "automated",
    })

    return session


@pytest.fixture(scope="function")
def isolated_auth_session(auth_session) -> requests.Session:
    """
    Function-scoped session that inherits auth but has isolated cookies.

    Useful when: each test needs clean cookies but same token.
    """
    # Create new session with same auth (inherits auth but not cookies)
    session = requests.Session()
    session.auth = auth_session.auth
    session.headers.update(dict(auth_session.headers))
    return session


def test_with_session_fixture(auth_session):
    """Test using the session fixture."""
    response = auth_session.get(f"{BASE_URL}/bearer")
    assert response.status_code == 200


# ─── 7. Digest Auth (advanced) ────────────────────────────────────────────────

def test_digest_auth():
    """
    HTTP Digest Auth: credentials hashed with nonce — more secure than Basic.

    Rarely used in new APIs (replaced by Bearer tokens), but useful to know.
    """
    from requests.auth import HTTPDigestAuth

    response = requests.get(
        f"{BASE_URL}/digest-auth/auth/user/pass",
        auth=HTTPDigestAuth("user", "pass")
    )
    assert response.status_code == 200
    assert response.json()["authenticated"] is True


# ─── Standalone run ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=== Session Demo ===")
    session = requests.Session()
    session.auth = BearerTokenAuth("demo_token")
    session.headers.update({"X-Demo": "true"})

    r = session.get(f"{BASE_URL}/headers")
    print("Headers sent:")
    for k, v in r.json()["headers"].items():
        print(f"  {k}: {v}")

    print("\n=== Basic Auth Demo ===")
    r = requests.get(f"{BASE_URL}/basic-auth/user/pass", auth=("user", "pass"))
    print(f"Authenticated: {r.json()['authenticated']}")

    print("\n=== Cookie Demo ===")
    s = requests.Session()
    s.get(f"{BASE_URL}/cookies/set?token=secret123")
    r = s.get(f"{BASE_URL}/cookies")
    print(f"Cookies: {r.json()['cookies']}")
