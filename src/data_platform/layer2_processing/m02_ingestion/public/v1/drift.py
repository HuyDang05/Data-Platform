"""Safe, value-free schema drift observations."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from data_platform.layer2_processing.contracts.v1.common import Sha256, StrictContract

from .common import utc


class SchemaDriftObservationV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    organization_id: str = Field(min_length=1, max_length=64)
    batch_reference_id: UUID
    manifest_id: UUID
    manifest_version: int = Field(ge=1)
    asset_id: str = Field(min_length=1, max_length=128)
    drift_class: Literal["FIELD_ADDED", "FIELD_REMOVED", "TYPE_CHANGED", "MIXED_SHAPE"]
    field_path: str | None = Field(max_length=1024)
    field_path_hash: Sha256
    prior_type_signature: str | None = Field(max_length=256)
    current_type_signature: str | None = Field(max_length=256)
    affected_record_count: int = Field(ge=1)
    first_ordinal: int = Field(ge=0)
    last_ordinal: int = Field(ge=0)
    observed_at: datetime
    truncated_observation_count: int = Field(ge=0)

    _observed = field_validator("observed_at")(utc)

    @model_validator(mode="after")
    def ordinal_range(self) -> SchemaDriftObservationV1:
        if self.last_ordinal < self.first_ordinal:
            raise ValueError("drift ordinal range is reversed")
        return self


__all__ = ["SchemaDriftObservationV1"]
