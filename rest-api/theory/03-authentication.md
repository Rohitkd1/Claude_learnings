# 03 — Authentication

## What Interviewers Ask

- "What is the difference between OAuth2 Authorization Code flow and Client Credentials flow?"
- "How do you test an API that uses OAuth2?"
- "What is the difference between authentication and authorization?"
- "How do you handle token refresh in your test framework?"

---

## Authentication vs Authorization

- **Authentication (AuthN):** Proving identity — "Who are you?"
- **Authorization (AuthZ):** Granting access — "What are you allowed to do?"

These are separate: a user can be authenticated (valid token) but not authorized (insufficient permissions → 403).

---

## 1. Basic Authentication

Sends credentials as Base64-encoded `username:password` in the Authorization header.

```
Authorization: Basic dXNlcjpwYXNzd29yZA==
```

**Security:** Only secure over HTTPS (Base64 is NOT encryption). Sends credentials on every request.

```python
import requests
from requests.auth import HTTPBasicAuth

# Method 1: Using requests built-in (preferred)
response = requests.get(
    "https://api.example.com/protected",
    auth=HTTPBasicAuth("username", "password")
)

# Method 2: Manual header construction
import base64
credentials = base64.b64encode(b"username:password").decode("utf-8")
response = requests.get(
    "https://api.example.com/protected",
    headers={"Authorization": f"Basic {credentials}"}
)

# Method 3: Short form (positional tuple)
response = requests.get("https://api.example.com/protected", auth=("username", "password"))

def test_basic_auth_success():
    response = requests.get("https://httpbin.org/basic-auth/user/passwd",
                           auth=("user", "passwd"))
    assert response.status_code == 200
    assert response.json()["authenticated"] is True

def test_basic_auth_invalid_credentials():
    response = requests.get("https://httpbin.org/basic-auth/user/passwd",
                           auth=("user", "wrong"))
    assert response.status_code == 401
    assert "WWW-Authenticate" in response.headers  # Server must send this on 401
```

---

## 2. Bearer Token (JWT)

The most common modern API authentication pattern.

```
Authorization: Bearer eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJ1c2VyMTIzIn0.signature
```

A JWT (JSON Web Token) has three Base64URL-encoded parts: `header.payload.signature`

```python
import jwt
import requests

# Decode JWT without verification (for inspection)
token = "eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJ1c2VyMTIzIn0.sig"
decoded = jwt.decode(token, options={"verify_signature": False})
print(decoded)  # {'sub': 'user123', 'exp': 1735689600}

# Create a JWT for testing (e.g., sign with test secret)
test_payload = {
    "sub": "user123",
    "role": "admin",
    "exp": 9999999999,  # Far future for testing
}
test_token = jwt.encode(test_payload, "test-secret", algorithm="HS256")

response = requests.get(
    "https://api.example.com/admin",
    headers={"Authorization": f"Bearer {test_token}"}
)

def test_bearer_token_required():
    """Verify 401 is returned when no token provided."""
    response = requests.get("https://api.example.com/protected")
    assert response.status_code == 401

def test_expired_token_returns_401():
    """Verify that an expired JWT is rejected."""
    expired_payload = {"sub": "user123", "exp": 1}  # Past timestamp
    expired_token = jwt.encode(expired_payload, "secret", algorithm="HS256")
    response = requests.get(
        "https://api.example.com/protected",
        headers={"Authorization": f"Bearer {expired_token}"}
    )
    assert response.status_code == 401

def test_tampered_token_returns_401():
    """Verify that a tampered JWT is rejected."""
    tampered = "eyJhbGciOiJub25lIn0.eyJzdWIiOiJhZG1pbiJ9."  # alg=none attack
    response = requests.get(
        "https://api.example.com/protected",
        headers={"Authorization": f"Bearer {tampered}"}
    )
    assert response.status_code == 401
```

---

## 3. API Keys

Simple static tokens for machine-to-machine (M2M) auth.

```python
# In query parameter
response = requests.get(
    "https://api.example.com/data",
    params={"api_key": "sk_live_abc123"}
)

# In header (preferred — not logged in URL)
response = requests.get(
    "https://api.example.com/data",
    headers={"X-API-Key": "sk_live_abc123"}
)

# Using requests.Session for consistent headers
session = requests.Session()
session.headers.update({"X-API-Key": "sk_live_abc123"})
# All requests through this session include the API key
response = session.get("https://api.example.com/data")
```

