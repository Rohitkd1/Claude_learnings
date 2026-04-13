"""
Integration-style tests for the Users API.

Demonstrates:
- Using UserClient (not raw requests) in tests
- responses library for mocking the HTTP layer
- Fixture-based test data management (create/teardown)
- Schema validation on every response
- Testing CRUD, pagination, error cases, and auth
- Parametrized tests for multiple input scenarios

Structure:
- TestUserCreate: POST /users
- TestUserRead: GET /users, GET /users/{id}
- TestUserUpdate: PATCH /users/{id}
- TestUserDelete: DELETE /users/{id}
- TestUserErrorCases: 4xx responses
- TestUserSchema: Schema validation

Run: pytest tests/ -v
"""

import sys
import os
import json
import uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import pytest
import responses as responses_lib
from jsonschema import Draft7Validator, FormatChecker

from clients.base_client import APIError, ClientConfig
from clients.user_client import (
    UserClient, CreateUserRequest, UpdateUserRequest, User
)

BASE_URL = "https://api.example.com"


# ─── Helpers ─────────────────────────────────────────────────────────────────

def unique_email() -> str:
    return f"test-{uuid.uuid4().hex[:8]}@example.com"


def make_user_body(overrides: dict = None) -> dict:
    defaults = {
        "id": 1,
        "name": "Alice Smith",
        "email": "alice@example.com",
        "role": "user",
        "status": "active",
        "age": None,
        "tags": [],
        "created_at": "2024-01-15T10:30:00Z",
        "updated_at": None,
    }
    if overrides:
        defaults.update(overrides)
    return defaults


# ─── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def client() -> UserClient:
    """UserClient pointing at the mocked API server."""
    config = ClientConfig(
        base_url=BASE_URL,
        raise_on_error=False,  # Tests assert on status codes manually
        log_requests=False,
    )
    return UserClient(config)


@pytest.fixture(scope="session")
def user_schema() -> dict:
    """Load User JSON schema from file."""
    schema_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "schemas", "user_schema.json")
    with open(schema_path) as f:
        return json.load(f)


def assert_valid_schema(data: dict, schema: dict, label: str = "") -> None:
    """Assert data matches JSON schema, with clear error messages."""
    validator = Draft7Validator(schema, format_checker=FormatChecker())
    errors = list(validator.iter_errors(data))
    if errors:
        messages = [
            f"  [{' → '.join(str(p) for p in e.path)}] {e.message}"
            for e in errors
        ]
        pytest.fail(
            f"Schema validation failed {label}:\n" + "\n".join(messages)
        )


# ─── POST /users ──────────────────────────────────────────────────────────────

