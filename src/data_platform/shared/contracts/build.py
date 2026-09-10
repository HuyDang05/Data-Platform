"""Public representation of application build provenance."""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from data_platform.shared.kernel.build import ApplicationBuild


class ApplicationBuildContract(BaseModel):
    """Serialization-safe subset of an immutable application build."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^data-platform$")
    version: str = Field(pattern=r"^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$")
    source_revision: str = Field(pattern=r"^[0-9a-f]{40}$")
    built_at: datetime
    supported_migration_heads: frozenset[str]

    @field_validator("built_at")
    @classmethod
    def built_at_must_be_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("built_at must be timezone-aware")
        return value.astimezone(UTC)

    @classmethod
    def from_build(cls, build: ApplicationBuild) -> ApplicationBuildContract:
        return cls(
            name=build.application_name,
            version=build.application_version,
            source_revision=build.source_revision,
            built_at=build.built_at,
            supported_migration_heads=build.supported_migration_heads,
        )