---

## 4. OAuth2 Flows

OAuth2 is an authorization framework, not an authentication protocol. It grants access to resources without sharing credentials.

### Client Credentials Flow (M2M, no user involved)

```
Client (your app)                 Authorization Server
      |                                    |
      | POST /oauth/token                  |
      | grant_type=client_credentials      |
      | client_id=CLIENT_ID               |
      | client_secret=CLIENT_SECRET       |
      |──────────────────────────────────>|
      |                                    |
      |         {"access_token": "..."}    |
      |<──────────────────────────────────|
      |                                    |
      | GET /api/data                      |
      | Authorization: Bearer <token>      |
      |──────────────────────────────────> Resource Server
```

```python
import requests
import time

class OAuthClientCredentials:
    """Client Credentials OAuth2 token manager with caching."""

    def __init__(self, token_url: str, client_id: str, client_secret: str, scope: str = ""):
        self.token_url = token_url
        self.client_id = client_id
        self.client_secret = client_secret
        self.scope = scope
        self._token: str | None = None
        self._token_expiry: float = 0

    def get_token(self) -> str:
        """Return cached token if valid, otherwise fetch a new one."""
        if self._token and time.time() < self._token_expiry - 60:  # 60s buffer
            return self._token
        return self._refresh_token()

    def _refresh_token(self) -> str:
        """Fetch a new token from the authorization server."""
        response = requests.post(
            self.token_url,
            data={
                "grant_type": "client_credentials",
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "scope": self.scope,
            }
        )
        response.raise_for_status()
        data = response.json()

        self._token = data["access_token"]
        # expires_in is in seconds — store absolute expiry timestamp
        self._token_expiry = time.time() + data.get("expires_in", 3600)
        return self._token

    def get_auth_header(self) -> dict:
        return {"Authorization": f"Bearer {self.get_token()}"}


# Usage in tests
oauth = OAuthClientCredentials(
    token_url="https://auth.example.com/oauth/token",
    client_id="test_client_id",
    client_secret="test_client_secret",
    scope="read write",
)

response = requests.get(
    "https://api.example.com/data",
    headers=oauth.get_auth_header()
)
```

### Authorization Code Flow (user-delegated access)

```
1. Redirect user to: GET /oauth/authorize?
     response_type=code
     &client_id=CLIENT_ID
     &redirect_uri=https://app/callback
     &scope=read
     &state=RANDOM_STATE  ← CSRF protection
     &code_challenge=...  ← PKCE (Proof Key for Code Exchange)

2. User authenticates and grants permission.

3. Server redirects to: https://app/callback?code=AUTH_CODE&state=RANDOM_STATE

4. App exchanges code for token:
   POST /oauth/token
   grant_type=authorization_code
   code=AUTH_CODE
   redirect_uri=https://app/callback
   client_id=CLIENT_ID
   code_verifier=...  ← PKCE verifier
```

```python
# Testing Auth Code flow (usually mocked in unit tests, integration tested E2E)
import hashlib, base64, secrets

def generate_pkce() -> tuple[str, str]:
    """Generate PKCE code_verifier and code_challenge."""
    code_verifier = secrets.token_urlsafe(64)
    code_challenge = base64.urlsafe_b64encode(
        hashlib.sha256(code_verifier.encode()).digest()
    ).rstrip(b"=").decode()
    return code_verifier, code_challenge

def test_authorization_url_contains_required_params():
    """Verify authorization URL has all OAuth2 required parameters."""
    code_verifier, code_challenge = generate_pkce()
    state = secrets.token_hex(16)

    auth_url = (
        "https://auth.example.com/oauth/authorize"
        "?response_type=code"
        "&client_id=my_client"
        f"&redirect_uri=https://app/callback"
        f"&state={state}"
        f"&code_challenge={code_challenge}"
        "&code_challenge_method=S256"
    )
    # Verify parameters exist (URL construction test)
    assert "response_type=code" in auth_url
    assert "state=" in auth_url
    assert "code_challenge=" in auth_url  # PKCE required for public clients
```