class TestUserCreate:

    @responses_lib.activate
    def test_create_user_returns_201(self, client):
        """Successful creation returns 201 Created."""
        responses_lib.add(
            responses_lib.POST, f"{BASE_URL}/users",
            json=make_user_body({"id": 42, "name": "Bob", "email": "bob@example.com"}),
            status=201,
        )

        request = CreateUserRequest(name="Bob", email="bob@example.com")
        response = client.create_user(request)

        assert response.status_code == 201

    @responses_lib.activate
    def test_create_user_body_matches_input(self, client):
        """Response body should echo back the submitted values."""
        email = unique_email()
        name = "Carol Jones"

        responses_lib.add(
            responses_lib.POST, f"{BASE_URL}/users",
            json=make_user_body({"id": 10, "name": name, "email": email}),
            status=201,
        )

        request = CreateUserRequest(name=name, email=email)
        response = client.create_user(request)
        body = response.json()

        assert body["name"] == name
        assert body["email"] == email

    @responses_lib.activate
    def test_create_user_assigns_server_id(self, client):
        """Server assigns the ID — it should be a positive integer."""
        responses_lib.add(
            responses_lib.POST, f"{BASE_URL}/users",
            json=make_user_body({"id": 999}),
            status=201,
        )

        request = CreateUserRequest(name="Dan", email=unique_email())
        response = client.create_user(request)

        body = response.json()
        assert isinstance(body["id"], int)
        assert body["id"] > 0

    @responses_lib.activate
    def test_create_user_schema_valid(self, client, user_schema):
        """Response body must conform to the User JSON schema."""
        responses_lib.add(
            responses_lib.POST, f"{BASE_URL}/users",
            json=make_user_body({"id": 5, "status": "pending"}),
            status=201,
        )

        request = CreateUserRequest(name="Eve", email=unique_email())
        response = client.create_user(request)

        assert_valid_schema(response.json(), user_schema, "POST /users response")

    @responses_lib.activate
    def test_create_user_default_role_is_user(self, client):
        """When role is not specified, it defaults to 'user'."""
        responses_lib.add(
            responses_lib.POST, f"{BASE_URL}/users",
            json=make_user_body({"role": "user"}),
            status=201,
        )

        # No role specified — should default
        request = CreateUserRequest(name="Frank", email=unique_email())
        response = client.create_user(request)

        assert response.json()["role"] == "user"

    @responses_lib.activate
    def test_create_user_with_tags(self, client):
        """Tags are optional — when provided they appear in the response."""
        tags = ["admin", "verified", "beta"]
        responses_lib.add(
            responses_lib.POST, f"{BASE_URL}/users",
            json=make_user_body({"tags": tags}),
            status=201,
        )

        request = CreateUserRequest(name="Grace", email=unique_email(), tags=tags)
        response = client.create_user(request)

        assert response.json()["tags"] == tags

    @responses_lib.activate
    @pytest.mark.parametrize("role", ["admin", "user", "viewer"])
    def test_create_user_all_valid_roles(self, client, role):
        """All three valid roles should be accepted."""
        responses_lib.add(
            responses_lib.POST, f"{BASE_URL}/users",
            json=make_user_body({"role": role}),
            status=201,
        )

        request = CreateUserRequest(name="Test User", email=unique_email(), role=role)
        response = client.create_user(request)

        assert response.status_code == 201
        assert response.json()["role"] == role

    @responses_lib.activate
    def test_create_user_sends_correct_json(self, client):
        """Verify the client serializes the request body correctly."""
        responses_lib.add(
            responses_lib.POST, f"{BASE_URL}/users",
            json=make_user_body(),
            status=201,
        )

        request = CreateUserRequest(
            name="Hannah", email="hannah@example.com", role="admin", age=30
        )
        client.create_user(request)

        # Inspect what was actually sent
        sent_body = json.loads(responses_lib.calls[0].request.body)
        assert sent_body["name"] == "Hannah"
        assert sent_body["email"] == "hannah@example.com"
        assert sent_body["role"] == "admin"
        assert sent_body["age"] == 30


# ─── GET /users ───────────────────────────────────────────────────────────────

class TestUserRead:

    @responses_lib.activate
    def test_list_users_returns_200(self, client):
        """GET /users returns 200 and a list structure."""
        responses_lib.add(
            responses_lib.GET, f"{BASE_URL}/users",
            json={
                "data": [make_user_body({"id": 1}), make_user_body({"id": 2})],
                "meta": {"total": 2, "page": 1, "per_page": 20},
            },
            status=200,
        )

        response = client.list_users()

        assert response.status_code == 200
        body = response.json()
        assert "data" in body
        assert "meta" in body
        assert len(body["data"]) == 2

    @responses_lib.activate
    def test_list_users_sends_pagination_params(self, client):
        """Pagination params are passed as query string."""
        responses_lib.add(
            responses_lib.GET, f"{BASE_URL}/users",
            json={"data": [], "meta": {"total": 0, "page": 3, "per_page": 10}},
            status=200,
        )

        client.list_users(page=3, per_page=10)

        sent_request = responses_lib.calls[0].request
        assert "page=3" in sent_request.url
        assert "per_page=10" in sent_request.url

    @responses_lib.activate
    def test_get_user_by_id_returns_200(self, client):
        """GET /users/{id} returns the user resource."""
        user_id = 42
        responses_lib.add(
            responses_lib.GET, f"{BASE_URL}/users/{user_id}",
            json=make_user_body({"id": user_id, "name": "Iris"}),
            status=200,
        )

        response = client.get_user(user_id)

        assert response.status_code == 200
        assert response.json()["id"] == user_id
        assert response.json()["name"] == "Iris"

    @responses_lib.activate
    def test_get_user_schema_valid(self, client, user_schema):
        """GET /users/{id} response matches User schema."""
        responses_lib.add(
            responses_lib.GET, f"{BASE_URL}/users/1",
            json=make_user_body(),
            status=200,
        )

        response = client.get_user(1)
        assert_valid_schema(response.json(), user_schema, "GET /users/1 response")

    @responses_lib.activate
    def test_get_nonexistent_user_returns_404(self, client):
        """GET /users/{id} for missing user returns 404."""
        responses_lib.add(
            responses_lib.GET, f"{BASE_URL}/users/9999",
            json={"error": {"code": "USER_NOT_FOUND", "message": "User not found"}},
            status=404,
        )

        response = client.get_user(9999)

        assert response.status_code == 404
        error = response.json()["error"]
        assert error["code"] == "USER_NOT_FOUND"


