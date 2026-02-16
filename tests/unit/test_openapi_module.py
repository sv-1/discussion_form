from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel, EmailStr

from app.core.openapi import (
    _example_from_schema,
    _humanize,
    _is_public_operation,
    build_custom_openapi,
)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str


def test_example_from_schema_handles_refs_collections_and_scalars() -> None:
    components: dict[str, Any] = {
        "schemas": {
            "EmailPayload": {
                "type": "object",
                "required": ["email"],
                "properties": {
                    "email": {"type": "string", "format": "email"},
                    "age": {"type": "integer"},
                },
            },
            "Wrapped": {
                "allOf": [{"$ref": "#/components/schemas/EmailPayload"}],
            },
        }
    }
    schema_with_ref = {"$ref": "#/components/schemas/Wrapped"}
    example = _example_from_schema(schema_with_ref, components)
    assert example == {"email": "user@example.com"}

    array_example = _example_from_schema(
        {"type": "array", "items": {"type": "boolean"}}, components
    )
    assert array_example == [True]

    enum_example = _example_from_schema({"enum": ["admin", "member"]}, components)
    assert enum_example == "admin"

    assert _example_from_schema({"type": "number"}, components) == 1.0
    assert _example_from_schema({"type": "string", "format": "uuid"}, components).startswith(
        "11111111-"
    )
    assert _example_from_schema(None, components) is None


def test_build_custom_openapi_enriches_schema_and_is_cached() -> None:
    app = FastAPI(title="Temp API", version="1.0.0")

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/v1/threads")
    def list_threads() -> list[dict[str, str]]:
        return [{"id": "1"}]

    @app.post("/api/v1/users/me", response_model=LoginResponse)
    def update_me(payload: LoginRequest) -> LoginResponse:
        return LoginResponse(access_token="x", token_type="bearer")

    openapi_schema = build_custom_openapi(app)
    assert openapi_schema["info"]["title"] == "Discussion Form API"
    assert "x-logo" in openapi_schema["info"]
    assert (
        openapi_schema["components"]["securitySchemes"]["BearerAuth"]["bearerFormat"]
        == "JWT"
    )

    paths = openapi_schema["paths"]
    assert paths["/api/v1/threads"]["get"]["security"] == []
    assert paths["/api/v1/users/me"]["post"]["security"] == [{"BearerAuth": []}]
    assert "400" in paths["/api/v1/users/me"]["post"]["responses"]

    cached_again = build_custom_openapi(app)
    assert cached_again is openapi_schema


def test_operation_metadata_adds_examples_and_parameter_descriptions() -> None:
    app = FastAPI(title="Meta API", version="1.0.0")

    @app.post("/api/v1/auth/login", response_model=LoginResponse)
    def login(payload: LoginRequest) -> LoginResponse:
        return LoginResponse(access_token="token", token_type="bearer")

    @app.get("/api/v1/search/threads")
    def search_threads(q: str) -> dict[str, str]:
        return {"q": q}

    schema = build_custom_openapi(app)
    login_post = schema["paths"]["/api/v1/auth/login"]["post"]
    request_content = login_post["requestBody"]["content"]["application/json"]
    assert "example" in request_content

    search_get = schema["paths"]["/api/v1/search/threads"]["get"]
    parameters = search_get.get("parameters", [])
    assert parameters and "description" in parameters[0]
    assert search_get["responses"]["200"]["content"]["application/json"]["example"] is not None


def test_humanize_and_public_operation_helpers() -> None:
    assert _humanize("reset-password") == "Reset password"
    assert _humanize("") == "Value"

    assert _is_public_operation("/api/v1/auth/login", "post")
    assert _is_public_operation("/api/v1/threads", "GET")
    assert not _is_public_operation("/api/v1/users/me", "GET")
