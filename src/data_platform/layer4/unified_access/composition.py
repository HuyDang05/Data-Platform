"""Fail-closed M01 composition root."""

from __future__ import annotations

from dataclasses import dataclass

from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration

from .application import ExecuteDependencies, ExecuteKnowledgeQuery, ReadKnowledgeCapabilities
from .domain.limits import BoundaryLimits
from .infrastructure.readiness import ReadinessRecord, StaticReadinessRegistry


@dataclass(frozen=True, slots=True)
class UnifiedAccessRuntime:
    execute: ExecuteKnowledgeQuery | None
    capabilities: ReadKnowledgeCapabilities


def build_unified_access_runtime(
    settings: EnvironmentConfiguration,
    *,
    dependencies: ExecuteDependencies | None = None,
    readiness: StaticReadinessRegistry | None = None,
) -> UnifiedAccessRuntime:
    registry = readiness or StaticReadinessRegistry(
        {
            name: ReadinessRecord(False)
            for name in ("structured", "semantic", "graph", "lineage", "policy")
        }
    )
    if settings.enable_layer4_unified_access_runtime and dependencies is None:
        raise ValueError("enabled L4-M01 requires explicit dependency wiring")
    return UnifiedAccessRuntime(
        execute=(
            ExecuteKnowledgeQuery(dependencies, limits=_limits(settings))
            if dependencies is not None
            else None
        ),
        capabilities=ReadKnowledgeCapabilities(registry),
    )


def _limits(settings: EnvironmentConfiguration) -> BoundaryLimits:
    """The operator-configured boundary (settings are already range-checked)."""
    return BoundaryLimits(
        request_bytes=settings.layer4_unified_access_request_max_bytes,
        response_bytes=settings.layer4_unified_access_response_max_bytes,
        deadline_seconds=int(settings.layer4_unified_access_deadline_seconds),
    )


__all__ = ["UnifiedAccessRuntime", "build_unified_access_runtime"]
