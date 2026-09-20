"""Durable Layer 1 operation identity and state rules."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum
from typing import Literal
from uuid import UUID, uuid4

_IDEMPOTENCY_KEY = re.compile(r"^[A-Za-z0-9._:-]+$")
_SHA256 = re.compile(r"^[a-f0-9]{64}$")


def _aware(value: datetime, field: str) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{field} must be timezone-aware")
    return value


class OperationType(StrEnum):
    CONNECTION_TEST = "connection_test"
    DISCOVERY = "discovery"
    INDEX_DOCUMENT = "index_document"
    CLASSIFY_ASSET = "classify_asset"


def as_legacy_operation(operation_type: OperationType) -> Literal["connection_test", "discovery"]:
    if operation_type is OperationType.INDEX_DOCUMENT:
        raise ValueError("index_document is not a v1/v2/v3 operation")
    if operation_type is OperationType.CLASSIFY_ASSET:
        raise ValueError("classify_asset is not a v1/v2/v3 operation")
    if operation_type is OperationType.DISCOVERY:
        return "discovery"
    return "connection_test"


class OperationState(StrEnum):
    QUEUED = "queued"
    STARTING = "starting"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    PARTIAL_SUCCESS = "partial_success"
    FAILED = "failed"
    CANCEL_REQUESTED = "cancel_requested"
    CANCELLED = "cancelled"
    TIMED_OUT = "timed_out"


class DispatchState(StrEnum):
    PENDING = "pending"
    PUBLISHED = "published"
    UNCONFIRMED = "unconfirmed"


def operation_request_fingerprint(
    operation_type: OperationType,
    configuration_version: int,
    scope_version: int | None,
) -> str:
    canonical = json.dumps(
        {
            "configuration_version": configuration_version,
            "operation": operation_type.value,
            "scope_version": scope_version,
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode()
    return hashlib.sha256(canonical).hexdigest()


def index_document_request_fingerprint(
    document_asset_id: UUID,
    document_asset_version: int,
    content_checksum: str,
    indexing_policy_version: str,
) -> str:
    if _SHA256.fullmatch(content_checksum) is None:
        raise ValueError("content checksum must be SHA-256")
    canonical = json.dumps(
        {
            "content_checksum": content_checksum,
            "document_asset_id": str(document_asset_id),
            "document_asset_version": document_asset_version,
            "indexing_policy_version": indexing_policy_version,
            "operation": OperationType.INDEX_DOCUMENT.value,
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode()
    return hashlib.sha256(canonical).hexdigest()


def classify_asset_request_fingerprint(
    *,
    tenant_id: str,
    asset_id: UUID,
    asset_version: int,
    classification_mode: str,
    policy_version: str,
    input_fingerprint: str,
) -> str:
    if _SHA256.fullmatch(input_fingerprint) is None:
        raise ValueError("input fingerprint must be SHA-256")
    if asset_version < 1:
        raise ValueError("asset version must be positive")
    canonical = json.dumps(
        {
            "asset_id": str(asset_id),
            "asset_version": asset_version,
            "classification_mode": classification_mode,
            "input_fingerprint": input_fingerprint,
            "operation": OperationType.CLASSIFY_ASSET.value,
            "policy_version": policy_version,
            "tenant_id": tenant_id,
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode()
    return hashlib.sha256(canonical).hexdigest()


@dataclass(frozen=True, slots=True)
class OperationRequest:
    tenant_id: str
    source_id: UUID
    operation_type: OperationType
    idempotency_key: str
    request_fingerprint: str
    run_id: UUID
    created_at: datetime

    def __post_init__(self) -> None:
        if (
            not 8 <= len(self.idempotency_key) <= 128
            or _IDEMPOTENCY_KEY.fullmatch(self.idempotency_key) is None
        ):
            raise ValueError("idempotency key must contain 8-128 characters")
        if _SHA256.fullmatch(self.request_fingerprint) is None:
            raise ValueError("request fingerprint must be SHA-256")
        _aware(self.created_at, "created_at")


@dataclass(frozen=True, slots=True)
class OperationRun:
    id: UUID
    tenant_id: str
    source_id: UUID
    operation_type: OperationType
    state: OperationState
    dispatch_state: DispatchState
    configuration_version: int
    scope_version: int | None
    request_fingerprint: str
    correlation_id: UUID
    execution_token: UUID | None
    dispatch_attempt_count: int
    execution_attempt_count: int
    deadline_at: datetime
    result_summary: Mapping[str, object] | None
    error_code: str | None
    error_message: str | None
    retryable: bool | None
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    updated_at: datetime
    row_version: int

    def __post_init__(self) -> None:
        _aware(self.created_at, "created_at")
        _aware(self.updated_at, "updated_at")
        _aware(self.deadline_at, "deadline_at")
        if self.started_at is not None:
            _aware(self.started_at, "started_at")
        if self.completed_at is not None:
            _aware(self.completed_at, "completed_at")
        if self.configuration_version < 1:
            raise ValueError("configuration version must be positive")
        if self.operation_type is OperationType.DISCOVERY and (
            self.scope_version is None or self.scope_version < 1
        ):
            raise ValueError("discovery requires a positive scope version")
        unscoped = {
            OperationType.CONNECTION_TEST,
            OperationType.INDEX_DOCUMENT,
            OperationType.CLASSIFY_ASSET,
        }
        if self.operation_type in unscoped and self.scope_version is not None:
            raise ValueError("connection test, index document, and classify must not pin a scope")
        if _SHA256.fullmatch(self.request_fingerprint) is None:
            raise ValueError("request fingerprint must be SHA-256")
        if self.deadline_at <= self.created_at:
            raise ValueError("deadline must follow creation")
        if (
            self.row_version < 1
            or min(self.dispatch_attempt_count, self.execution_attempt_count) < 0
        ):
            raise ValueError("operation counters are invalid")
        if self.state is OperationState.RUNNING and (
            self.execution_token is None or self.started_at is None
        ):
            raise ValueError("running operation requires a claim token and start time")
        if self.state in {OperationState.SUCCEEDED, OperationState.PARTIAL_SUCCESS} and (
            self.result_summary is None or self.error_code is not None or self.completed_at is None
        ):
            raise ValueError("successful operation requires only a result")
        if self.state is OperationState.FAILED and (
            self.error_code is None
            or self.error_message is None
            or self.retryable is None
            or self.completed_at is None
            or self.result_summary is not None
        ):
            raise ValueError("failed operation requires only a safe error")
        if self.state in {
            OperationState.QUEUED,
            OperationState.STARTING,
            OperationState.RUNNING,
            OperationState.CANCEL_REQUESTED,
        } and (
            self.result_summary is not None
            or self.error_code is not None
            or self.completed_at is not None
        ):
            raise ValueError("active operation cannot contain terminal output")
        if self.state in {OperationState.CANCELLED, OperationState.TIMED_OUT} and (
            self.completed_at is None
            or self.result_summary is not None
            or self.error_code is not None
        ):
            raise ValueError("cancelled or timed-out operation requires only completion time")

    @property
    def terminal(self) -> bool:
        return self.state in {
            OperationState.SUCCEEDED,
            OperationState.PARTIAL_SUCCESS,
            OperationState.FAILED,
            OperationState.CANCELLED,
            OperationState.TIMED_OUT,
        }

    def with_dispatch(self, *, confirmed: bool, attempts: int, now: datetime) -> OperationRun:
        _aware(now, "updated_at")
        if attempts < 1:
            raise ValueError("dispatch attempts must be positive")
        return replace(
            self,
            dispatch_state=DispatchState.PUBLISHED if confirmed else DispatchState.UNCONFIRMED,
            dispatch_attempt_count=self.dispatch_attempt_count + attempts,
            updated_at=now,
            row_version=self.row_version + 1,
        )

    @classmethod
    def queued(
        cls,
        *,
        tenant_id: str,
        source_id: UUID,
        operation_type: OperationType,
        configuration_version: int,
        scope_version: int | None,
        correlation_id: UUID,
        created_at: datetime,
        deadline_at: datetime,
        run_id: UUID | None = None,
        request_fingerprint: str | None = None,
    ) -> OperationRun:
        fingerprint = request_fingerprint or operation_request_fingerprint(
            operation_type, configuration_version, scope_version
        )
        return cls(
            id=run_id or uuid4(),
            tenant_id=tenant_id,
            source_id=source_id,
            operation_type=operation_type,
            state=OperationState.QUEUED,
            dispatch_state=DispatchState.PENDING,
            configuration_version=configuration_version,
            scope_version=scope_version,
            request_fingerprint=fingerprint,
            correlation_id=correlation_id,
            execution_token=None,
            dispatch_attempt_count=0,
            execution_attempt_count=0,
            deadline_at=deadline_at,
            result_summary=None,
            error_code=None,
            error_message=None,
            retryable=None,
            created_at=created_at,
            started_at=None,
            completed_at=None,
            updated_at=created_at,
            row_version=1,
        )

    def begin_starting(self, *, now: datetime) -> OperationRun:
        if self.state is not OperationState.QUEUED:
            raise ValueError("only a queued operation can begin starting")
        _aware(now, "updated_at")
        return replace(
            self,
            state=OperationState.STARTING,
            updated_at=now,
            row_version=self.row_version + 1,
        )

    def start(self, *, execution_token: UUID, now: datetime) -> OperationRun:
        if self.state not in {OperationState.QUEUED, OperationState.STARTING}:
            raise ValueError("only a queued or starting operation can start")
        _aware(now, "started_at")
        return replace(
            self,
            state=OperationState.RUNNING,
            execution_token=execution_token,
            execution_attempt_count=self.execution_attempt_count + 1,
            started_at=now,
            updated_at=now,
            row_version=self.row_version + 1,
        )

    def succeed(self, result: Mapping[str, object], *, now: datetime) -> OperationRun:
        if self.state is not OperationState.RUNNING:
            raise ValueError("only a running operation can succeed")
        _aware(now, "completed_at")
        return replace(
            self,
            state=OperationState.SUCCEEDED,
            result_summary=dict(result),
            completed_at=now,
            updated_at=now,
            row_version=self.row_version + 1,
        )

    def partial(self, result: Mapping[str, object], *, now: datetime) -> OperationRun:
        if self.state is not OperationState.RUNNING:
            raise ValueError("only a running operation can partially succeed")
        _aware(now, "completed_at")
        return replace(
            self,
            state=OperationState.PARTIAL_SUCCESS,
            result_summary=dict(result),
            completed_at=now,
            updated_at=now,
            row_version=self.row_version + 1,
        )

    def request_cancel(self, *, now: datetime) -> OperationRun:
        if self.state not in {
            OperationState.QUEUED,
            OperationState.STARTING,
            OperationState.RUNNING,
        }:
            raise ValueError("terminal operation is immutable")
        _aware(now, "updated_at")
        return replace(
            self,
            state=OperationState.CANCEL_REQUESTED,
            updated_at=now,
            row_version=self.row_version + 1,
        )

    def cancel(self, *, now: datetime) -> OperationRun:
        if self.state is not OperationState.CANCEL_REQUESTED:
            raise ValueError("only a cancel-requested operation can cancel")
        _aware(now, "completed_at")
        return replace(
            self,
            state=OperationState.CANCELLED,
            completed_at=now,
            updated_at=now,
            row_version=self.row_version + 1,
        )

    def timeout(self, *, now: datetime) -> OperationRun:
        if self.terminal:
            raise ValueError("terminal operation is immutable")
        _aware(now, "completed_at")
        return replace(
            self,
            state=OperationState.TIMED_OUT,
            completed_at=now,
            updated_at=now,
            row_version=self.row_version + 1,
        )

    def fail(
        self,
        *,
        code: str,
        message: str,
        retryable: bool,
        now: datetime,
    ) -> OperationRun:
        if self.state not in {
            OperationState.QUEUED,
            OperationState.STARTING,
            OperationState.RUNNING,
            OperationState.CANCEL_REQUESTED,
        }:
            raise ValueError("terminal operation is immutable")
        _aware(now, "completed_at")
        return replace(
            self,
            state=OperationState.FAILED,
            result_summary=None,
            error_code=code,
            error_message=message,
            retryable=retryable,
            completed_at=now,
            updated_at=now,
            row_version=self.row_version + 1,
        )
