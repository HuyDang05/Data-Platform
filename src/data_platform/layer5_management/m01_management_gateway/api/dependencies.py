"""Request-scoped facades, role checks and shared route helpers."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, Any

from fastapi import Depends, Request

from data_platform.layer5_management.m01_management_gateway.access.grant import granted_feature
from data_platform.layer5_management.m01_management_gateway.common.application import (
    GatewayService,
    GatewayUnavailable,
    Layer3OperationsFacade,
)
from data_platform.layer5_management.m01_management_gateway.knowledge.knowledge_proxy import (
    KnowledgeGatewayBridge,
)
from data_platform.layer5_management.m01_management_gateway.pipeline.layer2_runtime import (
    Layer2ManagementFacade,
)


def _service(request: Request) -> GatewayService:
    service = getattr(request.app.state, "management_gateway", None)
    if not isinstance(service, GatewayService):
        raise GatewayUnavailable("MANAGEMENT_NOT_COMPOSED", "management gateway is unavailable")
    return service


Service = Annotated[GatewayService, Depends(_service)]


def _layer2_service(request: Request) -> Layer2ManagementFacade:
    service = getattr(request.app.state, "layer2_management", None)
    if not isinstance(service, Layer2ManagementFacade):
        raise GatewayUnavailable(
            "LAYER2_RUNTIME_UNAVAILABLE", "Layer 2 runtime is not enabled", 503
        )
    return service


Layer2Service = Annotated[Layer2ManagementFacade, Depends(_layer2_service)]


def _layer3_service(request: Request) -> Layer3OperationsFacade:
    service = getattr(request.app.state, "layer3_operations", None)
    if not isinstance(service, Layer3OperationsFacade):
        raise GatewayUnavailable("LAYER3_M04_UNAVAILABLE", "Layer 3 catalog is unavailable", 503)
    return service


Layer3Service = Annotated[Layer3OperationsFacade, Depends(_layer3_service)]


_LAYER3_READ_ROLES = frozenset({"OPERATOR", "AUDITOR", "DATA_STEWARD"})


_KNOWLEDGE_ROLES = frozenset({"OPERATOR", "AUDITOR", "DATA_STEWARD", "REVIEWER"})


def _optional_layer2_events(request: Request) -> Callable[[str], dict[str, Any]] | None:
    service = getattr(request.app.state, "layer2_management", None)
    return service.review_decision_events if isinstance(service, Layer2ManagementFacade) else None


def _knowledge_bridge(request: Request) -> KnowledgeGatewayBridge:
    bridge = getattr(request.app.state, "knowledge_gateway", None)
    if not isinstance(bridge, KnowledgeGatewayBridge):
        raise GatewayUnavailable(
            "L4_RUNTIME_UNAVAILABLE", "Layer 4 knowledge bridge is not composed", 503
        )
    return bridge


def _actor(principal_id: str, roles: str, allowed_roles: frozenset[str]) -> str:
    if granted_feature() is not None:
        # accounts mode: the administrator's feature matrix already authorized this command.
        return principal_id
    role_set = {item.strip() for item in roles.split(",")}
    if not role_set.intersection(allowed_roles | {"ADMINISTRATOR", "PLATFORM_ADMIN"}):
        raise GatewayUnavailable("MANAGEMENT_FORBIDDEN", "required management role is missing", 403)
    return principal_id
