"""
Demonstrates: JSON Schema validation for API response testing.

Topics covered:
- jsonschema validate() usage
- Schema with required fields, types, formats, enums
- $ref for schema composition
- FormatChecker for email/date validation
- Schema stored in separate files
- Custom validation helper for pytest

Expected behavior:
- All examples run standalone
- Schema validation catches structural problems in API responses
"""

import json
import pytest
from pathlib import Path
from jsonschema import validate, ValidationError, FormatChecker, Draft7Validator
from jsonschema.exceptions import best_match
import requests

BASE_URL = "https://httpbin.org"


# ─── Schema Definitions ───────────────────────────────────────────────────────

# In a real project, these live in schemas/*.json files
USER_SCHEMA = {
    "$schema": "http://json-schema.org/draft-07/schema#",
    "type": "object",
    "required": ["id", "name", "email", "status", "created_at"],
    "properties": {
        "id": {
            "type": "integer",
            "minimum": 1,
            "description": "Unique user identifier"
        },
        "name": {
            "type": "string",
            "minLength": 1,
            "maxLength": 100
        },
        "email": {
            "type": "string",
            "format": "email"
        },
        "age": {
            "type": ["integer", "null"],   # Nullable field
            "minimum": 0,
            "maximum": 150
        },
        "status": {
            "type": "string",
            "enum": ["active", "inactive", "pending", "suspended"]
        },
        "role": {
            "type": "string",
            "enum": ["admin", "user", "viewer"],
            "default": "user"
        },
        "created_at": {
            "type": "string",
            "format": "date-time"
        },
        "tags": {
            "type": "array",
            "items": {"type": "string"},
            "uniqueItems": True,
            "maxItems": 20
        },
        "address": {
            "$ref": "#/$defs/Address"   # $ref to reusable definition
        }
    },
    "$defs": {
        "Address": {
            "type": "object",
            "required": ["city", "country"],
            "properties": {
                "street": {"type": ["string", "null"]},
                "city": {"type": "string"},
                "country": {
                    "type": "string",
                    "minLength": 2,
                    "maxLength": 2,
                    "pattern": "^[A-Z]{2}$"   # ISO 3166 country code
                },
                "postal_code": {"type": ["string", "null"]}
            },
            "additionalProperties": False
        }
    },
    "additionalProperties": False
}

USERS_LIST_SCHEMA = {
    "type": "object",
    "required": ["data", "meta"],
    "properties": {
        "data": {
            "type": "array",
            "items": {"$ref": "#/$defs/User"},
            "minItems": 0
        },
        "meta": {
            "type": "object",
            "required": ["total", "page", "per_page"],
            "properties": {
                "total": {"type": "integer", "minimum": 0},
                "page": {"type": "integer", "minimum": 1},
                "per_page": {"type": "integer", "minimum": 1, "maximum": 100},
                "next": {"type": ["string", "null"], "format": "uri"},
                "prev": {"type": ["string", "null"], "format": "uri"}
            }
        }
    },
    "$defs": {"User": USER_SCHEMA}
}

ERROR_SCHEMA = {
    "type": "object",
    "required": ["error"],
    "properties": {
        "error": {
            "type": "object",
            "required": ["code", "message"],
            "properties": {
                "code": {"type": "string"},
                "message": {"type": "string"},
                "details": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": ["field", "message"],
                        "properties": {
                            "field": {"type": "string"},
                            "message": {"type": "string"}
                        }
                    }
                }
            }
        }
    }
}


# ─── Validation Helper ────────────────────────────────────────────────────────

