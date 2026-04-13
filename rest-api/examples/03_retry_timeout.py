"""
Demonstrates: Timeout configuration, retry logic, and error handling.

Topics covered:
- Connect timeout vs read timeout
- Retry with urllib3's Retry class
- Retry with tenacity (custom conditions)
- Exponential backoff calculation
- When NOT to retry (POST, 4xx errors)

Expected behavior:
- Demonstrates patterns with httpbin.org
- timeout-based tests use httpbin /delay endpoint
"""

import time
import pytest
import requests
from requests.adapters import HTTPAdapter
from requests.exceptions import (
    ConnectTimeout, ReadTimeout, ConnectionError, RetryError, Timeout
)
from urllib3.util.retry import Retry
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    wait_fixed,
    retry_if_exception_type,
    retry_if_result,
    before_sleep_log,
    RetryError as TenacityRetryError,
)
import logging

logger = logging.getLogger(__name__)
BASE_URL = "https://httpbin.org"


# ─── 1. Timeout Configuration ────────────────────────────────────────────────

def test_connect_timeout():
    """
    Connect timeout: max time to establish TCP connection.

    Use a non-routable IP to trigger connect timeout.
    10.255.255.1 is a valid but unreachable address (typically).
    """
    try:
        requests.get("http://10.255.255.1", timeout=(0.1, 30))
        assert False, "Should have timed out"
    except (ConnectTimeout, ConnectionError):
        print("Connect timeout triggered as expected")
    except Exception as e:
        print(f"Other connection error: {type(e).__name__}: {e}")


def test_read_timeout():
    """
    Read timeout: max time between bytes received from server.

    httpbin.org/delay/{N} waits N seconds before responding.
    Setting read_timeout=1 with delay=5 will trigger ReadTimeout.
    """
    try:
        # delay=5 but we only wait 1 second for data
        requests.get(f"{BASE_URL}/delay/5", timeout=(5, 1))
        assert False, "Should have timed out"
    except ReadTimeout:
        print("Read timeout triggered: server took too long to respond")
    except Timeout:
        print("General timeout triggered")


def test_request_completes_within_timeout():
    """
    Positive case: request completes before timeout.
    """
    # delay=1, timeout=10 — should complete fine
    response = requests.get(f"{BASE_URL}/delay/1", timeout=(5, 10))
    assert response.status_code == 200
    assert response.elapsed.total_seconds() >= 1  # Took at least 1 second


def test_timeout_tuple_vs_single_value():
    """
    Demonstrates the difference between timeout=5 and timeout=(3, 10).

    Single value: same timeout for both connect and read.
    Tuple: (connect_timeout, read_timeout) — recommended.
    """
    # Single value (applies to BOTH connect and read)
    response = requests.get(f"{BASE_URL}/get", timeout=10)
    assert response.status_code == 200

    # Tuple — different values for connect vs read
    # connect=3: give up if TCP not established in 3s
    # read=10: give up if server stops sending for 10s
    response = requests.get(f"{BASE_URL}/get", timeout=(3, 10))
    assert response.status_code == 200


# ─── 2. urllib3 Retry ─────────────────────────────────────────────────────────

def create_retry_session(
    total_retries: int = 3,
    backoff_factor: float = 0.5,
    status_forcelist: tuple = (500, 502, 503, 504),
    allowed_methods: tuple = ("GET", "HEAD", "OPTIONS", "PUT", "DELETE"),
) -> requests.Session:
    """
    Create a session with automatic retry on transient failures.

    Backoff timing with backoff_factor=0.5:
    - Attempt 1: immediate
    - Attempt 2: 0.5s wait (0.5 * 2^0 = 0.5)
    - Attempt 3: 1.0s wait (0.5 * 2^1 = 1.0)
    - Attempt 4: 2.0s wait (0.5 * 2^2 = 2.0)

    IMPORTANT: POST is NOT in allowed_methods by default.
    Auto-retrying POST could create duplicate records.
    """
    retry_strategy = Retry(
        total=total_retries,
        read=total_retries,
        connect=total_retries,
        backoff_factor=backoff_factor,
        status_forcelist=status_forcelist,
        allowed_methods=frozenset(allowed_methods),  # frozenset for urllib3 3.x
        raise_on_status=False,  # Don't raise on status — we handle it ourselves
    )

    adapter = HTTPAdapter(max_retries=retry_strategy)
    session = requests.Session()
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session


def test_session_with_retry_on_500():
    """
    Session-level retry: automatically retries on 500 responses.

    Note: httpbin.org/status/500 reliably returns 500.
    In a real scenario, transient 500s happen intermittently.
    """
    session = create_retry_session(total_retries=2, backoff_factor=0.1)

    try:
        response = session.get(f"{BASE_URL}/status/500")
        # After retries exhausted, raises RetryError or returns last response
        print(f"Final status after retries: {response.status_code}")
    except RetryError:
        print("All retries exhausted — RetryError raised")


