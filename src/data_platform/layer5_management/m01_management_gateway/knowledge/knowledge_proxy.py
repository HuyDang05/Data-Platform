"""L5-M04 knowledge console: server-side bridge from the Control Plane to Layer 4 (L4-M01).

The browser never holds the Layer 4 bearer token. The gateway calls the same L4-M01 runtime
the ``/api/knowledge/v1`` router uses, with a server-owned principal:

* ``principal_id`` is the Layer 5 caller (``X-Principal-ID``) so L4 audit names the operator;
* organization, roles and scopes come from the server configuration (the same values the
  local bearer middleware installs), never from browser headers. Layer 5 sign-in (OIDC) is the
  step that would derive them from the signed-in user instead.

Errors raised by L4-M01 keep their own envelope (``unified_access_error_handler``).
"""

from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any

from data_platform.layer4_access.m01_unified_access.public.v1 import (
    GovernedKnowledgeResponseV1,
    KnowledgeQueryV1,
)
from data_platform.layer5_management.m01_management_gateway.common.application import (
    GatewayUnavailable,
)


@dataclass(frozen=True, slots=True)
class KnowledgeGatewayPrincipal:
    """Duck-typed principal read by L4-M01's request-context identity adapter."""

    principal_id: str
    organization_id: str
    roles: tuple[str, ...]
    scopes: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class KnowledgeGatewayConfig:
    organization_id: str
    roles: tuple[str, ...]
    scopes: tuple[str, ...] = ()
    enabled: bool = False


class KnowledgeGatewayBridge:
    def __init__(self, runtime: Any, config: KnowledgeGatewayConfig, clock: Any) -> None:
        self._runtime = runtime
        self._config = config
        self._clock = clock

    def principal(self, principal_id: str) -> dict[str, Any]:
        return {
            "principal_id": principal_id,
            "organization_id": self._config.organization_id,
            "roles": list(self._config.roles),
            "scopes": list(self._config.scopes),
            "source": "SERVER_CONFIGURATION",
        }

    def capabilities(self, principal_id: str) -> dict[str, Any]:
        if self._runtime is None:
            raise GatewayUnavailable(
                "L4_RUNTIME_UNAVAILABLE", "Layer 4 unified access is not composed", 503
            )
        snapshot = self._runtime.capabilities.execute(self._clock.now())
        return {
            "runtime_enabled": self._config.enabled
            and getattr(self._runtime, "execute", None) is not None,
            "snapshot": snapshot.model_dump(mode="json"),
            "principal": self.principal(principal_id),
        }

    async def query(self, body: KnowledgeQueryV1, principal_id: str) -> GovernedKnowledgeResponseV1:
        execute = None if self._runtime is None else getattr(self._runtime, "execute", None)
        if execute is None:
            raise GatewayUnavailable(
                "L4_RUNTIME_DISABLED",
                "Layer 4 query ingress is disabled (enable_layer4_unified_access_runtime)",
                503,
            )
        credential = SimpleNamespace(
            verified_principal=KnowledgeGatewayPrincipal(
                principal_id=principal_id,
                organization_id=self._config.organization_id,
                roles=self._config.roles,
                scopes=self._config.scopes,
            )
        )
        result: GovernedKnowledgeResponseV1 = await execute.execute(body, credential)
        return result


__all__ = [
    "KnowledgeGatewayBridge",
    "KnowledgeGatewayConfig",
    "KnowledgeGatewayPrincipal",
]
