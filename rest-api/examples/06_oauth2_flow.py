"""
Demonstrates: OAuth2 authentication flows in API testing.

Topics covered:
- Client Credentials flow (machine-to-machine)
- Authorization Code flow (user-facing)
- Token refresh logic
- JWT decoding (without verification) for debugging
- Simulating OAuth2 server with responses library
- Token caching and expiry management
- Scoped token validation

Expected behavior:
- OAuth2 server interactions simulated via responses library (no real server needed)
- JWT decoded for inspection (validation skipped — use in tests only)
- Patterns directly applicable to real OAuth2 providers (Okta, Auth0, Azure AD)
"""

import time
import base64
import json
import pytest
import requests
import responses as responses_lib
from urllib.parse import urlparse, parse_qs
from dataclasses import dataclass, field
from typing import Optional

BASE_URL = "https://httpbin.org"
FAKE_AUTH_SERVER = "https://auth.example.com"
FAKE_API_SERVER = "https://api.example.com"


# ─── 1. Token Manager — Client Credentials Flow ───────────────────────────────

@dataclass
class TokenResponse:
    """Structured representation of an OAuth2 token response."""
    access_token: str
    token_type: str
    expires_in: int
    scope: str = ""
    refresh_token: Optional[str] = None


class OAuthClientCredentials:
    """
    OAuth2 Client Credentials flow — machine-to-machine auth.

    Used when: your test suite calls an API directly (no user involved).
    Common in: CI/CD, service accounts, background jobs.

    Token caching: avoids re-fetching a valid token on every request.
    60-second buffer: refresh before expiry to avoid race conditions.
    """

    def __init__(
        self,
        token_url: str,
        client_id: str,
        client_secret: str,
        scope: str = "",
    ):
        self._token_url = token_url
        self._client_id = client_id
        self._client_secret = client_secret
        self._scope = scope

        self._access_token: Optional[str] = None
        self._token_expiry: float = 0.0

    def get_token(self) -> str:
        """Return cached token if valid, otherwise fetch a new one."""
        # 60-second buffer prevents using a token that's about to expire
        if self._access_token and time.time() < self._token_expiry - 60:
            return self._access_token
        return self._fetch_token()

    def _fetch_token(self) -> str:
        payload = {
            "grant_type": "client_credentials",
            "client_id": self._client_id,
            "client_secret": self._client_secret,
        }
        if self._scope:
            payload["scope"] = self._scope

        response = requests.post(self._token_url, data=payload, timeout=(5, 10))
        response.raise_for_status()

        data = response.json()
        token_response = TokenResponse(
            access_token=data["access_token"],
            token_type=data.get("token_type", "Bearer"),
            expires_in=data["expires_in"],
            scope=data.get("scope", self._scope),
        )

        self._access_token = token_response.access_token
        self._token_expiry = time.time() + token_response.expires_in
        return self._access_token

    def get_auth_headers(self) -> dict:
        """Returns Authorization header dict for use in requests."""
        return {"Authorization": f"Bearer {self.get_token()}"}

    def invalidate(self) -> None:
        """Force token refresh on next call (e.g., after 401 response)."""
        self._access_token = None
        self._token_expiry = 0.0


# ─── 2. Token Refresh Manager ─────────────────────────────────────────────────

class OAuthRefreshableToken:
    """
    Manages access + refresh tokens.

    Used when: OAuth2 Auth Code flow tokens (user-delegated access).
    Refresh tokens typically last days/weeks; access tokens last minutes/hours.
    """

    def __init__(
        self,
        token_url: str,
        client_id: str,
        client_secret: str,
        initial_access_token: str,
        initial_refresh_token: str,
        expires_in: int = 3600,
    ):
        self._token_url = token_url
        self._client_id = client_id
        self._client_secret = client_secret

        self._access_token = initial_access_token
        self._refresh_token = initial_refresh_token
        self._token_expiry = time.time() + expires_in

    def get_token(self) -> str:
        if time.time() < self._token_expiry - 60:
            return self._access_token
        return self._refresh()

    def _refresh(self) -> str:
        response = requests.post(
            self._token_url,
            data={
                "grant_type": "refresh_token",
                "refresh_token": self._refresh_token,
                "client_id": self._client_id,
                "client_secret": self._client_secret,
            },
            timeout=(5, 10),
        )
        response.raise_for_status()
        data = response.json()

        self._access_token = data["access_token"]
        # Refresh token may rotate — always update it
        if "refresh_token" in data:
            self._refresh_token = data["refresh_token"]
        self._token_expiry = time.time() + data["expires_in"]
        return self._access_token


