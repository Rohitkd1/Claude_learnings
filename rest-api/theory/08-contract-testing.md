# 08 — Contract Testing with Pact

## What Interviewers Ask

- "What is consumer-driven contract testing? How is it different from integration testing?"
- "What problem does Pact solve?"
- "What is the difference between the consumer and the provider in Pact?"
- "What is a Pact Broker?"

---

## The Integration Testing Problem

In microservices, Service A (consumer) calls Service B (provider). Integration tests verify they work together. But:

```
Problem 1: Integration tests require BOTH services to run simultaneously
Problem 2: If Service B changes its API, Service A's tests fail in CI
           — but when? After deploying B, before deploying A → production outage
Problem 3: Slow: spin up both services, run integration suite, tear down

Timeline of failure without contract testing:
  Mon: Service B dev changes response structure
  Wed: Service B deployed to production
  Thu: Service A tests (in CI) catch the incompatibility
  Fri: Scramble to fix Service A
```

---

## Contract Testing to the Rescue

A **contract** is a formalized agreement about how two services communicate.

```
Consumer-driven contract testing:
1. Consumer (Service A) writes tests that define what it expects from the provider
2. These tests generate a "pact" (the contract document)
3. Provider (Service B) verifies its implementation against all consumer pacts
4. Either side can verify the contract independently — no running both services

Timeline with contract testing:
  Mon: Service B dev changes response structure
  Mon: Service B's Pact verification fails → change caught immediately
  Mon: Developer fixes before breaking anyone
```

---

## Pact Core Concepts

```
CONSUMER: The service that makes the API call (reads/uses the response)
PROVIDER: The service that exposes the API (serves the response)
PACT:     A JSON file describing interactions between a consumer and provider
PACT BROKER: Shared server that stores and distributes pacts
```

---

## Writing a Pact Test (Consumer Side)

```python
# tests/test_user_consumer.py
import pytest
from pact import Consumer, Provider, Like, EachLike, Term

# Define the pact relationship
pact = Consumer("UserService").has_pact_with(
    Provider("AuthService"),
    pact_dir="./pacts",
    version="1.0.0"
)

@pytest.fixture(scope="module")
def mock_provider():
    """Start a mock provider that returns what we define, then verify."""
    pact.start_service()
    yield
    pact.stop_service()

def test_get_user_returns_expected_structure(mock_provider):
    """
    Define what UserService expects from AuthService.

    When UserService calls GET /users/1, it expects:
    - Status 200
    - JSON body with id, name, email (types matter, not specific values)
    """
    (pact
     .given("user with ID 1 exists")          # Provider state
     .upon_receiving("a request for user 1")   # Description
     .with_request(
         method="GET",
         path="/users/1",
         headers={"Authorization": Term(r"Bearer .+", "Bearer test_token")}
     )
     .will_respond_with(
         status=200,
         headers={"Content-Type": "application/json"},
         body={
             "id": Like(1),           # Any integer (not specifically 1)
             "name": Like("Alice"),   # Any string
             "email": Like("alice@example.com"),  # Any string
             "status": Term(r"^(active|inactive|pending)$", "active")  # Regex match
         }
     ))

    # Now make the actual call to the MOCK provider
    import requests
    response = requests.get(
        f"{pact.uri}/users/1",
        headers={"Authorization": "Bearer test_token"}
    )

    # Verify the consumer code handles the response correctly
    assert response.status_code == 200
    user = response.json()
    assert "id" in user
    assert "name" in user
    assert "email" in user

    # The interaction is verified against the pact
    pact.verify()

def test_get_nonexistent_user_returns_404(mock_provider):
    """Define consumer expectations for the error case."""
    (pact
     .given("user with ID 999 does not exist")
     .upon_receiving("a request for nonexistent user 999")
     .with_request(method="GET", path="/users/999")
     .will_respond_with(
         status=404,
         body={"error": Like("User not found")}
     ))

    response = requests.get(f"{pact.uri}/users/999")
    assert response.status_code == 404
    pact.verify()
```

---

## Pact Matchers

```python
from pact import Like, EachLike, Term, Format

# Like: any value of the same type
Like(42)          # Any integer
Like("Alice")     # Any string
Like(True)        # Any boolean
Like({"key": "value"})  # Any object (same keys, any values of same type)

# EachLike: array with at least one element matching the template
EachLike({"id": Like(1), "name": Like("Alice")})
# → any array where each item has an integer "id" and string "name"
EachLike(Like("tag"), minimum=0)  # Array of strings, min length 0

# Term: regex pattern
Term(r"\d{4}-\d{2}-\d{2}", "2024-01-15")  # Date format
Term(r"^(admin|user|viewer)$", "admin")    # Enum
Term(r"Bearer .+", "Bearer eyJ...")        # Bearer token format

# Real example — complex response
EXPECTED_USER = {
    "id": Like(1),
    "name": Like("Alice Smith"),
    "email": Term(r".+@.+\..+", "alice@example.com"),
    "status": Term(r"^(active|inactive)$", "active"),
    "created_at": Term(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", "2024-01-15T10:30:00Z"),
    "tags": EachLike("admin", minimum=0),
    "address": Like({
        "city": Like("London"),
        "country": Term(r"^[A-Z]{2}$", "GB")
    })
}
```

---

## Provider Verification

