"""Versioned public health contracts for the foundation runtime."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from data_platform.shared.kernel.build import ApplicationBuild as KernelApplicationBuild

_MIGRATION_HEAD = re.compile(r"^[a-z0-9_]+$")

LAYER_MIGRATION_NAMESPACES: dict[str, str] = {
    "foundation": "f000_0001",
    "layer1_m01": "l1m01_0001",
    "layer1_m03": "l1m03_0002",
    "layer2_processing": "l2w5_0001",
    "layer3_curated": "l3m01_0002",
    "layer3_catalog": "l3m04_0002",
}


def migration_namespace_matrix() -> dict[str, str]:
    """Return migration namespaces executable by this build."""
    return dict(LAYER_MIGRATION_NAMESPACES)


class ApplicationBuild(BaseModel):
    """Health-safe build identity matching the public OpenAPI component."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: Literal["data-platform"]
    version: str = Field(pattern=r"^[0-9]+\.[0-9]+\.[0-9]+$")
    source_revision: str = Field(pattern=r"^[a-f0-9]{40}$")
    supported_migration_heads: tuple[str, ...] = Field(
        min_length=1,
        json_schema_extra={
            "uniqueItems": True,
            "items": {"type": "string", "pattern": r"^[a-z0-9_]+$"},
        },
    )

    @field_validator("supported_migration_heads")
    @classmethod
    def migration_heads_must_be_unique_and_stable(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if len(value) != len(set(value)) or any(
            not _MIGRATION_HEAD.fullmatch(head) for head in value
        ):
            raise ValueError("supported migration heads must be unique stable identifiers")
        return value

    @classmethod
    def from_build(cls, build: KernelApplicationBuild) -> ApplicationBuild:
        return cls(
            name="data-platform",
            version=build.application_version,
            source_revision=build.source_revision,
            supported_migration_heads=tuple(sorted(build.supported_migration_heads)),
        )


class DependencyCheck(BaseModel):
    """Allowlisted result for one health dependency."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    status: Literal["up", "down", "compatible", "incompatible", "unknown"]
    duration_ms: int = Field(ge=0, le=5000)
    error_code: str | None = Field(default=None, max_length=64, pattern=r"^[A-Z0-9_]+$")


class HealthChecks(BaseModel):
    """Fixed health dependency set; arbitrary topology cannot enter the response."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    operational_database: DependencyCheck
    migration: DependencyCheck
    broker: DependencyCheck


class HealthScope(BaseModel):
    """Explicit exclusions that prevent health from implying worker readiness."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    worker_execution_checked: Literal[False]
    layer3_curated_status: Literal["NOT_CONFIGURED", "WAITING_FOR_L3_M04", "AVAILABLE"] = (
        "NOT_CONFIGURED"
    )
    layer3_graph_status: Literal[
        "NOT_CONFIGURED", "WAITING_FOR_L3_M04", "GRAPH_UNAVAILABLE", "AVAILABLE"
    ] = "NOT_CONFIGURED"
    layer3_catalog_status: Literal[
        "NOT_CONFIGURED", "NOT_MIGRATED", "WAITING_FOR_DEPENDENCY", "DEGRADED", "AVAILABLE"
    ] = "NOT_CONFIGURED"
    layer3_catalog_publish_to_receipt_lag_ms: int | None = Field(default=None, ge=0)
    layer3_catalog_publish_to_current_lag_ms: int | None = Field(default=None, ge=0)
    layer3_catalog_store_health: dict[str, Literal["NOT_CONFIGURED", "UP", "DEGRADED", "DOWN"]] = (
        Field(default_factory=dict)
    )


class HealthObservation(BaseModel):
    """Stable health response returned by both successful and unavailable checks."""

    model_config = ConfigDict(extra="forbid", frozen=True, title="HealthResponse")

    schema_version: Literal["1.0"]
    producer: Literal["data-platform-api"]
    status: Literal["healthy", "degraded", "unhealthy"]
    application: ApplicationBuild
    observed_at: datetime
    correlation_id: UUID
    checks: HealthChecks
    scope: HealthScope

    @field_validator("observed_at")
    @classmethod
    def observed_at_must_be_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("observed_at must be timezone-aware")
        return value.astimezone(UTC)