# ─── 3. JWT Decode Helper ─────────────────────────────────────────────────────

def decode_jwt_payload(token: str) -> dict:
    """
    Decode JWT payload WITHOUT signature verification.

    Use ONLY in tests to inspect token claims.
    NEVER skip verification in production code.

    JWT structure: header.payload.signature (each base64url encoded)
    """
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError(f"Not a valid JWT: expected 3 parts, got {len(parts)}")

    # base64url needs padding to be a multiple of 4
    payload_b64 = parts[1]
    padding = 4 - len(payload_b64) % 4
    if padding != 4:
        payload_b64 += "=" * padding

    decoded = base64.urlsafe_b64decode(payload_b64)
    return json.loads(decoded)


def assert_token_has_scopes(token: str, required_scopes: list[str]) -> None:
    """
    Assert that a JWT contains the required OAuth2 scopes.

    Scope claim can be a space-separated string or an array — handle both.
    """
    payload = decode_jwt_payload(token)
    scope_value = payload.get("scope", payload.get("scp", ""))

    if isinstance(scope_value, str):
        granted_scopes = set(scope_value.split())
    else:
        granted_scopes = set(scope_value)

    missing = set(required_scopes) - granted_scopes
    assert not missing, (
        f"Token missing required scopes: {missing}\n"
        f"Granted scopes: {granted_scopes}"
    )


# ─── 4. Tests with Mocked OAuth2 Server ──────────────────────────────────────

def build_fake_jwt(payload: dict) -> str:
    """Build a fake JWT string for testing (not cryptographically valid)."""
    header = base64.urlsafe_b64encode(
        json.dumps({"alg": "RS256", "typ": "JWT"}).encode()
    ).rstrip(b"=").decode()

    body = base64.urlsafe_b64encode(
        json.dumps(payload).encode()
    ).rstrip(b"=").decode()

    signature = base64.urlsafe_b64encode(b"fake_signature").rstrip(b"=").decode()
    return f"{header}.{body}.{signature}"


@responses_lib.activate
def test_client_credentials_token_fetch():
    """
    Test that OAuthClientCredentials fetches and caches a token.

    Uses responses library to mock the token endpoint — no real auth server needed.
    """
    fake_token = build_fake_jwt({
        "sub": "service-account-1",
        "iss": "https://auth.example.com",
        "exp": int(time.time()) + 3600,
        "scope": "read:users write:users",
        "client_id": "test-client",
    })

    # Mock the token endpoint
    responses_lib.add(
        responses_lib.POST,
        f"{FAKE_AUTH_SERVER}/oauth/token",
        json={
            "access_token": fake_token,
            "token_type": "Bearer",
            "expires_in": 3600,
            "scope": "read:users write:users",
        },
        status=200,
    )

    manager = OAuthClientCredentials(
        token_url=f"{FAKE_AUTH_SERVER}/oauth/token",
        client_id="test-client",
        client_secret="test-secret",
        scope="read:users write:users",
    )

    token = manager.get_token()
    assert token == fake_token

    # Second call should NOT hit the network (token is cached)
    token_again = manager.get_token()
    assert token_again == token
    assert len(responses_lib.calls) == 1  # Only 1 HTTP call total


