"""Normalized customer record v1 contract."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from pydantic import field_validator

from data_platform.layer2.contracts.v1.common import StrictLayer2V1Contract

ValueState = Literal[
    "PRESENT",
    "SOURCE_NULL",
    "SOURCE_MISSING",
    "INVALID",
    "REDACTED",
    "NOT_APPLICABLE",
]


class ValuedFieldV1(StrictLayer2V1Contract):
    state: ValueState
    value: str | None = None


class FieldProvenanceV1(StrictLayer2V1Contract):
    field: str
    source_path: str
    raw_value_hash: str | None = None
    raw_value_ref: str | None = None
    rule_id: str
    rule_version: str
    transformed_at: datetime
    validation_outcome: str

    @field_validator("transformed_at")
    @classmethod
    def transformed_at_must_be_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("transformed_at must be timezone-aware")
        return value.astimezone(UTC)


class NormalizedCustomerRecordV1(StrictLayer2V1Contract):
    schema_version: Literal["1.0"] = "1.0"
    tenant_id: str
    run_id: UUID
    step_id: UUID
    batch_sequence: int
    source_id: UUID
    asset_id: UUID
    asset_version: int
    source_record_id: str
    source_locator: str
    customer_id: ValuedFieldV1
    name: ValuedFieldV1
    email: ValuedFieldV1
    phone: ValuedFieldV1
    birth_date: ValuedFieldV1
    created_at: ValuedFieldV1
    ruleset_id: str
    ruleset_version: str
    record_checksum: str
    observed_at: datetime
    quality_disposition: Literal[
        "ACCEPTED",
        "ACCEPTED_WITH_WARNINGS",
        "QUARANTINED",
        "REJECTED_DUPLICATE",
    ]
    field_provenance: tuple[FieldProvenanceV1, ...]

    @field_validator("observed_at")
    @classmethod
    def observed_at_must_be_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("observed_at must be timezone-aware")
        return value.astimezone(UTC)
