"""Discriminated v2 operation run and result contracts."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal, cast
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from data_platform.layer1.contracts.v2.common import StrictLayer1V2Contract
from data_platform.layer1.domain.operation import OperationRun, OperationType, as_legacy_operation


class OperationFailure(StrictLayer1V2Contract):
    code: str = Field(pattern=r"^[A-Z][A-Z0-9_]+$")
    message: str = Field(min_length=1, max_length=256)
    retryable: bool


class ConnectionTestResultV2(StrictLayer1V2Contract):
    result_type: Literal["CONNECTION_TEST"] = "CONNECTION_TEST"
    connected: Literal[True] = True
    tested_at: datetime
    read_verification: Literal["VERIFIED_OBJECT", "UNVERIFIED_EMPTY", "NOT_APPLICABLE"] = (
        "NOT_APPLICABLE"
    )

    @field_validator("tested_at")
    @classmethod
    def tested_at_must_be_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("tested_at must be timezone-aware")
        return value.astimezone(UTC)


class RelationalDiscoveryResultV2(StrictLayer1V2Contract):
    result_type: Literal["RELATIONAL_DISCOVERY"] = "RELATIONAL_DISCOVERY"
    asset_count: int = Field(ge=0)
    changed_count: int = Field(ge=0)
    unchanged_count: int = Field(ge=0)
    not_observed_count: int = Field(ge=0)


class PdfDiscoveryResultV2(StrictLayer1V2Contract):
    result_type: Literal["PDF_DISCOVERY"] = "PDF_DISCOVERY"
    examined_count: int = Field(ge=0)
    in_scope_count: int = Field(ge=0)
    candidate_count: int = Field(ge=0)
    added_count: int = Field(ge=0)
    unchanged_count: int = Field(ge=0)
    changed_count: int = Field(ge=0)
    reactivated_count: int = Field(ge=0)
    inconclusive_count: int = Field(ge=0)
    missing_count: int = Field(ge=0)
    skipped_non_pdf_count: int = Field(ge=0)
    warning_count: int = Field(ge=0)
    invalid_count: int = Field(ge=0)
    failed_item_count: int = Field(ge=0)


OperationResultV2 = (
    ConnectionTestResultV2 | RelationalDiscoveryResultV2 | PdfDiscoveryResultV2 | None
)


class OperationRunV2(StrictLayer1V2Contract):
    schema_version: Literal["2.0"] = "2.0"
    producer: Literal["data-platform-api"] = "data-platform-api"
    run_id: UUID
    source_id: UUID
    operation: Literal["connection_test", "discovery"]
    state: Literal["queued", "running", "succeeded", "failed"]
    configuration_version: int = Field(ge=1)
    scope_version: int | None = Field(default=None, ge=1)
    correlation_id: UUID
    attempts: int = Field(ge=0, le=2)
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
    result: OperationResultV2 = None
    error: OperationFailure | None = None

    @field_validator("created_at", "started_at", "completed_at")
    @classmethod
    def timestamps_must_be_utc(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("timestamp must be timezone-aware")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def state_payload_is_consistent(self) -> OperationRunV2:
        if self.operation == "discovery" and self.scope_version is None:
            raise ValueError("discovery requires scope_version")
        if self.operation == "connection_test" and self.scope_version is not None:
            raise ValueError("connection test requires null scope_version")
        if self.state == "succeeded":
            if self.result is None or self.error is not None or self.completed_at is None:
                raise ValueError("succeeded run requires only a result")
        elif self.state == "failed":
            if self.error is None or self.result is not None or self.completed_at is None:
                raise ValueError("failed run requires only an error")
        elif self.result is not None or self.error is not None or self.completed_at is not None:
            raise ValueError("active run cannot expose terminal output")
        return self

    @classmethod
    def from_domain(cls, run: OperationRun) -> OperationRunV2:
        result: OperationResultV2 = None
        error: OperationFailure | None = None
        if run.result_summary is not None:
            if run.operation_type is OperationType.CONNECTION_TEST:
                raw_summary = dict(run.result_summary)
                tested_at_str = raw_summary.get("tested_at")
                tested_at = (
                    datetime.fromisoformat(str(tested_at_str))
                    if tested_at_str
                    else run.completed_at or run.created_at
                )
                raw_verification = str(raw_summary.get("read_verification", "NOT_APPLICABLE"))
                if raw_verification not in {
                    "VERIFIED_OBJECT",
                    "UNVERIFIED_EMPTY",
                    "NOT_APPLICABLE",
                }:
                    raw_verification = "NOT_APPLICABLE"
                result = ConnectionTestResultV2(
                    connected=True,
                    tested_at=tested_at,
                    read_verification=cast(
                        Literal["VERIFIED_OBJECT", "UNVERIFIED_EMPTY", "NOT_APPLICABLE"],
                        raw_verification,
                    ),
                )
            else:
                raw_summary = dict(run.result_summary)
                if "examined_count" in raw_summary:
                    result = PdfDiscoveryResultV2.model_validate(raw_summary)
                else:
                    result = RelationalDiscoveryResultV2.model_validate(raw_summary)
        if run.error_code is not None:
            error = OperationFailure(
                code=run.error_code,
                message=run.error_message or "Operation failed",
                retryable=bool(run.retryable),
            )
        return cls(
            run_id=run.id,
            source_id=run.source_id,
            operation=as_legacy_operation(run.operation_type),
            state=cast(
                Literal["queued", "running", "succeeded", "failed"],
                run.state.value
                if run.state.value in {"queued", "running", "succeeded", "failed"}
                else "failed",
            ),
            configuration_version=run.configuration_version,
            scope_version=run.scope_version,
            correlation_id=run.correlation_id,
            attempts=run.execution_attempt_count,
            created_at=run.created_at,
            started_at=run.started_at,
            completed_at=run.completed_at,
            result=result,
            error=error,
        )
