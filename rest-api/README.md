# REST API Testing Learning Path

## Overview

This section covers REST API testing from an SDET interview perspective.  
Focus: deep understanding of HTTP, authentication flows, test design, and framework architecture.

---

## Learning Path

```
Foundation (know this cold):
  01 → 02 → 03 (HTTP, Headers, Auth)

Testing strategy:
  04 → 05 → 06 → 07 (REST principles, requests library, schema, test design)

Advanced topics:
  08 → 09 → 10 → 11 → 12 (contracts, frameworks, mocking, perf/security, best practices)
```

---

## Theory Files

| File | Topic | Key Interview Themes |
|------|-------|----------------------|
| [01-http-fundamentals.md](theory/01-http-fundamentals.md) | HTTP methods, idempotency, status codes | Safe vs idempotent, 4xx vs 5xx meaning |
| [02-headers-content-types.md](theory/02-headers-content-types.md) | Request/response headers, content negotiation | Content-Type vs Accept, caching headers |
| [03-authentication.md](theory/03-authentication.md) | Basic, Bearer, OAuth2, API keys | OAuth2 flows, token refresh, PKCE |
| [04-rest-principles.md](theory/04-rest-principles.md) | REST vs RESTful, HATEOAS, Richardson model | Statelessness, uniform interface |
| [05-requests-library.md](theory/05-requests-library.md) | Sessions, timeouts, retries, hooks | Connection pooling, SSL verification |
| [06-json-schema-validation.md](theory/06-json-schema-validation.md) | JSON Schema, validation strategies | Schema evolution, optional vs required |
| [07-api-test-design.md](theory/07-api-test-design.md) | Test categories, equivalence partitioning | Positive/negative/boundary/destructive |
| [08-contract-testing.md](theory/08-contract-testing.md) | Pact, consumer-driven contracts | Consumer vs provider, pact broker |
| [09-api-framework-design.md](theory/09-api-framework-design.md) | Layered framework, client classes | BaseClient, response wrappers, fixtures |
| [10-mocking-stubbing.md](theory/10-mocking-stubbing.md) | responses, pytest-mock, WireMock | When to mock, mock vs stub vs spy |
| [11-performance-security.md](theory/11-performance-security.md) | Load testing, OWASP API Top 10 | Locust basics, injection, auth bypass |
| [12-best-practices.md](theory/12-best-practices.md) | Anti-patterns, CI integration | Test isolation, retry design, reporting |

---

## Example Files

| File | Demonstrates |
|------|-------------|
| [01_basic_requests.py](examples/01_basic_requests.py) | GET, POST, PUT, DELETE with full response inspection |
| [02_sessions_auth.py](examples/02_sessions_auth.py) | Session management, Basic Auth, Bearer tokens |
| [03_retry_timeout.py](examples/03_retry_timeout.py) | Timeout handling, retry with exponential backoff |
| [04_json_schema_validation.py](examples/04_json_schema_validation.py) | jsonschema library, custom validators |
| [05_file_upload.py](examples/05_file_upload.py) | Multipart form uploads, binary upload |
| [06_oauth2_flow.py](examples/06_oauth2_flow.py) | Client credentials flow, token refresh simulation |
| [07_api_framework/](examples/07_api_framework/) | Full layered API test framework |
| [08_pytest_api_tests.py](examples/08_pytest_api_tests.py) | Complete pytest API test suite with fixtures |

---

## Key Concepts to Know Cold

1. The difference between **safe** and **idempotent** HTTP methods
2. When to use `401 Unauthorized` vs `403 Forbidden`
3. How OAuth2 Client Credentials vs Authorization Code flow differ
4. What JSON Schema `$ref` is and why it matters for large schemas
5. The difference between a **mock** and a **stub** (Meszaros definition)
6. Why contract testing solves problems that integration testing doesn't
7. How `requests.Session` improves performance via connection pooling
