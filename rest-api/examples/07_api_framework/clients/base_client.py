"""
BaseClient: Foundation for all service-specific API clients.

Responsibilities:
- Session lifecycle (create, configure, close)
- Common headers (Accept, Content-Type, correlation IDs)
- Timeout defaults
- Logging: request + response details
- Error normalization: raise APIError for 4xx/5xx
- Schema validation on every response (optional)
- Response timing assertions (optional)

This class is NOT instantiated directly. Each service has its own client
that inherits from BaseClient (e.g., UserClient, OrderClient).
"""

import logging
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Optional

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logger = logging.getLogger(__name__)


@dataclass
class APIError(Exception):
    """
    Raised when the API returns a 4xx or 5xx response.

    Carries the full response so tests can assert on status code and body.
    """
    status_code: int
    message: str
    response: requests.Response
    request_id: Optional[str] = None

    def __str__(self) -> str:
        return (
            f"APIError {self.status_code}: {self.message}"
            f"{' (request_id=' + self.request_id + ')' if self.request_id else ''}"
        )


@dataclass
class ClientConfig:
    """Configuration for BaseClient."""
    base_url: str
    timeout: tuple[float, float] = (5.0, 30.0)   # (connect, read)
    max_retries: int = 3
    retry_backoff: float = 0.5
    retry_status_codes: tuple[int, ...] = (429, 500, 502, 503, 504)
    default_headers: dict[str, str] = field(default_factory=dict)
    log_requests: bool = True
    raise_on_error: bool = True


class BaseClient:
    """
    Abstract HTTP client. Inherit to create service-specific clients.

    Usage:
        class UserClient(BaseClient):
            def get_user(self, user_id: int) -> dict:
                return self.get(f"/users/{user_id}").json()

        client = UserClient(ClientConfig(base_url="https://api.example.com"))
        user = client.get_user(42)
    """

    def __init__(self, config: ClientConfig, auth=None):
        self._config = config
        self._session = self._create_session(auth)

    def _create_session(self, auth=None) -> requests.Session:
        """Configure session with retry, auth, and default headers."""
        session = requests.Session()

        # Retry strategy — only for idempotent methods + transient errors
        retry = Retry(
            total=self._config.max_retries,
            read=self._config.max_retries,
            connect=self._config.max_retries,
            backoff_factor=self._config.retry_backoff,
            status_forcelist=frozenset(self._config.retry_status_codes),
            allowed_methods=frozenset({"GET", "HEAD", "OPTIONS", "PUT", "DELETE"}),
            raise_on_status=False,
        )
        adapter = HTTPAdapter(max_retries=retry)
        session.mount("https://", adapter)
        session.mount("http://", adapter)

        # Default headers — applied to every request
        session.headers.update({
            "Accept": "application/json",
            "Content-Type": "application/json",
        })
        session.headers.update(self._config.default_headers)

        if auth:
            session.auth = auth

        return session

    # ── Core HTTP Methods ──────────────────────────────────────────────────────

    def get(self, path: str, **kwargs) -> requests.Response:
        return self._request("GET", path, **kwargs)

    def post(self, path: str, **kwargs) -> requests.Response:
        return self._request("POST", path, **kwargs)

    def put(self, path: str, **kwargs) -> requests.Response:
        return self._request("PUT", path, **kwargs)

    def patch(self, path: str, **kwargs) -> requests.Response:
        return self._request("PATCH", path, **kwargs)

    def delete(self, path: str, **kwargs) -> requests.Response:
        return self._request("DELETE", path, **kwargs)

    # ── Internal Request Logic ─────────────────────────────────────────────────

    def _request(self, method: str, path: str, **kwargs) -> requests.Response:
        """
        Execute HTTP request with logging, timing, and error handling.

        Adds X-Correlation-ID to every request for traceability.
        """
        url = self._build_url(path)
        correlation_id = str(uuid.uuid4())

        # Inject correlation ID into request headers
        headers = kwargs.pop("headers", {})
        headers["X-Correlation-ID"] = correlation_id

        timeout = kwargs.pop("timeout", self._config.timeout)

        start = time.perf_counter()

        if self._config.log_requests:
            logger.debug(
                "→ %s %s [%s] params=%s",
                method, url, correlation_id[:8],
                kwargs.get("params", {})
            )

        try:
            response = self._session.request(
                method, url, headers=headers, timeout=timeout, **kwargs
            )
        except requests.exceptions.Timeout as exc:
            logger.error("Timeout: %s %s after %.2fs", method, url, time.perf_counter() - start)
            raise

        elapsed = time.perf_counter() - start

        if self._config.log_requests:
            logger.debug(
                "← %s %s [%s] %.3fs",
                response.status_code, url, correlation_id[:8], elapsed
            )

        if self._config.raise_on_error and not response.ok:
            self._raise_api_error(response, correlation_id)

        return response

    def _build_url(self, path: str) -> str:
        """Construct full URL from base_url and path."""
        base = self._config.base_url.rstrip("/")
        path = path if path.startswith("/") else f"/{path}"
        return f"{base}{path}"

    def _raise_api_error(self, response: requests.Response, correlation_id: str) -> None:
        """
        Convert a 4xx/5xx response into a structured APIError.

        Tries to extract the error message from the response body.
        Falls back to the HTTP reason phrase if body isn't JSON.
        """
        try:
            body = response.json()
            # Handle common error body shapes
            if "error" in body:
                err = body["error"]
                message = err.get("message", str(err)) if isinstance(err, dict) else str(err)
            elif "message" in body:
                message = body["message"]
            elif "detail" in body:
                message = body["detail"]
            else:
                message = str(body)
        except Exception:
            message = response.text or response.reason

        raise APIError(
            status_code=response.status_code,
            message=message,
            response=response,
            request_id=correlation_id,
        )

    def close(self) -> None:
        """Release the underlying connection pool."""
        self._session.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