def assert_valid_schema(data: dict | list, schema: dict, label: str = "") -> None:
    """
    Assert that data conforms to schema.

    Provides better error messages than a bare validate() call:
    - Shows exactly which field failed
    - Shows the failing value
    - Shows which rule it violated

    Args:
        data: The data to validate (usually response.json())
        schema: JSON Schema dict
        label: Human-readable label for the validation (e.g., "GET /users response")
    """
    validator = Draft7Validator(schema, format_checker=FormatChecker())
    errors = list(validator.iter_errors(data))

    if errors:
        # best_match picks the most relevant error from nested schemas
        primary_error = best_match(errors)
        path = " → ".join(str(p) for p in primary_error.path) if primary_error.path else "root"

        failure_msg = (
            f"Schema validation failed{'for ' + label if label else ''}:\n"
            f"  Path: {path}\n"
            f"  Error: {primary_error.message}\n"
            f"  Failing value: {primary_error.instance!r}\n"
            f"\nAll errors:\n" +
            "\n".join(f"  - [{' → '.join(str(p) for p in e.path)}] {e.message}" for e in errors)
        )
        pytest.fail(failure_msg)


# ─── Tests ────────────────────────────────────────────────────────────────────

def test_valid_user_passes_schema():
    """
    Valid user data should pass schema validation.
    """
    valid_user = {
        "id": 1,
        "name": "Alice Smith",
        "email": "alice@example.com",
        "status": "active",
        "role": "admin",
        "created_at": "2024-01-15T10:30:00Z",
        "tags": ["admin", "verified"],
        "address": {
            "street": "123 Main St",
            "city": "London",
            "country": "GB",
            "postal_code": "EC1A 1BB"
        }
    }

    # Should not raise
    assert_valid_schema(valid_user, USER_SCHEMA, "valid user")


def test_missing_required_field_fails():
    """
    Missing required field should fail validation.
    """
    incomplete_user = {
        "id": 1,
        "name": "Alice",
        # "email" is missing — required!
        "status": "active",
        "created_at": "2024-01-15T10:30:00Z"
    }

    with pytest.raises(Exception) as exc_info:
        assert_valid_schema(incomplete_user, USER_SCHEMA)

    # Should mention the missing field
    assert "email" in str(exc_info.value).lower() or "required" in str(exc_info.value).lower()


def test_wrong_type_fails():
    """
    Wrong field type should fail validation.
    """
    user_with_wrong_types = {
        "id": "not_an_integer",    # Should be integer
        "name": 42,                 # Should be string
        "email": "alice@test.com",
        "status": "active",
        "created_at": "2024-01-15T10:30:00Z"
    }

    with pytest.raises(Exception):
        assert_valid_schema(user_with_wrong_types, USER_SCHEMA)


def test_invalid_enum_value_fails():
    """
    Enum violation should fail validation.
    """
    user_with_invalid_status = {
        "id": 1,
        "name": "Alice",
        "email": "alice@test.com",
        "status": "banned",          # Not in enum
        "created_at": "2024-01-15T10:30:00Z"
    }

    with pytest.raises(Exception) as exc_info:
        assert_valid_schema(user_with_invalid_status, USER_SCHEMA)
    assert "banned" in str(exc_info.value)


def test_format_validation_email():
    """
    Format validation: email format check.

    Note: format validation is NOT enabled by default in jsonschema.
    Must pass format_checker=FormatChecker() to validate().
    """
    user_with_bad_email = {
        "id": 1,
        "name": "Alice",
        "email": "not-valid-email",  # Should match email format
        "status": "active",
        "created_at": "2024-01-15T10:30:00Z"
    }

    with pytest.raises(Exception):
        assert_valid_schema(user_with_bad_email, USER_SCHEMA)

    # Without FormatChecker, this would PASS (format is advisory by default)
    try:
        validate(user_with_bad_email, USER_SCHEMA)  # No FormatChecker
        print("Without FormatChecker: email format NOT validated")
    except ValidationError:
        print("Without FormatChecker: other validation still works")


def test_nullable_field():
    """
    Nullable fields (type: ["string", "null"]) should accept null values.
    """
    user_with_null_age = {
        "id": 1,
        "name": "Alice",
        "email": "alice@test.com",
        "age": None,               # null is valid for nullable field
        "status": "active",
        "created_at": "2024-01-15T10:30:00Z"
    }

    # Should not raise — None/null is valid for "type": ["integer", "null"]
    assert_valid_schema(user_with_null_age, USER_SCHEMA)