@responses_lib.activate
def test_token_refresh_on_expiry():
    """
    Verify that a new token is fetched when the current one expires.
    """
    first_token = build_fake_jwt({"sub": "svc", "exp": int(time.time()) + 3600})
    second_token = build_fake_jwt({"sub": "svc", "exp": int(time.time()) + 7200})

    # Both calls to the token endpoint return different tokens
    responses_lib.add(
        responses_lib.POST,
        f"{FAKE_AUTH_SERVER}/oauth/token",
        json={"access_token": first_token, "token_type": "Bearer", "expires_in": 3600},
        status=200,
    )
    responses_lib.add(
        responses_lib.POST,
        f"{FAKE_AUTH_SERVER}/oauth/token",
        json={"access_token": second_token, "token_type": "Bearer", "expires_in": 3600},
        status=200,
    )

    manager = OAuthClientCredentials(
        token_url=f"{FAKE_AUTH_SERVER}/oauth/token",
        client_id="test-client",
        client_secret="test-secret",
    )

    # First fetch
    token1 = manager.get_token()
    assert token1 == first_token

    # Force expiry
    manager.invalidate()

    # Second fetch should get a new token
    token2 = manager.get_token()
    assert token2 == second_token
    assert len(responses_lib.calls) == 2


@responses_lib.activate
def test_api_call_uses_bearer_token():
    """
    End-to-end: fetch token, attach it to API call, verify Authorization header.
    """
    fake_token = build_fake_jwt({
        "sub": "service-1",
        "exp": int(time.time()) + 3600,
        "scope": "read:users",
    })

    # Mock token endpoint
    responses_lib.add(
        responses_lib.POST,
        f"{FAKE_AUTH_SERVER}/oauth/token",
        json={"access_token": fake_token, "token_type": "Bearer", "expires_in": 3600},
        status=200,
    )

    # Mock API endpoint
    responses_lib.add(
        responses_lib.GET,
        f"{FAKE_API_SERVER}/users",
        json={"data": [], "meta": {"total": 0}},
        status=200,
    )

    manager = OAuthClientCredentials(
        token_url=f"{FAKE_AUTH_SERVER}/oauth/token",
        client_id="client-id",
        client_secret="client-secret",
    )

    headers = manager.get_auth_headers()
    response = requests.get(f"{FAKE_API_SERVER}/users", headers=headers)

    assert response.status_code == 200

    # Verify the token was sent in the Authorization header
    api_call = responses_lib.calls[1]  # second call = the API call
    assert f"Bearer {fake_token}" == api_call.request.headers["Authorization"]


@responses_lib.activate
def test_401_triggers_token_refresh():
    """
    When API returns 401, invalidate token and retry once.

    This is the auto-retry-on-401 pattern used in robust test frameworks.
    """
    old_token = build_fake_jwt({"sub": "svc", "exp": int(time.time()) - 1})  # expired
    new_token = build_fake_jwt({"sub": "svc", "exp": int(time.time()) + 3600})

    responses_lib.add(
        responses_lib.POST,
        f"{FAKE_AUTH_SERVER}/oauth/token",
        json={"access_token": old_token, "token_type": "Bearer", "expires_in": 1},
        status=200,
    )
    responses_lib.add(
        responses_lib.POST,
        f"{FAKE_AUTH_SERVER}/oauth/token",
        json={"access_token": new_token, "token_type": "Bearer", "expires_in": 3600},
        status=200,
    )
    # First API call → 401
    responses_lib.add(
        responses_lib.GET,
        f"{FAKE_API_SERVER}/protected",
        json={"error": "token_expired"},
        status=401,
    )
    # Retry with new token → 200
    responses_lib.add(
        responses_lib.GET,
        f"{FAKE_API_SERVER}/protected",
        json={"data": "secret"},
        status=200,
    )

    manager = OAuthClientCredentials(
        token_url=f"{FAKE_AUTH_SERVER}/oauth/token",
        client_id="client",
        client_secret="secret",
    )

    def call_with_retry(url: str) -> requests.Response:
        """Make request, refresh token once on 401."""
        response = requests.get(url, headers=manager.get_auth_headers())
        if response.status_code == 401:
            manager.invalidate()  # Force token refresh
            response = requests.get(url, headers=manager.get_auth_headers())
        return response

    response = call_with_retry(f"{FAKE_API_SERVER}/protected")
    assert response.status_code == 200
    assert response.json()["data"] == "secret"

    # Verify flow: 2 token fetches + 2 API calls = 4 total requests
    assert len(responses_lib.calls) == 4


