"""Discriminated v3 operation run and result contracts."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal, cast
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from data_platform.layer1.contracts.v3.common import StrictLayer1V3Contract
from data_platform.layer1.domain.operation import OperationRun, OperationType, as_legacy_operation
from data_platform.shared.kernel.errors import redact_public_text

OperationStateName = Literal[
    "queued",
    "starting",
    "running",
    "succeeded",
    "partial_success",
    "failed",
    "cancel_requested",
    "cancelled",
    "timed_out",
]


class OperationFailure(StrictLayer1V3Contract):
    code: str = Field(pattern=r"^[A-Z][A-Z0-9_]+$")
    message: str = Field(min_length=1, max_length=256)
    retryable: bool
    details: dict[str, Any] | None = None


class ConnectionTestResultV3(StrictLayer1V3Contract):
    result_type: Literal["CONNECTION_TEST"] = "CONNECTION_TEST"
    connected: Literal[True] = True
    tested_at: datetime
    profile: str | None = None
    server_identity: str | None = None

    @field_validator("tested_at")
    @classmethod
    def tested_at_must_be_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("tested_at must be timezone-aware")
        return value.astimezone(UTC)


class LegacyDiscoveryResultV3(StrictLayer1V3Contract):
    result_type: Literal["RELATIONAL_DISCOVERY", "PDF_DISCOVERY"]
    complete: bool = True
    asset_count: int = Field(ge=0)


class DiscoveryCountersV3(StrictLayer1V3Contract):
    examined_count: int = Field(ge=0)
    included_count: int = Field(ge=0)
    excluded_count: int = Field(ge=0)
    added_count: int = Field(ge=0)
    unchanged_count: int = Field(ge=0)
    changed_count: int = Field(ge=0)
    reactivated_count: int = Field(ge=0)
    missing_count: int = Field(ge=0)
    deprecated_count: int = Field(ge=0)
    warning_count: int = Field(ge=0)
    invalid_count: int = Field(ge=0)


class RestDiscoveryResultV3(StrictLayer1V3Contract):
    result_type: Literal["REST_DISCOVERY"] = "REST_DISCOVERY"
    complete: bool
    profile: Literal["3.1.1"] = "3.1.1"
    document_checksum: str = Field(pattern=r"^[a-f0-9]{64}$")
    raw_snapshot_ref: str = Field(min_length=1, max_length=2048)
    service: dict[str, Any]
    counters: DiscoveryCountersV3


class McpDiscoveryResultV3(StrictLayer1V3Contract):
    result_type: Literal["MCP_DISCOVERY"] = "MCP_DISCOVERY"
    complete: bool
    profile: Literal["2025-11-25"] = "2025-11-25"
    raw_snapshot_ref: str = Field(min_length=1, max_length=2048)
    server: dict[str, Any]
    resource_count: int = Field(ge=0)
    template_count: int = Field(ge=0)
    tool_count: int = Field(ge=0)
    risk_counts: dict[str, int]
    policy_counts: dict[str, int]
    counters: DiscoveryCountersV3


OperationResultV3 = (
    ConnectionTestResultV3
    | LegacyDiscoveryResultV3
    | RestDiscoveryResultV3
    | McpDiscoveryResultV3
    | None
)


class OperationRunV3(StrictLayer1V3Contract):
    schema_version: Literal["3.0"] = "3.0"
    producer: Literal["data-platform-api"] = "data-platform-api"
    run_id: UUID
    source_id: UUID
    operation: Literal["connection_test", "discovery"]
    state: OperationStateName
    configuration_version: int = Field(ge=1)
    scope_version: int | None = Field(default=None, ge=1)
    correlation_id: UUID
    attempts: int = Field(ge=0)
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
    result: OperationResultV3 = None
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
    def state_payload_is_consistent(self) -> OperationRunV3:
        if self.operation == "discovery" and self.scope_version is None:
            raise ValueError("discovery requires scope_version")
        if self.operation == "connection_test" and self.scope_version is not None:
            raise ValueError("connection test requires null scope_version")
        if self.state in {"succeeded", "partial_success"}:
            if self.result is None or self.error is not None or self.completed_at is None:
                raise ValueError("successful run requires only a result")
        elif self.state == "failed":
            if self.error is None or self.result is not None or self.completed_at is None:
                raise ValueError("failed run requires only an error")
        elif self.state in {"cancelled", "timed_out"}:
            if self.result is not None or self.error is not None or self.completed_at is None:
                raise ValueError("cancelled or timed-out run requires only completion time")
        elif self.result is not None or self.error is not None or self.completed_at is not None:
            raise ValueError("active run cannot expose terminal output")
        return self

    @classmethod
    def from_domain(cls, run: OperationRun) -> OperationRunV3:
        result: OperationResultV3 = None
        error: OperationFailure | None = None
        if run.result_summary is not None:
            raw_summary = dict(run.result_summary)
            result_type = str(raw_summary.get("result_type", ""))
            if run.operation_type is OperationType.CONNECTION_TEST:
                tested_at_str = raw_summary.get("tested_at")
                tested_at = (
                    datetime.fromisoformat(str(tested_at_str))
                    if tested_at_str
                    else run.completed_at or run.created_at
                )
                result = ConnectionTestResultV3(
                    tested_at=tested_at,
                    profile=cast(str | None, raw_summary.get("profile")),
                    server_identity=cast(str | None, raw_summary.get("server_identity")),
                )
            elif result_type == "REST_DISCOVERY":
                result = RestDiscoveryResultV3.model_validate(raw_summary)
            elif result_type == "MCP_DISCOVERY":
                result = McpDiscoveryResultV3.model_validate(raw_summary)
            elif result_type in {"RELATIONAL_DISCOVERY", "PDF_DISCOVERY"}:
                raw_count = raw_summary.get("asset_count", raw_summary.get("candidate_count", 0))
                asset_count = int(raw_count) if isinstance(raw_count, int | str) else 0
                result = LegacyDiscoveryResultV3(
                    result_type=cast(Literal["RELATIONAL_DISCOVERY", "PDF_DISCOVERY"], result_type),
                    complete=bool(raw_summary.get("complete", True)),
                    asset_count=asset_count,
                )
            else:
                raw_count = raw_summary.get("asset_count", raw_summary.get("candidate_count", 0))
                asset_count = int(raw_count) if isinstance(raw_count, int | str) else 0
                result = LegacyDiscoveryResultV3(
                    result_type=(
                        "PDF_DISCOVERY"
                        if "examined_count" in raw_summary
                        else "RELATIONAL_DISCOVERY"
                    ),
                    complete=True,
                    asset_count=asset_count,
                )
        if run.error_code is not None:
            error = OperationFailure(
                code=run.error_code,
                message=redact_public_text(run.error_message or "Operation failed"),
                retryable=bool(run.retryable),
            )
        return cls(
            run_id=run.id,
            source_id=run.source_id,
            operation=as_legacy_operation(run.operation_type),
            state=run.state.value,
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
