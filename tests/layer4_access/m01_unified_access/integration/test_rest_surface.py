import json
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from data_platform.layer4_access.m01_unified_access.application import ReadKnowledgeCapabilities
from data_platform.layer4_access.m01_unified_access.composition import (
    UnifiedAccessRuntime,
    build_unified_access_runtime,
)
from data_platform.layer4_access.m01_unified_access.domain.errors import UnifiedAccessError
from data_platform.layer4_access.m01_unified_access.infrastructure.identity import (
    ServerVerifiedPrincipal,
)
from data_platform.layer4_access.m01_unified_access.infrastructure.readiness import (
    StaticReadinessRegistry,
)
from data_platform.layer4_access.m01_unified_access.transport.rest import (
    create_unified_access_router,
    unified_access_error_handler,
)


class Clock:
    def now(self) -> datetime:
        return datetime(2026, 11, 23, tzinfo=UTC)


class InstallPrincipal(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        request.state.verified_principal = ServerVerifiedPrincipal(
            "principal", "org", ("analyst",), ("scope",)
        )
        return await call_next(request)


def app() -> FastAPI:
    value = FastAPI()
    value.state.clock = Clock()
    value.state.unified_access = UnifiedAccessRuntime(
        execute=None,
        capabilities=ReadKnowledgeCapabilities(StaticReadinessRegistry({})),
    )
    value.add_exception_handler(UnifiedAccessError, unified_access_error_handler)
    value.add_middleware(InstallPrincipal)
    value.include_router(create_unified_access_router())
    return value


def test_capability_is_truthful_and_business_ingress_fails_closed() -> None:
    client = TestClient(app())
    capability = client.get("/api/knowledge/v1/capabilities")
    assert capability.status_code == 200
    assert all(
        item["state"] == "UNAVAILABLE" for item in capability.json()["capabilities"].values()
    )
    query = json.loads(
        Path("specs/l4-m01-unified-access/contracts/examples/knowledge-query-v1.json").read_text(
            encoding="utf-8"
        )
    )
    response = client.post("/api/knowledge/v1/query", json=query)
    assert response.status_code == 503
    assert response.json()["code"] == "L4_STORE_UNAVAILABLE"
    assert response.json()["producer"] == "data-platform.layer4.m01"


def test_enabled_runtime_requires_explicit_dependency_wiring() -> None:
    settings = SimpleNamespace(enable_layer4_unified_access_runtime=True)
    with pytest.raises(ValueError, match="explicit dependency wiring"):
        build_unified_access_runtime(settings)


def test_only_rest_transport_is_registered() -> None:
    paths = {route.path for route in create_unified_access_router().routes}
    assert paths == {"/api/knowledge/v1/query", "/api/knowledge/v1/capabilities"}


def test_operator_limits_from_settings_reach_the_execution_boundary() -> None:
    settings = SimpleNamespace(
        enable_layer4_unified_access_runtime=True,
        layer4_unified_access_request_max_bytes=32_768,
        layer4_unified_access_response_max_bytes=262_144,
        layer4_unified_access_deadline_seconds=12.0,
    )
    runtime = build_unified_access_runtime(settings, dependencies=object())  # type: ignore[arg-type]
    limits = runtime.execute._limits  # type: ignore[union-attr]
    assert (limits.request_bytes, limits.response_bytes, limits.deadline_seconds) == (
        32_768,
        262_144,
        12,
    )


@pytest.mark.parametrize(
    ("configured", "expected"), [("thesis-org", "thesis-org"), (None, "tenant-x")]
)
def test_rest_principals_belong_to_the_configured_knowledge_organization(
    monkeypatch: pytest.MonkeyPatch, configured: str | None, expected: str
) -> None:
    from data_platform.layer4_access.m01_unified_access.infrastructure import identity

    monkeypatch.setattr(
        identity.LocalAccessPolicy, "authenticate", lambda self, credentials: "agent-1"
    )
    app = FastAPI()
    app.add_middleware(
        identity.UnifiedAccessPrincipalMiddleware,
        settings=SimpleNamespace(tenant_id="tenant-x"),
        roles=("support_agent",),
        organization_id=configured,
    )

    @app.get("/api/knowledge/v1/whoami")
    def whoami(request: Request) -> dict[str, object]:
        principal = request.state.verified_principal
        return {"org": principal.organization_id, "roles": list(principal.roles)}

    body = (
        TestClient(app)
        .get("/api/knowledge/v1/whoami", headers={"Authorization": "Bearer token"})
        .json()
    )
    assert body == {"org": expected, "roles": ["support_agent"]}