### Refresh Token Flow

```python
def test_token_refresh():
    """Test that expired access tokens can be refreshed."""
    # Get initial tokens
    initial_response = requests.post(
        "https://auth.example.com/oauth/token",
        data={
            "grant_type": "password",  # Resource owner password credentials
            "username": "testuser",
            "password": "testpass",
            "client_id": "client_id",
        }
    )
    initial_data = initial_response.json()
    refresh_token = initial_data.get("refresh_token")
    assert refresh_token, "Server must return refresh_token"

    # Use refresh token to get new access token
    refresh_response = requests.post(
        "https://auth.example.com/oauth/token",
        data={
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
            "client_id": "client_id",
        }
    )
    assert refresh_response.status_code == 200
    new_data = refresh_response.json()
    assert "access_token" in new_data
    assert new_data["access_token"] != initial_data["access_token"]
```

---

## Authentication Edge Cases to Test

```python
# 1. Missing token
def test_missing_auth_returns_401():
    response = requests.get("https://api.example.com/protected")
    assert response.status_code == 401
    assert "WWW-Authenticate" in response.headers  # RFC 7235 requirement

# 2. Wrong token format
def test_malformed_bearer_token():
    response = requests.get("https://api.example.com/protected",
                           headers={"Authorization": "NotBearer token"})
    assert response.status_code == 401

# 3. Token for wrong scope
def test_insufficient_scope_returns_403():
    read_only_token = get_token_with_scope("read")
    response = requests.post(
        "https://api.example.com/users",
        json={"name": "Alice"},
        headers={"Authorization": f"Bearer {read_only_token}"}
    )
    assert response.status_code == 403

# 4. Token injection/manipulation
def test_sql_injection_in_token():
    malicious_token = "'; DROP TABLE users; --"
    response = requests.get("https://api.example.com/protected",
                           headers={"Authorization": f"Bearer {malicious_token}"})
    assert response.status_code == 401  # Should not return 500
```

---

## Gotchas & Common Mistakes

| Mistake | Impact | Fix |
|---------|--------|-----|
| API key in URL params | Keys appear in server logs and browser history | Use headers instead |
| Not testing token expiry | Tests pass with long-lived tokens, fails in production | Use short-lived test tokens; test refresh flow |
| Hardcoding tokens in test code | Security leak; tests fail when token rotates | Use environment variables for secrets |
| Not testing the 401 → login → retry flow | Token refresh bugs found in production | Test full retry-with-refresh logic |
| Missing `WWW-Authenticate` header on 401 | Clients don't know what auth scheme to use | Verify header is present in 401 responses |

---

## Interview Questions on This Topic

**Q1: What is the difference between OAuth2 Client Credentials and Authorization Code flow?**  
A: Client Credentials is for machine-to-machine (M2M) authentication with no user involved. The app authenticates with its own credentials and gets a token to access resources. Authorization Code is for user-delegated access — the user authenticates and grants the app permission to access resources on their behalf. The auth code (a one-time-use code) is exchanged for tokens.

**Q2: How do you test an API protected by OAuth2?**  
A: For integration tests: obtain a real token using Client Credentials with test credentials, cache it with expiry tracking, refresh before expiry. For unit tests: mock the token response using `responses` library. Test edge cases: expired tokens (should return 401), insufficient scope (403), invalid signature (401), missing auth (401 with WWW-Authenticate header).

**Q3: What is PKCE and why is it used?**  
A: PKCE (Proof Key for Code Exchange) prevents authorization code interception attacks in public clients (mobile apps, SPAs that can't safely store a client secret). The client generates a random `code_verifier`, computes `code_challenge = SHA256(code_verifier)`, sends the challenge with the auth request, and must prove knowledge of the verifier when exchanging the code. An attacker who intercepts the auth code can't use it without the verifier.

**Q4: How do you handle token refresh in your test framework?**  
A: Create a token manager class that stores the token and its expiry timestamp. The `get_token()` method returns the cached token if it's still valid (with a 60-second buffer), otherwise fetches a new one. Inject this into a `requests.Session` via a custom auth object or a fixture. This way, token refresh is transparent to individual tests.