def test_retry_not_applied_to_4xx():
    """
    4xx errors are client errors — retrying won't help.
    status_forcelist should only contain 5xx codes.
    """
    session = create_retry_session(
        total_retries=3,
        status_forcelist=(500, 502, 503),  # 404 NOT in list
        backoff_factor=0.1
    )

    # 404 should NOT be retried — it's a permanent client error
    start = time.time()
    response = session.get(f"{BASE_URL}/status/404")
    elapsed = time.time() - start

    assert response.status_code == 404
    # Should complete quickly (no retries for 404)
    assert elapsed < 2, f"404 should not be retried, but took {elapsed:.2f}s"


# ─── 3. Tenacity Retry — More Flexible ────────────────────────────────────────

@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=10),
    retry=retry_if_exception_type(requests.exceptions.Timeout),
    reraise=True,
)
def get_with_timeout_retry(url: str, **kwargs) -> requests.Response:
    """
    GET request that retries on Timeout, with exponential backoff.

    Exponential backoff: 1s, 2s, 4s, 8s, ...
    multiplier * 2^attempt, capped at max.
    """
    return requests.get(url, timeout=(3, 5), **kwargs)


@retry(
    stop=stop_after_attempt(4),
    wait=wait_exponential(multiplier=0.5, min=0.5, max=5),
    retry=retry_if_result(lambda response: response.status_code in (429, 503)),
    before_sleep=lambda retry_state: print(
        f"Retrying... attempt {retry_state.attempt_number}, "
        f"cause: {retry_state.outcome.result().status_code}"
    ),
    reraise=False,
)
def get_with_rate_limit_retry(url: str, **kwargs) -> requests.Response:
    """
    GET request that retries on 429 (rate limit) and 503 (service unavailable).

    On 429, the server often includes Retry-After — in practice you'd parse that.
    """
    return requests.get(url, timeout=(3, 10), **kwargs)


def test_tenacity_retry_on_timeout():
    """
    Demonstrate tenacity retry on slow endpoints.
    This test uses a short delay that should succeed.
    """
    response = get_with_timeout_retry(f"{BASE_URL}/delay/1")
    assert response.status_code == 200


# ─── 4. Manual Retry with Exponential Backoff ────────────────────────────────

def retry_with_backoff(
    request_fn,
    max_attempts: int = 3,
    initial_delay: float = 1.0,
    backoff_multiplier: float = 2.0,
    retryable_statuses: tuple = (429, 500, 502, 503, 504),
):
    """
    Manual retry implementation — use when you need full control.

    Shows the logic that tenacity/urllib3 handle for you:
    - Track attempt count
    - Exponential delay between attempts
    - Only retry on specific status codes
    """
    delay = initial_delay
    last_response = None

    for attempt in range(1, max_attempts + 1):
        try:
            response = request_fn()
            last_response = response

            if response.status_code not in retryable_statuses:
                return response  # Success or permanent error — don't retry

            if attempt < max_attempts:
                print(f"Attempt {attempt} returned {response.status_code}. "
                      f"Retrying in {delay:.1f}s...")
                time.sleep(delay)
                delay *= backoff_multiplier

        except requests.exceptions.Timeout as e:
            if attempt == max_attempts:
                raise
            print(f"Attempt {attempt} timed out. Retrying in {delay:.1f}s...")
            time.sleep(delay)
            delay *= backoff_multiplier

    return last_response  # Return last response after all retries


def test_manual_retry():
    """Demonstrate the manual retry pattern."""
    call_count = 0

    def make_request():
        nonlocal call_count
        call_count += 1
        return requests.get(f"{BASE_URL}/get", timeout=(3, 10))

    response = retry_with_backoff(make_request, max_attempts=2, initial_delay=0.1)
    assert response.status_code == 200
    assert call_count == 1  # Succeeded on first try — only 1 call


# ─── 5. Handling Retry-After Header ──────────────────────────────────────────

def get_with_retry_after(url: str, max_attempts: int = 3) -> requests.Response:
    """
    Respect Retry-After header from 429 responses.

    The server tells us exactly how long to wait — we should honor it.
    """
    for attempt in range(max_attempts):
        response = requests.get(url, timeout=(3, 10))

        if response.status_code != 429:
            return response

        # Parse Retry-After (seconds or HTTP date)
        retry_after = response.headers.get("Retry-After", "1")
        try:
            wait_seconds = int(retry_after)
        except ValueError:
            # It's an HTTP date format
            wait_seconds = 5  # Default if we can't parse

        print(f"Rate limited. Waiting {wait_seconds}s before retry {attempt + 1}...")
        time.sleep(wait_seconds)

    return response  # Return final response (429) after exhausting retries


# ─── Standalone run ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=== Timeout Demo ===")
    try:
        r = requests.get(f"{BASE_URL}/delay/3", timeout=(5, 1))  # Read timeout = 1s
    except ReadTimeout:
        print("ReadTimeout: server took > 1s to respond")

    print("\n=== Retry Session Demo ===")
    session = create_retry_session(total_retries=2, backoff_factor=0.1)
    r = session.get(f"{BASE_URL}/get")
    print(f"Status: {r.status_code} (no retry needed)")

    print("\n=== Manual Retry Demo ===")
    response = retry_with_backoff(
        lambda: requests.get(f"{BASE_URL}/get", timeout=(3, 10)),
        max_attempts=3,
        initial_delay=0.1
    )
    print(f"Final status: {response.status_code}")
