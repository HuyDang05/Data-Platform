"""Fail-closed M01 composition root."""

from __future__ import annotations

from dataclasses import dataclass

from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration

from .application import ExecuteDependencies, ExecuteKnowledgeQuery, ReadKnowledgeCapabilities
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
        execute=ExecuteKnowledgeQuery(dependencies) if dependencies is not None else None,
        capabilities=ReadKnowledgeCapabilities(registry),
    )


__all__ = ["UnifiedAccessRuntime", "build_unified_access_runtime"]