# ─── PATCH /users/{id} ────────────────────────────────────────────────────────

class TestUserUpdate:

    @responses_lib.activate
    def test_update_user_name_returns_200(self, client):
        """PATCH /users/{id} updates only the specified fields."""
        user_id = 1
        responses_lib.add(
            responses_lib.PATCH, f"{BASE_URL}/users/{user_id}",
            json=make_user_body({"id": user_id, "name": "Alice Updated"}),
            status=200,
        )

        request = UpdateUserRequest(name="Alice Updated")
        response = client.update_user(user_id, request)

        assert response.status_code == 200
        assert response.json()["name"] == "Alice Updated"

    @responses_lib.activate
    def test_update_sends_only_non_none_fields(self, client):
        """UpdateUserRequest serializes only set fields — avoids nulling out unset ones."""
        responses_lib.add(
            responses_lib.PATCH, f"{BASE_URL}/users/1",
            json=make_user_body(),
            status=200,
        )

        # Only update status — name, email, etc. should NOT be in the payload
        request = UpdateUserRequest(status="inactive")
        client.update_user(1, request)

        sent_body = json.loads(responses_lib.calls[0].request.body)
        assert "status" in sent_body
        assert "name" not in sent_body   # Not set — not sent
        assert "email" not in sent_body  # Not set — not sent

    @responses_lib.activate
    @pytest.mark.parametrize("status", ["active", "inactive", "suspended"])
    def test_update_user_status_all_valid_values(self, client, status):
        """All valid status values should be accepted."""
        responses_lib.add(
            responses_lib.PATCH, f"{BASE_URL}/users/1",
            json=make_user_body({"status": status}),
            status=200,
        )

        request = UpdateUserRequest(status=status)
        response = client.update_user(1, request)

        assert response.status_code == 200
        assert response.json()["status"] == status


# ─── DELETE /users/{id} ───────────────────────────────────────────────────────

class TestUserDelete:

    @responses_lib.activate
    def test_delete_user_returns_204(self, client):
        """DELETE /users/{id} returns 204 No Content."""
        responses_lib.add(
            responses_lib.DELETE, f"{BASE_URL}/users/1",
            status=204,
        )

        response = client.delete_user(1)
        assert response.status_code == 204

    @responses_lib.activate
    def test_delete_nonexistent_user_returns_404(self, client):
        """DELETE /users/{id} for a missing user returns 404."""
        responses_lib.add(
            responses_lib.DELETE, f"{BASE_URL}/users/9999",
            json={"error": {"code": "USER_NOT_FOUND", "message": "User not found"}},
            status=404,
        )

        response = client.delete_user(9999)
        assert response.status_code == 404

    @responses_lib.activate
    def test_delete_is_idempotent(self, client):
        """Second DELETE on same resource returns 404 — resource is gone."""
        # First call: success
        responses_lib.add(
            responses_lib.DELETE, f"{BASE_URL}/users/5",
            status=204,
        )
        # Second call: already gone
        responses_lib.add(
            responses_lib.DELETE, f"{BASE_URL}/users/5",
            json={"error": {"code": "USER_NOT_FOUND", "message": "User not found"}},
            status=404,
        )

        first_response = client.delete_user(5)
        assert first_response.status_code == 204

        second_response = client.delete_user(5)
        assert second_response.status_code == 404


# ─── Error Cases ─────────────────────────────────────────────────────────────