```python
# In the AuthService (provider) test suite
from pact import Verifier

def test_provider_verifies_consumer_contracts():
    """
    Verify that AuthService fulfills all consumer contracts.

    This runs against a real running instance of AuthService.
    """
    verifier = Verifier(
        provider="AuthService",
        provider_base_url="http://localhost:8000"  # Running provider
    )

    output, _ = verifier.verify_with_broker(
        broker_url="https://my-pact-broker.example.com",
        broker_username="user",
        broker_password="pass",
        provider_states_setup_url="http://localhost:8000/pact/setup",  # Sets up data fixtures
        enable_pending=True,
    )
    assert output == 0, "Provider verification failed — breaking consumer contracts"


# Provider state handler (in the provider's test setup)
# This endpoint is called by Pact to set up the required state
from flask import Flask, request, jsonify

app = Flask(__name__)

@app.route("/pact/setup", methods=["POST"])
def setup_provider_state():
    """Set up test data based on the consumer's 'given' clause."""
    state = request.json.get("state")
    
    match state:
        case "user with ID 1 exists":
            # Create a test user with ID 1 in the test database
            db.create_user(id=1, name="Test User", email="test@example.com")
        case "user with ID 999 does not exist":
            # Ensure no user with ID 999 exists
            db.delete_user_if_exists(id=999)
        case _:
            pass  # Unknown state — may be fine for some interactions

    return jsonify({"state": state}), 200
```

---

## Pact Broker

```bash
# Run Pact Broker locally with Docker
docker run -d \
  --name pact-broker \
  -p 9292:9292 \
  -e PACT_BROKER_DATABASE_URL=sqlite:////tmp/pact_broker.sqlite3 \
  pactfoundation/pact-broker

# Open UI: http://localhost:9292

# Publish pacts (run after consumer tests)
pact-broker publish ./pacts \
  --consumer-app-version=1.0.0 \
  --broker-base-url=http://localhost:9292

# Check if safe to deploy (can-i-deploy)
pact-broker can-i-deploy \
  --pacticipant=UserService \
  --version=1.0.0 \
  --to-environment=production \
  --broker-base-url=http://localhost:9292
```

---

## CI/CD Integration

```yaml
# .github/workflows/contract-tests.yml

# Consumer CI:
consumer-contract-tests:
  steps:
    - run: pytest tests/test_consumer.py -v    # Generates pacts/ directory
    - name: Publish pacts
      run: |
        pact-broker publish ./pacts \
          --consumer-app-version=${{ github.sha }} \
          --broker-base-url=${{ secrets.PACT_BROKER_URL }} \
          --broker-token=${{ secrets.PACT_BROKER_TOKEN }}

# Provider CI:
provider-contract-tests:
  steps:
    - name: Start service
      run: docker-compose up -d auth-service
    - run: pytest tests/test_provider_verification.py
    - name: Can I deploy?
      run: |
        pact-broker can-i-deploy \
          --pacticipant=AuthService \
          --version=${{ github.sha }} \
          --to-environment=production
```

---

## Contract Testing vs Integration Testing

| Aspect | Integration Testing | Contract Testing |
|--------|-------------------|-----------------|
| Both services needed | Yes | No |
| Speed | Slow (minutes) | Fast (seconds) |
| Catches provider breaking changes | After deployment | Immediately |
| Catches consumer assumption errors | Sometimes | Yes |
| Test isolation | Low | High |
| Setup complexity | High | Medium |
| Best for | Full workflow testing | API contract enforcement |

---

## Gotchas & Common Mistakes

| Mistake | Impact | Fix |
|---------|--------|-----|
| Using exact values instead of matchers | Pact breaks when test data changes | Use `Like()` for dynamic values |
| Consumer testing too much provider behavior | Couples consumer to provider internals | Test only what the consumer actually uses |
| No provider state setup | Interactions fail due to missing data | Implement provider state endpoint |
| Not running pact verification on every PR | Breaking changes merge undetected | Add pact verification to provider CI |
| Ignoring pending pacts | Pending pacts become blocking | Review and activate pacts regularly |

---

## Interview Questions on This Topic

**Q1: What problem does consumer-driven contract testing solve?**  
A: In microservices, services evolve independently. Integration testing only catches API incompatibilities after deployment. Consumer-driven contract testing lets each service verify compatibility independently and immediately — the consumer defines what it expects, the provider verifies it can fulfill that expectation before changes are merged. This shifts the detection of breaking changes from deployment time to development time.

**Q2: What is the difference between a consumer and a provider in Pact?**  
A: The consumer is the service that makes the HTTP request and depends on the response. The provider is the service that serves the response. A service can be both — it consumes other services and provides an API to yet others. The pact file (contract) is generated from consumer tests and verified by the provider.

**Q3: Why use matchers like `Like()` instead of exact values in Pact?**  
A: Exact values create brittle pacts that break when test data changes. `Like(1)` says "any integer" — the type matters, not the value. This correctly models the consumer's actual expectations: the consumer doesn't care if the user ID is 1 or 12345, only that it's an integer. Using exact values over-constrains the provider unnecessarily.

**Q4: What is `can-i-deploy` in the Pact ecosystem?**  
A: A CLI command that queries the Pact Broker to determine if it's safe to deploy a specific version of a service to an environment. It checks whether all consumer pacts for this provider are verified, and whether all providers the consumer depends on have verified the consumer's pacts. It prevents deploying when the deployment would break existing integrations.