# ─── 5. JWT Inspection Tests ─────────────────────────────────────────────────

def test_decode_jwt_payload():
    """
    Test that JWT payload can be decoded for inspection.
    """
    expected_payload = {
        "sub": "user123",
        "email": "alice@example.com",
        "scope": "read:users admin:panel",
        "exp": int(time.time()) + 3600,
        "iat": int(time.time()),
        "iss": "https://auth.example.com",
    }

    fake_token = build_fake_jwt(expected_payload)
    decoded = decode_jwt_payload(fake_token)

    assert decoded["sub"] == "user123"
    assert decoded["email"] == "alice@example.com"
    assert "read:users" in decoded["scope"]


def test_assert_token_has_required_scopes():
    """Verify scope assertion helper works correctly."""
    token = build_fake_jwt({
        "sub": "svc",
        "scope": "read:users write:users admin:panel",
        "exp": int(time.time()) + 3600,
    })

    # Should pass — all required scopes present
    assert_token_has_scopes(token, ["read:users", "write:users"])

    # Should fail — "delete:users" not granted
    with pytest.raises(AssertionError) as exc_info:
        assert_token_has_scopes(token, ["read:users", "delete:users"])
    assert "delete:users" in str(exc_info.value)


# ─── 6. pytest Fixtures for OAuth2 ──────────────────────────────────────────

@pytest.fixture(scope="session")
def oauth_token_manager() -> OAuthClientCredentials:
    """
    Session-scoped fixture: token manager shared across all tests.

    In a real project: replace FAKE_AUTH_SERVER with actual auth server URL,
    and load credentials from environment variables.

    import os
    manager = OAuthClientCredentials(
        token_url=os.environ["AUTH_TOKEN_URL"],
        client_id=os.environ["CLIENT_ID"],
        client_secret=os.environ["CLIENT_SECRET"],
        scope=os.environ.get("AUTH_SCOPE", ""),
    )
    """
    # For testing: use a pre-configured fake token
    manager = OAuthClientCredentials(
        token_url=f"{FAKE_AUTH_SERVER}/oauth/token",
        client_id="test-client",
        client_secret="test-secret",
        scope="read:users write:users",
    )
    return manager


@pytest.fixture(scope="session")
def api_session(oauth_token_manager: OAuthClientCredentials) -> requests.Session:
    """
    Session-scoped requests.Session with OAuth2 auth applied to all requests.

    Uses a custom auth class so the token is refreshed automatically
    on each request if it's expired.
    """
    from requests.auth import AuthBase
    from requests.models import PreparedRequest

    class OAuth2Auth(AuthBase):
        def __init__(self, manager: OAuthClientCredentials):
            self._manager = manager

        def __call__(self, req: PreparedRequest) -> PreparedRequest:
            req.headers["Authorization"] = f"Bearer {self._manager.get_token()}"
            return req

    session = requests.Session()
    session.auth = OAuth2Auth(oauth_token_manager)
    session.headers.update({
        "Accept": "application/json",
        "Content-Type": "application/json",
    })
    return session


# ─── Standalone run ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=== JWT Decode Demo ===")

    # Build a fake token and decode it
    payload = {
        "sub": "user-42",
        "email": "alice@example.com",
        "scope": "read:users write:reports",
        "exp": int(time.time()) + 3600,
        "iat": int(time.time()),
    }
    token = build_fake_jwt(payload)
    print(f"\nToken (first 60 chars): {token[:60]}...")

    decoded = decode_jwt_payload(token)
    print(f"\nDecoded payload:")
    for key, value in decoded.items():
        print(f"  {key}: {value}")

    print("\n=== Scope Assertion Demo ===")
    try:
        assert_token_has_scopes(token, ["read:users"])
        print("✓ read:users scope present")

        assert_token_has_scopes(token, ["delete:users"])
    except AssertionError as e:
        print(f"✓ Correctly rejected missing scope:\n  {e}")

    print("\n=== Client Credentials Flow Demo (mocked) ===")
    print("(Run test_client_credentials_token_fetch() for a mocked demo)")
