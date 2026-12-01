"""Audit, catalog, lineage, policy and knowledge query routes."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any
from uuid import uuid4

from fastapi import APIRouter, Header, Query, Request

from data_platform.layer4_access.m01_unified_access.public.v1 import KnowledgeQueryV1
from data_platform.layer5_management.m01_management_gateway.common.application import (
    GatewayUnavailable,
    Layer3OperationsFacade,
)
from data_platform.layer5_management.m01_management_gateway.common.contracts import (
    CommandRequest,
    LineageTraceRequest,
)
from data_platform.layer5_management.m01_management_gateway.common.domain import require_page_size
from data_platform.layer5_management.m01_management_gateway.governance.audit_view import (
    LAYERS,
    AuditExplorerFacade,
)
from data_platform.layer5_management.m01_management_gateway.governance.governance_view import (
    GovernancePolicyFacade,
)

from .dependencies import (
    _KNOWLEDGE_ROLES,
    _LAYER3_READ_ROLES,
    Layer2Service,
    Layer3Service,
    Service,
    _actor,
    _knowledge_bridge,
    _optional_layer2_events,
)


def register_governance_routes(router: APIRouter) -> None:
    @router.get("/audit")
    def audit(
        request: Request,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        correlation_id: Annotated[str | None, Query(max_length=64)] = None,
        layer: Annotated[str | None, Query(max_length=32, pattern=r"^L[124](,L[124])*$")] = None,
        resource: Annotated[str | None, Query(max_length=128)] = None,
        since: Annotated[datetime | None, Query()] = None,
        cursor: Annotated[str | None, Query(max_length=256)] = None,
        page_size: Annotated[int, Query(ge=1, le=200)] = 100,
    ) -> dict[str, Any]:
        """Newest-first audit across Layer 1, Layer 2 review decisions and Layer 4 access."""
        explorer = AuditExplorerFacade(
            getattr(request.app.state, "management_gateway", None),
            layer2_events=_optional_layer2_events(request),
            layer4_audit=getattr(request.app.state, "layer4_audit", None),
        )
        return explorer.events(
            organization_id,
            correlation_id=correlation_id,
            layers=frozenset(layer.split(",")) if layer else LAYERS,
            resource=resource,
            since=since,
            cursor=cursor,
            limit=page_size,
        )

    @router.get("/catalog/manifests")
    def catalog_manifests(
        request: Request,
        service: Layer2Service,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
        correlation_id: Annotated[str | None, Header(alias="X-Correlation-ID")] = None,
    ) -> dict[str, Any]:
        """Published M08 manifests per scope, with the Layer 2 and Layer 3 (L3-M04) heads."""
        catalog = service.quality_catalog(organization_id)
        layer3 = getattr(request.app.state, "layer3_operations", None)
        role_set = {item.strip() for item in roles.split(",")}
        layer3_state = "NOT_CONFIGURED"
        heads: dict[str, dict[str, Any]] = {}
        if isinstance(layer3, Layer3OperationsFacade):
            if role_set & (_LAYER3_READ_ROLES | {"ADMINISTRATOR", "PLATFORM_ADMIN"}):
                heads = layer3.heads(
                    organization_id=organization_id,
                    principal_id=principal_id,
                    correlation_id=correlation_id or str(uuid4()),
                    scope_keys=tuple(item["scope_key"] for item in catalog["items"]),
                )
                layer3_state = "CONNECTED"
            else:
                layer3_state = "FORBIDDEN"
        for item in catalog["items"]:
            item["layer3_head"] = heads.get(item["scope_key"])
        return {**catalog, "layer3": layer3_state}

    @router.post("/layer3/lineage")
    def layer3_lineage(
        service: Layer3Service,
        payload: LineageTraceRequest,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
        correlation_id: Annotated[str | None, Header(alias="X-Correlation-ID")] = None,
    ) -> dict[str, Any]:
        """Read-only bounded lineage trace over L3-M04 (no store payloads)."""
        actor = _actor(principal_id, roles, _LAYER3_READ_ROLES)
        return service.lineage(
            organization_id=organization_id,
            principal_id=actor,
            correlation_id=correlation_id or str(uuid4()),
            request=payload,
        )

    @router.get("/governance/access-policies")
    def governance_access_policies(
        request: Request,
        organization_id: Annotated[str, Header(alias="X-Organization-ID")],
    ) -> dict[str, Any]:
        """L4-M08 access policy snapshot(s) visible to this organization (read only)."""
        facade = getattr(request.app.state, "governance_policies", None)
        if not isinstance(facade, GovernancePolicyFacade):
            raise GatewayUnavailable(
                "L4_M08_POLICY_UNAVAILABLE", "access policy reader is not composed", 503
            )
        return facade.access_policies(organization_id)

    @router.get("/knowledge/capabilities")
    def knowledge_capabilities(
        request: Request,
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
    ) -> dict[str, Any]:
        actor = _actor(principal_id, roles, _KNOWLEDGE_ROLES)
        return _knowledge_bridge(request).capabilities(actor)

    @router.post("/knowledge/query")
    async def knowledge_query(
        request: Request,
        body: KnowledgeQueryV1,
        principal_id: Annotated[str, Header(alias="X-Principal-ID")],
        roles: Annotated[str, Header(alias="X-Roles")],
    ) -> dict[str, Any]:
        """Governed L4-M01 query on behalf of the Control Plane operator (server principal)."""
        actor = _actor(principal_id, roles, _KNOWLEDGE_ROLES)
        response = await _knowledge_bridge(request).query(body, actor)
        return response.model_dump(mode="json")

    @router.get("/{capability:path}")
    def unavailable_query(
        capability: str,
        service: Service,
        page_size: int = Query(default=50, ge=1, le=200),
    ) -> None:
        require_page_size(page_size)
        service.unavailable(capability)

    @router.post("/{capability:path}")
    def unavailable_command(
        capability: str,
        body: CommandRequest,
        service: Service,
        idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
    ) -> None:
        del body
        if not idempotency_key.strip() or len(idempotency_key) > 128:
            raise GatewayUnavailable("MANAGEMENT_INVALID_IDEMPOTENCY_KEY", "invalid key", 422)
        service.unavailable(capability)
