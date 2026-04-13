"""
conftest.py for the 07_api_framework mini-framework.

Fixtures:
- user_client: configured UserClient pointed at the mock/test server
- created_user: creates a user before the test, deletes after (yield fixture)
- admin_user_client: client with admin-scoped auth
- api_schema_validator: loaded JSON schemas for response validation

The mock server is provided by responses library — no real server required.
In a real project: BASE_URL comes from os.environ["API_BASE_URL"].
"""

import json
import os
import uuid
from pathlib import Path
from typing import Generator

import pytest
import responses as responses_lib

from clients.base_client import ClientConfig
from clients.user_client import UserClient, CreateUserRequest, User

# In a real project: BASE_URL = os.environ.get("API_BASE_URL", "https://staging-api.example.com")
BASE_URL = "https://api.example.com"
SCHEMAS_DIR = Path(__file__).parent / "schemas"


# ─── Schema Loading ───────────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def user_schema() -> dict:
    """Load the User JSON schema from file."""
    with open(SCHEMAS_DIR / "user_schema.json") as f:
        return json.load(f)


# ─── Client Fixtures ──────────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def client_config() -> ClientConfig:
    """Base configuration for all clients in this test session."""
    return ClientConfig(
        base_url=BASE_URL,
        timeout=(5.0, 30.0),
        max_retries=3,
        retry_backoff=0.1,  # Fast in tests
        log_requests=True,
        raise_on_error=False,  # Tests will assert on status codes themselves
    )


@pytest.fixture(scope="function")
def user_client(client_config: ClientConfig) -> Generator[UserClient, None, None]:
    """
    Function-scoped UserClient.

    Function scope (not session) because:
    - Tests may want different auth contexts
    - We want to detect if a test leaks session state
    """
    with UserClient(client_config) as client:
        yield client


# ─── Test Data Fixtures ───────────────────────────────────────────────────────

@pytest.fixture
def unique_user_request() -> CreateUserRequest:
    """Generate a unique CreateUserRequest for use in a single test."""
    return UserClient.unique_create_request()


@pytest.fixture
def created_user(user_client: UserClient) -> Generator[dict, None, None]:
    """
    Create a user before the test, delete after.

    Yields the raw response body dict (not a User model) so tests can
    assert on the raw JSON structure.

    Pattern: create → yield → always delete (even if test fails).
    """
    request = UserClient.unique_create_request()

    # Setup
    response = user_client.create_user(request)
    assert response.status_code == 201, (
        f"Fixture failed to create user: {response.status_code} {response.text}"
    )
    user_data = response.json()

    yield user_data  # Test runs here

    # Teardown — runs even if the test fails
    user_id = user_data.get("id")
    if user_id:
        delete_response = user_client.delete_user(user_id)
        if delete_response.status_code not in (200, 204, 404):
            # 404 is acceptable — test may have already deleted the user
            pytest.warn(  # type: ignore[attr-defined]
                f"Cleanup warning: DELETE /users/{user_id} returned {delete_response.status_code}"
            )


# ─── Mock Server Setup ────────────────────────────────────────────────────────

def make_user_body(
    user_id: int,
    name: str = "Test User",
    email: str = "test@example.com",
    role: str = "user",
    status: str = "active",
) -> dict:
    """Build a valid user response body for use in mock responses."""
    return {
        "id": user_id,
        "name": name,
        "email": email,
        "role": role,
        "status": status,
        "age": None,
        "tags": [],
        "created_at": "2024-01-15T10:30:00Z",
        "updated_at": None,
    }


@pytest.fixture
def mock_users_api():
    """
    Activate responses mock for the users API.

    Yields a helper that tests can use to register additional responses.
    Pre-registers common endpoints with realistic defaults.
    """
    with responses_lib.RequestsMock(assert_all_requests_are_fired=False) as rsps:
        # GET /users — list endpoint with empty result
        rsps.add(
            responses_lib.GET,
            f"{BASE_URL}/users",
            json={"data": [], "meta": {"total": 0, "page": 1, "per_page": 20}},
            status=200,
        )

        yield rsps
