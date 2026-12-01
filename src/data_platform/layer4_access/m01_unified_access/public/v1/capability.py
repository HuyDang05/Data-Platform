"""Evidence-backed M01 capability projection."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import Field, field_validator

from .common import SafeCode, StrictContract, UtcContract


class CapabilityStateV1(StrictContract):
    state: Literal["UNAVAILABLE", "DEGRADED", "AVAILABLE"]
    maturity: Literal["MISSING", "DRAFT", "BLOCKED", "ACCEPTED"]
    contract_version: str | None = Field(default=None, min_length=1, max_length=32)
    checkpoint_ref: str | None = Field(default=None, max_length=128)
    reason_code: SafeCode


class KnowledgeCapabilitySnapshotV1(UtcContract):
    contract: Literal["data-platform.l4.m01.knowledge-capability.v1"] = (
        "data-platform.l4.m01.knowledge-capability.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    observed_at: datetime
    capabilities: dict[
        Literal["CURATED", "VECTOR", "GRAPH", "LINEAGE", "POLICY"], CapabilityStateV1
    ]

    @field_validator("observed_at")
    @classmethod
    def observed_at_is_utc(cls, value: datetime) -> datetime:
        return cls.require_utc(value)

    @field_validator("capabilities")
    @classmethod
    def complete_matrix(cls, value: dict[str, CapabilityStateV1]) -> dict[str, CapabilityStateV1]:
        if set(value) != {"CURATED", "VECTOR", "GRAPH", "LINEAGE", "POLICY"}:
            raise ValueError("capability matrix is incomplete")
        if any(
            item.state == "AVAILABLE"
            and (
                item.maturity != "ACCEPTED"
                or item.contract_version is None
                or item.checkpoint_ref is None
            )
            for item in value.values()
        ):
            raise ValueError("AVAILABLE requires accepted contract and checkpoint")
        return value


__all__ = ["CapabilityStateV1", "KnowledgeCapabilitySnapshotV1"]