class TestUserErrorCases:

    @responses_lib.activate
    def test_create_missing_required_field_returns_422(self, client):
        """Missing required fields should return 422 Unprocessable Entity."""
        responses_lib.add(
            responses_lib.POST, f"{BASE_URL}/users",
            json={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Validation failed",
                    "details": [
                        {"field": "email", "message": "email is required"}
                    ]
                }
            },
            status=422,
        )

        # Missing email — required field
        request = CreateUserRequest(name="Jack", email="")
        response = client.create_user(request)

        assert response.status_code == 422
        error = response.json()["error"]
        assert error["code"] == "VALIDATION_ERROR"
        fields_with_errors = [d["field"] for d in error.get("details", [])]
        assert "email" in fields_with_errors

    @responses_lib.activate
    def test_create_duplicate_email_returns_409(self, client):
        """Duplicate email should return 409 Conflict."""
        responses_lib.add(
            responses_lib.POST, f"{BASE_URL}/users",
            json={"error": {"code": "DUPLICATE_EMAIL", "message": "Email already in use"}},
            status=409,
        )

        request = CreateUserRequest(name="Kate", email="existing@example.com")
        response = client.create_user(request)

        assert response.status_code == 409
        assert response.json()["error"]["code"] == "DUPLICATE_EMAIL"

    @responses_lib.activate
    def test_unauthorized_request_returns_401(self, client):
        """Missing or invalid auth should return 401."""
        responses_lib.add(
            responses_lib.GET, f"{BASE_URL}/users",
            json={"error": {"code": "UNAUTHORIZED", "message": "Authentication required"}},
            status=401,
        )

        response = client.list_users()
        assert response.status_code == 401

    @responses_lib.activate
    def test_forbidden_action_returns_403(self, client):
        """Authenticated but unauthorized action should return 403."""
        responses_lib.add(
            responses_lib.DELETE, f"{BASE_URL}/users/1",
            json={"error": {"code": "FORBIDDEN", "message": "Insufficient permissions"}},
            status=403,
        )

        response = client.delete_user(1)
        assert response.status_code == 403
        # 401 vs 403: 401 = not authenticated, 403 = authenticated but not allowed
        assert response.status_code != 401

    @responses_lib.activate
    def test_rate_limited_request_returns_429(self, client):
        """Rate limited responses return 429 with Retry-After header."""
        responses_lib.add(
            responses_lib.GET, f"{BASE_URL}/users",
            json={"error": {"code": "RATE_LIMIT_EXCEEDED", "message": "Too many requests"}},
            headers={"Retry-After": "60"},
            status=429,
        )

        response = client.list_users()

        assert response.status_code == 429
        assert "Retry-After" in response.headers
        retry_after = int(response.headers["Retry-After"])
        assert retry_after > 0


# ─── APIError Exception Tests ─────────────────────────────────────────────────

class TestAPIError:

    @responses_lib.activate
    def test_api_error_raised_on_4xx_when_configured(self):
        """When raise_on_error=True, APIError is raised for 4xx responses."""
        responses_lib.add(
            responses_lib.GET, f"{BASE_URL}/users/1",
            json={"error": {"code": "NOT_FOUND", "message": "User not found"}},
            status=404,
        )

        config = ClientConfig(
            base_url=BASE_URL,
            raise_on_error=True,  # ← raises APIError on non-2xx
        )
        client = UserClient(config)

        with pytest.raises(APIError) as exc_info:
            client.get_user(1)

        assert exc_info.value.status_code == 404
        assert "not found" in exc_info.value.message.lower()
        assert exc_info.value.response is not None

    @responses_lib.activate
    def test_api_error_carries_response_object(self):
        """APIError gives access to the full response for assertion."""
        responses_lib.add(
            responses_lib.POST, f"{BASE_URL}/users",
            json={"error": {"code": "VALIDATION_ERROR", "message": "Bad input",
                            "details": [{"field": "email", "message": "invalid format"}]}},
            status=422,
        )

        config = ClientConfig(base_url=BASE_URL, raise_on_error=True)
        client = UserClient(config)

        with pytest.raises(APIError) as exc_info:
            client.create_user(CreateUserRequest(name="Test", email="not-valid"))

        error = exc_info.value
        assert error.status_code == 422
        # Can still access full body via error.response
        body = error.response.json()
        assert body["error"]["code"] == "VALIDATION_ERROR"
