"""
Core infrastructure configuration and dependency primitives.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi

OPENAPI_TAGS: list[dict[str, str]] = [
    {
        "name": "auth",
        "description": "Authentication flows, token lifecycle, and account recovery.",
    },
    {"name": "users", "description": "Authenticated user profile operations."},
    {
        "name": "threads",
        "description": "Thread creation, retrieval, updates, deletion, and likes.",
    },
    {
        "name": "comments",
        "description": "Nested comment operations, tree retrieval, and comment likes.",
    },
    {"name": "search", "description": "Thread search and filtering operations."},
    {
        "name": "admin",
        "description": "Administrative user and role management endpoints.",
    },
    {
        "name": "moderator",
        "description": "Moderation queue review workflows and metrics.",
    },
    {
        "name": "websocket",
        "description": "Real-time communication and event streaming endpoints.",
    },
    {"name": "health", "description": "Service and dependency health diagnostics."},
]

STANDARD_ERROR_RESPONSES: dict[str, tuple[str, str]] = {
    "400": ("BadRequestResponse", "Bad request"),
    "401": ("UnauthorizedResponse", "Unauthorized"),
    "403": ("ForbiddenResponse", "Forbidden"),
    "404": ("NotFoundResponse", "Resource not found"),
    "422": ("ValidationErrorResponse", "Validation error"),
    "429": ("RateLimitedResponse", "Rate limit exceeded"),
    "500": ("InternalServerErrorResponse", "Internal server error"),
}

ERROR_EXAMPLES: dict[str, dict[str, Any]] = {
    "400": {
        "error": {
            "code": "bad_request",
            "message": "Bad request",
            "correlation_id": "f550fd49-95f8-4349-a6fb-48d5f4302ac5",
        }
    },
    "401": {
        "error": {
            "code": "authentication_error",
            "message": "Authentication failed",
            "correlation_id": "f550fd49-95f8-4349-a6fb-48d5f4302ac5",
        }
    },
    "403": {
        "error": {
            "code": "authorization_error",
            "message": "Permission denied",
            "correlation_id": "f550fd49-95f8-4349-a6fb-48d5f4302ac5",
        }
    },
    "404": {
        "error": {
            "code": "not_found",
            "message": "Resource not found",
            "correlation_id": "f550fd49-95f8-4349-a6fb-48d5f4302ac5",
        }
    },
    "422": {
        "error": {
            "code": "validation_error",
            "message": "Validation error",
            "correlation_id": "f550fd49-95f8-4349-a6fb-48d5f4302ac5",
            "details": [{"loc": ["body", "field"], "msg": "Invalid value"}],
        }
    },
    "429": {
        "error": {
            "code": "rate_limit_exceeded",
            "message": "Too many requests",
            "correlation_id": "f550fd49-95f8-4349-a6fb-48d5f4302ac5",
        }
    },
    "500": {
        "error": {
            "code": "internal_server_error",
            "message": "Internal server error",
            "correlation_id": "f550fd49-95f8-4349-a6fb-48d5f4302ac5",
        }
    },
}


def _humanize(value: str) -> str:
    token = value.replace("_", " ").replace("-", " ").strip()
    if not token:
        return "Value"
    return token[0].upper() + token[1:]


def _resolve_schema(
    schema: dict[str, Any] | None, components: dict[str, Any]
) -> dict[str, Any] | None:
    if schema is None:
        return None
    if "$ref" in schema:
        ref = str(schema["$ref"])
        if not ref.startswith("#/components/schemas/"):
            return schema
        name = ref.rsplit("/", maxsplit=1)[-1]
        return components.get("schemas", {}).get(name)
    return schema


def _example_from_schema(
    schema: dict[str, Any] | None,
    components: dict[str, Any],
    seen_refs: set[str] | None = None,
) -> Any:
    if schema is None:
        return None

    if "example" in schema:
        return schema["example"]

    if "$ref" in schema:
        ref = str(schema["$ref"])
        if seen_refs is None:
            seen_refs = set()
        if ref in seen_refs:
            return None
        seen_refs.add(ref)
        resolved = _resolve_schema(schema, components)
        return _example_from_schema(resolved, components, seen_refs)

    for key in ("allOf", "oneOf", "anyOf"):
        options = schema.get(key)
        if isinstance(options, list) and options:
            for option in options:
                candidate = _example_from_schema(option, components, seen_refs)
                if candidate is not None:
                    return candidate

    if "enum" in schema and isinstance(schema["enum"], list) and schema["enum"]:
        return schema["enum"][0]

    if "default" in schema:
        return schema["default"]

    schema_type = schema.get("type")
    schema_format = schema.get("format")

    if schema_type == "string":
        if schema_format == "uuid":
            return "11111111-1111-1111-1111-111111111111"
        if schema_format in {"date-time", "datetime"}:
            return "2026-02-12T12:00:00Z"
        if schema_format == "email":
            return "user@example.com"
        if schema_format in {"uri", "url"}:
            return "https://example.com/resource"
        return "string"

    if schema_type == "integer":
        return 1

    if schema_type == "number":
        return 1.0

    if schema_type == "boolean":
        return True

    if schema_type == "array":
        items = _example_from_schema(schema.get("items"), components, seen_refs)
        return [items] if items is not None else []

    if schema_type == "object" or "properties" in schema:
        props = schema.get("properties", {})
        if not isinstance(props, dict):
            return {}
        example: dict[str, Any] = {}
        required = set(schema.get("required", []))
        for name, prop in props.items():
            if required and name not in required:
                continue
            value = _example_from_schema(prop, components, seen_refs)
            if value is None:
                continue
            example[name] = value
        return example

    return None


def _ensure_schema_examples(openapi_schema: dict[str, Any]) -> None:
    components = openapi_schema.setdefault("components", {})
    schemas = components.setdefault("schemas", {})
    if not isinstance(schemas, dict):
        return
    for schema in schemas.values():
        if not isinstance(schema, dict):
            continue
        if "example" in schema or "examples" in schema:
            continue
        generated = _example_from_schema(schema, components)
        if generated is not None:
            schema["example"] = generated


def _ensure_error_components(openapi_schema: dict[str, Any]) -> None:
    components = openapi_schema.setdefault("components", {})
    components.setdefault("schemas", {})
    responses = components.setdefault("responses", {})
    examples = components.setdefault("examples", {})

    error_schema_ref = {"$ref": "#/components/schemas/ErrorResponse"}
    for code, (response_name, description) in STANDARD_ERROR_RESPONSES.items():
        example_name = f"Error{code}Example"
        examples[example_name] = {"value": deepcopy(ERROR_EXAMPLES[code])}
        responses[response_name] = {
            "description": description,
            "content": {
                "application/json": {
                    "schema": error_schema_ref,
                    "examples": {
                        "default": {"$ref": f"#/components/examples/{example_name}"}
                    },
                }
            },
        }


def _ensure_request_examples(
    operation: dict[str, Any], components: dict[str, Any]
) -> None:
    request_body = operation.get("requestBody")
    if not isinstance(request_body, dict):
        return
    content = request_body.get("content")
    if not isinstance(content, dict):
        return
    for media_type in content.values():
        if not isinstance(media_type, dict):
            continue
        if media_type.get("example") or media_type.get("examples"):
            continue
        generated = _example_from_schema(media_type.get("schema"), components)
        if generated is not None:
            media_type["example"] = generated


def _ensure_response_examples(
    operation: dict[str, Any], components: dict[str, Any]
) -> None:
    responses = operation.get("responses")
    if not isinstance(responses, dict):
        return
    for code, response in responses.items():
        if not str(code).startswith("2"):
            continue
        if not isinstance(response, dict):
            continue
        content = response.get("content")
        if not isinstance(content, dict):
            continue
        for media_type in content.values():
            if not isinstance(media_type, dict):
                continue
            if media_type.get("example") or media_type.get("examples"):
                continue
            generated = _example_from_schema(media_type.get("schema"), components)
            if generated is not None:
                media_type["example"] = generated


def _is_public_operation(path: str, method: str) -> bool:
    normalized_method = method.upper()
    if path.startswith("/api/v1/auth/"):
        return True
    if path in {"/health", "/_test/auth-401", "/_test/validation"}:
        return True
    if normalized_method == "GET" and path in {
        "/api/v1/threads",
        "/api/v1/threads/{thread_id}",
        "/api/v1/threads/{thread_id}/likes",
        "/api/v1/threads/{thread_id}/comments",
        "/api/v1/search/threads",
    }:
        return True
    return False


def _derive_tag_from_path(path: str) -> str:
    if path.startswith("/api/v1/"):
        parts = [segment for segment in path.split("/") if segment]
        if len(parts) >= 3:
            return parts[2]
    return "health"


def _ensure_operation_metadata(openapi_schema: dict[str, Any]) -> None:
    components = openapi_schema.setdefault("components", {})
    paths = openapi_schema.get("paths", {})
    if not isinstance(paths, dict):
        return

    for path, methods in paths.items():
        if not isinstance(methods, dict):
            continue
        for method, operation in methods.items():
            if method.lower() not in {
                "get",
                "post",
                "put",
                "patch",
                "delete",
                "options",
                "head",
            }:
                continue
            if not isinstance(operation, dict):
                continue

            method_upper = method.upper()
            if not operation.get("tags"):
                operation["tags"] = [_derive_tag_from_path(path)]

            if not operation.get("summary"):
                operation["summary"] = f"{method_upper} {path}"

            if not operation.get("description"):
                operation["description"] = (
                    f"Executes `{method_upper} {path}` and returns the "
                    "documented response payload."
                )

            for parameter in operation.get("parameters", []):
                if not isinstance(parameter, dict):
                    continue
                if parameter.get("description"):
                    continue
                param_name = _humanize(str(parameter.get("name", "parameter")))
                location = str(parameter.get("in", "request"))
                parameter["description"] = f"{param_name} {location} parameter."

            responses = operation.setdefault("responses", {})
            for status_code, (component_name, _) in STANDARD_ERROR_RESPONSES.items():
                if status_code in responses:
                    continue
                responses[status_code] = {
                    "$ref": f"#/components/responses/{component_name}"
                }

            if _is_public_operation(path, method_upper):
                operation["security"] = []
            else:
                operation["security"] = [{"BearerAuth": []}]

            _ensure_request_examples(operation, components)
            _ensure_response_examples(operation, components)


def _apply_branding(openapi_schema: dict[str, Any]) -> None:
    info = openapi_schema.setdefault("info", {})
    info["title"] = "Discussion Form API"
    info["description"] = (
        "Comprehensive API specification for the Discussion Form platform, including "
        "authentication, RBAC, moderation, search, and real-time capabilities."
    )
    info["x-logo"] = {
        "url": "/static/logo.svg",
        "altText": "Discussion Form",
        "href": "/docs",
    }


def _ensure_security_schemes(openapi_schema: dict[str, Any]) -> None:
    components = openapi_schema.setdefault("components", {})
    security_schemes = components.setdefault("securitySchemes", {})
    security_schemes["BearerAuth"] = {
        "type": "http",
        "scheme": "bearer",
        "bearerFormat": "JWT",
        "description": "JWT Bearer token. Example: `Bearer <access_token>`",
    }


def build_custom_openapi(app: FastAPI) -> dict[str, Any]:
    """
    Build custom openapi.

    Args:
        app: App.

    Returns:
        dict[str, Any]: Result of the operation.

    Example:
        >>> build_custom_openapi(...)
    """
    if app.openapi_schema:
        return app.openapi_schema

    openapi_schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
        tags=OPENAPI_TAGS,
    )
    _apply_branding(openapi_schema)
    _ensure_security_schemes(openapi_schema)
    _ensure_error_components(openapi_schema)
    _ensure_schema_examples(openapi_schema)
    _ensure_operation_metadata(openapi_schema)
    app.openapi_schema = openapi_schema
    return app.openapi_schema
