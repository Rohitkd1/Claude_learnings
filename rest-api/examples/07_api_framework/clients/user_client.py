"""
UserClient: Service-specific client for the Users API.

Inherits from BaseClient to get: session management, retry,
logging, error handling, and correlation IDs.

This layer's job:
- Map Python method calls to API endpoints
- Handle request serialization (dataclass → JSON)
- Handle response deserialization (JSON → dataclass)
- Provide domain-specific helper methods

Tests call this client, NOT requests directly.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field, asdict
from typing import Optional, Any

import requests

from clients.base_client import BaseClient, ClientConfig, APIError


# ─── Request/Response Models ──────────────────────────────────────────────────

@dataclass
class CreateUserRequest:
    """Payload for POST /users."""
    name: str
    email: str
    role: str = "user"
    age: Optional[int] = None
    tags: list[str] = field(default_factory=list)

    def to_json(self) -> dict:
        """Serialize to JSON, omitting None values."""
        return {k: v for k, v in asdict(self).items() if v is not None}


@dataclass
class UpdateUserRequest:
    """Payload for PATCH /users/{id}."""
    name: Optional[str] = None
    email: Optional[str] = None
    role: Optional[str] = None
    age: Optional[int] = None
    tags: Optional[list[str]] = None
    status: Optional[str] = None

    def to_json(self) -> dict:
        """Serialize to JSON, omitting unset (None) fields."""
        return {k: v for k, v in asdict(self).items() if v is not None}


@dataclass
class User:
    """Parsed representation of a user resource from the API."""
    id: int
    name: str
    email: str
    role: str
    status: str
    created_at: str
    age: Optional[int] = None
    tags: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict) -> User:
        return cls(
            id=data["id"],
            name=data["name"],
            email=data["email"],
            role=data.get("role", "user"),
            status=data["status"],
            created_at=data["created_at"],
            age=data.get("age"),
            tags=data.get("tags", []),
        )


@dataclass
class UserListResponse:
    """Parsed paginated list response."""
    data: list[User]
    total: int
    page: int
    per_page: int

    @classmethod
    def from_dict(cls, body: dict) -> UserListResponse:
        meta = body["meta"]
        return cls(
            data=[User.from_dict(u) for u in body["data"]],
            total=meta["total"],
            page=meta["page"],
            per_page=meta["per_page"],
        )


# ─── UserClient ───────────────────────────────────────────────────────────────

class UserClient(BaseClient):
    """
    Client for the /users API resource.

    All methods return either a raw requests.Response (so tests can assert
    on status code, headers, etc.) OR a parsed model object.

    Convention used here:
    - Methods starting with 'get_', 'create_', etc. return raw Response
    - Helper methods like 'get_user_or_404' return parsed models
    """

    # ── CRUD Operations ────────────────────────────────────────────────────────

    def list_users(
        self,
        page: int = 1,
        per_page: int = 20,
        status: Optional[str] = None,
        role: Optional[str] = None,
    ) -> requests.Response:
        """GET /users — paginated user list."""
        params: dict[str, Any] = {"page": page, "per_page": per_page}
        if status:
            params["status"] = status
        if role:
            params["role"] = role
        return self.get("/users", params=params)

    def get_user(self, user_id: int) -> requests.Response:
        """GET /users/{id}."""
        return self.get(f"/users/{user_id}")

    def create_user(self, request: CreateUserRequest) -> requests.Response:
        """POST /users — create a new user."""
        return self.post("/users", json=request.to_json())

    def update_user(self, user_id: int, request: UpdateUserRequest) -> requests.Response:
        """PATCH /users/{id} — partial update."""
        return self.patch(f"/users/{user_id}", json=request.to_json())

    def replace_user(self, user_id: int, request: CreateUserRequest) -> requests.Response:
        """PUT /users/{id} — full replacement."""
        return self.put(f"/users/{user_id}", json=request.to_json())

    def delete_user(self, user_id: int) -> requests.Response:
        """DELETE /users/{id}."""
        return self.delete(f"/users/{user_id}")

    # ── Higher-Level Helpers ───────────────────────────────────────────────────

    def create_user_and_get_id(self, request: CreateUserRequest) -> int:
        """
        Create a user and return just the ID.

        Convenience for fixtures: user_id = client.create_user_and_get_id(...)
        """
        response = self.create_user(request)
        assert response.status_code == 201, (
            f"Expected 201 Created, got {response.status_code}: {response.text}"
        )
        return response.json()["id"]

    def get_all_users(self, status: Optional[str] = None) -> list[User]:
        """
        Fetch all users, handling pagination automatically.

        Use sparingly — full pagination traversal is slow.
        Better for small datasets (< 1000 users).
        """
        all_users: list[User] = []
        page = 1

        while True:
            response = self.list_users(page=page, per_page=100, status=status)
            parsed = UserListResponse.from_dict(response.json())
            all_users.extend(parsed.data)

            if len(all_users) >= parsed.total:
                break
            page += 1

        return all_users

    def wait_for_user_status(
        self,
        user_id: int,
        expected_status: str,
        max_wait: float = 30.0,
        poll_interval: float = 1.0,
    ) -> User:
        """
        Poll until user reaches expected status or timeout.

        Use when user state changes asynchronously (e.g., after email verification).
        """
        import time
        deadline = time.time() + max_wait

        while time.time() < deadline:
            response = self.get_user(user_id)
            user = User.from_dict(response.json())
            if user.status == expected_status:
                return user
            time.sleep(poll_interval)

        raise TimeoutError(
            f"User {user_id} did not reach status '{expected_status}' "
            f"within {max_wait}s. Last status: {user.status}"
        )

    # ── Unique Test Data Generation ────────────────────────────────────────────

    @staticmethod
    def unique_create_request(
        role: str = "user",
        status_hint: str = "active",
    ) -> CreateUserRequest:
        """
        Generate a CreateUserRequest with guaranteed-unique email.

        Use in tests to prevent duplicate-email conflicts across test runs
        or when tests run in parallel.
        """
        uid = uuid.uuid4().hex[:8]
        return CreateUserRequest(
            name=f"Test User {uid}",
            email=f"test-{uid}@example.com",
            role=role,
        )
