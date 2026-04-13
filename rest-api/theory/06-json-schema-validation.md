# 06 — JSON Schema Validation

## What Interviewers Ask

- "How do you validate an API response structure?"
- "What is JSON Schema and how does it differ from just asserting field values?"
- "How do you handle optional fields in schema validation?"
- "What is `$ref` in JSON Schema?"

---

## Why Schema Validation?

Field-by-field assertions test values. Schema validation tests **structure**.

```python
# Field assertion — tests this specific response
assert response.json()["name"] == "Alice"
assert response.json()["age"] == 30

# Schema validation — tests that ANY response conforms to the contract
# Catches: missing required fields, wrong types, extra unexpected fields,
#          format violations, value constraints
validate_schema(response.json(), USER_SCHEMA)
```

Schema validation is your contract test at the HTTP level — it catches:
- Missing required fields (e.g., a refactor removed `id` from response)
- Wrong field types (e.g., `age` returned as string instead of integer)
- Empty required arrays
- Invalid enum values
- Format violations (email without @, date in wrong format)

---

## JSON Schema Fundamentals

```python
from jsonschema import validate, ValidationError

# Simple schema for a user object
USER_SCHEMA = {
    "type": "object",
    "required": ["id", "name", "email", "created_at"],    # These fields MUST be present
    "properties": {
        "id": {
            "type": "integer",
            "minimum": 1
        },
        "name": {
            "type": "string",
            "minLength": 1,
            "maxLength": 100
        },
        "email": {
            "type": "string",
            "format": "email"   # Validated against email format
        },
        "age": {
            "type": ["integer", "null"],  # Nullable integer
            "minimum": 0,
            "maximum": 150
        },
        "status": {
            "type": "string",
            "enum": ["active", "inactive", "pending"]  # Only these values allowed
        },
        "created_at": {
            "type": "string",
            "format": "date-time"  # ISO 8601 format
        },
        "tags": {
            "type": "array",
            "items": {"type": "string"},
            "minItems": 0,
            "uniqueItems": True
        },
        "address": {
            "type": "object",
            "properties": {
                "street": {"type": "string"},
                "city": {"type": "string"},
                "country": {"type": "string", "minLength": 2, "maxLength": 2}
            },
            "required": ["city", "country"]
        }
    },
    "additionalProperties": False  # No extra fields allowed
}

# Valid data passes
valid_user = {
    "id": 1,
    "name": "Alice Smith",
    "email": "alice@example.com",
    "status": "active",
    "created_at": "2024-01-15T10:30:00Z",
    "tags": ["admin", "verified"],
    "address": {"city": "London", "country": "GB"}
}
validate(instance=valid_user, schema=USER_SCHEMA)  # Passes silently

# Invalid data raises ValidationError
invalid_user = {
    "id": "not_an_integer",  # Wrong type
    "name": "",               # minLength violation
    "email": "not-an-email", # format violation
    "status": "banned",       # Not in enum
    "created_at": "2024-01-15"  # Missing time component
}
try:
    validate(instance=invalid_user, schema=USER_SCHEMA)
except ValidationError as e:
    print(f"Validation failed: {e.message}")
    print(f"Failed at: {list(e.path)}")  # e.g., ['id']
```

---

## Schema for Collections

```python
USERS_LIST_SCHEMA = {
    "type": "object",
    "required": ["data", "meta"],
    "properties": {
        "data": {
            "type": "array",
            "items": USER_SCHEMA,  # Each item must be a valid user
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
                "prev": {"type": ["string", "null"], "format": "uri"},
            }
        }
    }
}
```

---

## `$ref` — Schema Composition

`$ref` lets you reuse schema definitions, avoiding duplication.

```python
FULL_SCHEMA = {
    "$defs": {
        "Address": {
            "type": "object",
            "required": ["city", "country"],
            "properties": {
                "street": {"type": "string"},
                "city": {"type": "string"},
                "country": {"type": "string", "minLength": 2, "maxLength": 2}
            }
        },
        "User": {
            "type": "object",
            "required": ["id", "name", "email"],
            "properties": {
                "id": {"type": "integer"},
                "name": {"type": "string"},
                "email": {"type": "string", "format": "email"},
                "home_address": {"$ref": "#/$defs/Address"},   # Reuse Address
                "work_address": {"$ref": "#/$defs/Address"},   # Same schema, different field
            }
        },
        "Company": {
            "type": "object",
            "required": ["name", "address"],
            "properties": {
                "name": {"type": "string"},
                "address": {"$ref": "#/$defs/Address"},  # Reuse Address in Company too
                "employees": {
                    "type": "array",
                    "items": {"$ref": "#/$defs/User"}   # List of Users
                }
            }
        }
    }
}

# Validate a company against the schema
from jsonschema import validate
import jsonschema

validate(
    instance=company_data,
    schema={"$ref": "#/$defs/Company", **FULL_SCHEMA}
)
```

---

## Partial Schema Validation (Flexible)

Sometimes you want to validate a subset of fields, or allow additional properties.