def test_additional_properties_rejected():
    """
    additionalProperties: false — unknown fields rejected.
    """
    user_with_extra_fields = {
        "id": 1,
        "name": "Alice",
        "email": "alice@test.com",
        "status": "active",
        "created_at": "2024-01-15T10:30:00Z",
        "hacker_field": "injected",   # Not in schema
        "is_admin": True              # Not in schema
    }

    with pytest.raises(Exception) as exc_info:
        assert_valid_schema(user_with_extra_fields, USER_SCHEMA)
    assert "additional properties" in str(exc_info.value).lower() or \
           "hacker_field" in str(exc_info.value) or \
           "is_admin" in str(exc_info.value)


def test_schema_ref_validation():
    """
    Test $ref schema composition: address must match the Address sub-schema.
    """
    user_with_invalid_address = {
        "id": 1,
        "name": "Alice",
        "email": "alice@test.com",
        "status": "active",
        "created_at": "2024-01-15T10:30:00Z",
        "address": {
            "city": "London",
            "country": "GB ",  # Trailing space — fails pattern "^[A-Z]{2}$"
        }
    }

    with pytest.raises(Exception):
        assert_valid_schema(user_with_invalid_address, USER_SCHEMA)


def test_validate_api_response_structure():
    """
    Practical example: validate the structure of a real API response.

    Uses httpbin.org to get a predictable response, then validates its structure.
    """
    # httpbin.org /get returns a predictable structure
    response = requests.get(f"{BASE_URL}/get", params={"test": "value"})
    assert response.status_code == 200

    HTTPBIN_GET_SCHEMA = {
        "type": "object",
        "required": ["args", "headers", "url"],
        "properties": {
            "args": {"type": "object"},
            "headers": {"type": "object"},
            "url": {"type": "string", "format": "uri"},
            "origin": {"type": "string"},
        }
    }

    assert_valid_schema(response.json(), HTTPBIN_GET_SCHEMA, "GET /get response")


def test_schema_from_file():
    """
    In production: store schemas in .json files, not in test code.
    """
    # This demonstrates the pattern — in real code the file would exist
    schema_content = json.dumps(USER_SCHEMA, indent=2)
    schema_path = "/tmp/user_schema.json"

    with open(schema_path, "w") as f:
        f.write(schema_content)

    # Load from file
    with open(schema_path) as f:
        schema = json.load(f)

    valid_user = {
        "id": 1,
        "name": "Test User",
        "email": "test@example.com",
        "status": "active",
        "created_at": "2024-01-15T10:30:00Z"
    }

    assert_valid_schema(valid_user, schema, "User (from file)")


def test_multiple_errors_reported():
    """
    When multiple fields fail, all errors should be reported.
    """
    bad_user = {
        "id": -1,                    # minimum=1 violation
        "name": "",                  # minLength=1 violation
        "email": "not-email",        # format violation
        "status": "invalid",         # enum violation
        "created_at": "not-a-date"   # format violation
    }

    validator = Draft7Validator(USER_SCHEMA, format_checker=FormatChecker())
    errors = list(validator.iter_errors(bad_user))

    print(f"\nFound {len(errors)} validation errors:")
    for err in errors:
        path = " → ".join(str(p) for p in err.path) if err.path else "root"
        print(f"  [{path}] {err.message}")

    assert len(errors) >= 3  # Multiple violations detected


# ─── Standalone run ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=== Schema Validation Demo ===")

    valid = {
        "id": 1,
        "name": "Alice",
        "email": "alice@example.com",
        "status": "active",
        "created_at": "2024-01-15T10:30:00Z"
    }

    try:
        assert_valid_schema(valid, USER_SCHEMA, "valid user")
        print("✓ Valid user passed schema validation")
    except Exception as e:
        print(f"✗ Unexpected: {e}")

    invalid = {
        "id": "not-int",
        "name": "",
        "email": "bad-email",
        "status": "hacked"
    }

    try:
        assert_valid_schema(invalid, USER_SCHEMA, "invalid user")
        print("✗ Should have failed")
    except Exception as e:
        print(f"✓ Invalid user correctly rejected:\n{e}")