```python
from jsonschema import validate

# Validate only specific fields (don't care about extras)
MINIMAL_USER_SCHEMA = {
    "type": "object",
    "required": ["id", "name"],  # Only check these two are present and correct
    "properties": {
        "id": {"type": "integer", "minimum": 1},
        "name": {"type": "string", "minLength": 1}
    }
    # No "additionalProperties: false" — allows any other fields
}

# Validate only types, not values (structure only)
STRUCTURE_ONLY_SCHEMA = {
    "type": "object",
    "properties": {
        "id": {"type": "integer"},
        "name": {"type": "string"},
        "active": {"type": "boolean"},
    }
}
```

---

## Schema Validation as a pytest Helper

```python
# conftest.py or utils/schema_validator.py
import json
from pathlib import Path
from jsonschema import validate, ValidationError
import pytest

def load_schema(schema_name: str) -> dict:
    """Load a JSON Schema from the schemas/ directory."""
    schema_path = Path(__file__).parent / "schemas" / f"{schema_name}.json"
    return json.loads(schema_path.read_text())


def assert_schema(data: dict | list, schema_name: str) -> None:
    """Assert data conforms to a named schema. Raises on failure with clear message."""
    schema = load_schema(schema_name)
    try:
        validate(instance=data, schema=schema)
    except ValidationError as e:
        path = " → ".join(str(p) for p in e.path) if e.path else "root"
        pytest.fail(
            f"Schema validation failed at '{path}':\n"
            f"  Message: {e.message}\n"
            f"  Failed value: {e.instance!r}\n"
            f"  Schema rule: {e.schema}"
        )


# Usage in tests
def test_get_user_response_structure(api_client):
    response = api_client.get("/users/1")
    assert response.status_code == 200
    assert_schema(response.json(), "user")  # Validates against schemas/user.json
```

---

## Schema Validation with `fastjsonschema` (Faster)

```python
import fastjsonschema

# Pre-compile the schema (10-50x faster than jsonschema for repeated validation)
validate_user = fastjsonschema.compile(USER_SCHEMA)

# Use in tests
try:
    validate_user(user_data)
except fastjsonschema.JsonSchemaValueException as e:
    print(f"Validation failed: {e.message}")
    print(f"Definition: {e.definition}")
```

---

## Schema from OpenAPI Spec

Real-world tip: Extract schemas from your API's OpenAPI/Swagger spec rather than maintaining them separately.

```python
import yaml
import requests

def get_schema_from_openapi(spec_url: str, schema_name: str) -> dict:
    """Extract a component schema from an OpenAPI 3.0 spec."""
    spec = requests.get(spec_url).json()
    return spec["components"]["schemas"][schema_name]

# openapi.yaml in your project
def load_schema_from_openapi_file(schema_name: str) -> dict:
    with open("openapi.yaml") as f:
        spec = yaml.safe_load(f)
    return spec["components"]["schemas"][schema_name]
```

---

## Gotchas & Common Mistakes

| Mistake | Impact | Fix |
|---------|--------|-----|
| No `required` array | Missing fields don't fail validation | Always specify required fields |
| Missing `additionalProperties: false` | Extra fields sneak through | Add it when you want strict structure validation |
| `type: "string"` for nullable fields | Fails when field is `null` | Use `type: ["string", "null"]` |
| Schemas in test code (not separate files) | Hard to maintain; no reuse | Store in `schemas/` directory as JSON files |
| Not validating list response structure | Pagination/metadata bugs missed | Schema both the item AND the wrapper |
| Ignoring `format` validators | `format: "email"` doesn't validate by default | Use `jsonschema.FormatChecker()`: `validate(data, schema, format_checker=jsonschema.FormatChecker())` |

---

## Interview Questions on This Topic

**Q1: What is the difference between schema validation and field-level assertions?**  
A: Field assertions verify specific values in a specific test. Schema validation verifies that any response conforms to the API contract — correct types, required fields present, valid enum values, correct formats. Schema validation catches structural regressions (a refactor removes a field, changes a type) that might not break a specific value assertion but would break consumers.

**Q2: What is `$ref` in JSON Schema?**  
A: `$ref` is a JSON Pointer reference to another schema definition. It enables schema composition and reuse — define a schema for `Address` once and `$ref` it from `User`, `Company`, `Supplier`, etc. This prevents duplication and ensures that when the address schema changes, all references are updated automatically.

**Q3: How do you validate optional fields in JSON Schema?**  
A: Omit the field from the `required` array. It then appears in `properties` (with its type/constraints) but is allowed to be absent from the instance. To make it nullable, use `"type": ["string", "null"]` instead of `"type": "string"`.

**Q4: How do you extract schemas from an OpenAPI specification?**  
A: Parse the OpenAPI YAML/JSON file and extract from `components.schemas.<SchemaName>`. This is the source of truth — maintaining separate test schemas that diverge from the spec defeats the purpose. Tools like `schemathesis` can automatically generate and run tests from an OpenAPI spec.
