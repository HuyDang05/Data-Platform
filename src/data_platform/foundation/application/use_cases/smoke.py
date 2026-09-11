"""Application policy for durable idempotent diagnostic smoke runs."""

from __future__ import annotations

import hashlib
import json
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID, uuid4

from data_platform.foundation.application.ports.smoke import (
    NewSmokeRun,
    SmokePublisher,
    SmokeRepository,
    SmokeRunRecord,
)
from data_platform.foundation.contracts.health import ApplicationBuild as BuildContract
from data_platform.foundation.contracts.smoke import (
    IdempotencyKey,
    SmokeFailure,
    SmokeResult,
    SmokeRunRequest,
    SmokeRunResponse,
    SmokeTaskMessageV1,
)
from data_platform.shared.kernel.build import ApplicationBuild
from data_platform.shared.kernel.clock import Clock
from data_platform.shared.kernel.errors import PlatformError

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class SmokeAccessContext:
    environment_id: str
    tenant_id: str
    actor_id: str
    correlation_id: UUID


@dataclass(frozen=True, slots=True)
class SubmitSmokeResult:
    run: SmokeRunResponse
    created: bool


def canonical_request_fingerprint(request: SmokeRunRequest) -> str:
    """Hash exact canonical JSON for conflict detection and deterministic results."""
    canonical = json.dumps(
        request.model_dump(mode="json"),
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def may_claim(record: SmokeRunRecord, *, now: datetime, max_attempts: int) -> bool:
    """Return whether an active record remains inside deadline and attempt budgets."""
    return (
        record.state in {"queued", "running"}
        and now < record.deadline_at
        and record.execution_attempt_count < max_attempts
    )


def deadline_failure(record: SmokeRunRecord) -> tuple[str, str] | None:
    """Select the stable terminal reason without changing an existing terminal state."""
    if record.terminal:
        return None
    if record.dispatch_state == "unconfirmed":
        return (
            "DISPATCH_UNCONFIRMED",
            "Smoke task dispatch was not confirmed before its deadline",
        )
    return ("WORKER_DEADLINE_EXCEEDED", "Smoke task did not complete before its deadline")


def deterministic_result(record: SmokeRunRecord) -> dict[str, object]:
    """Return a result derived only from the accepted request fingerprint."""
    return {"probe": "pong", "input_sha256": record.request_fingerprint}


def smoke_response(record: SmokeRunRecord, build: ApplicationBuild) -> SmokeRunResponse:
    result = SmokeResult.model_validate(record.result_payload) if record.result_payload else None
    error = (
        SmokeFailure(
            code=record.error_code,
            message=record.error_message,
            retryable=record.retryable,
        )
        if record.error_code is not None
        and record.error_message is not None
        and record.retryable is not None
        else None
    )
    return SmokeRunResponse(
        task_id=record.id,
        state=record.state,  # type: ignore[arg-type]
        dispatch_state=record.dispatch_state,  # type: ignore[arg-type]
        idempotency_key=record.idempotency_key,
        input_sha256=record.request_fingerprint,
        correlation_id=record.correlation_id,
        environment_id=record.environment_id,
        tenant_id=record.tenant_id,
        execution_attempt_count=record.execution_attempt_count,
        dispatch_attempt_count=record.dispatch_attempt_count,
        deadline_at=record.deadline_at,
        created_at=record.created_at,
        updated_at=record.updated_at,
        completed_at=record.completed_at,
        build=BuildContract.from_build(build),
        result=result,
        error=error,
    )


class SubmitSmoke:
    """Persist an intent before a bounded publish and recover same-key submissions."""

    def __init__(
        self,
        repository: SmokeRepository,
        publisher: SmokePublisher,
        clock: Clock,
        build: ApplicationBuild,
        *,
        deadline_seconds: float,
        retention_hours: float,
        id_factory: Callable[[], UUID] = uuid4,
    ) -> None:
        self._repository = repository
        self._publisher = publisher
        self._clock = clock
        self._build = build
        self._deadline = timedelta(seconds=deadline_seconds)
        self._retention = timedelta(hours=retention_hours)
        self._id_factory = id_factory

    def execute(
        self,
        request: SmokeRunRequest,
        *,
        idempotency_key: str,
        context: SmokeAccessContext,
    ) -> SubmitSmokeResult:
        started = time.perf_counter()
        key = IdempotencyKey(value=idempotency_key).value
        fingerprint = canonical_request_fingerprint(request)
        now = self._clock.now()
        inserted = self._repository.insert_or_fetch(
            NewSmokeRun(
                id=self._id_factory(),
                environment_id=context.environment_id,
                tenant_id=context.tenant_id,
                actor_id=context.actor_id,
                idempotency_key=key,
                request_fingerprint=fingerprint,
                request_payload=request.payload.model_dump(mode="json"),
                correlation_id=context.correlation_id,
                deadline_at=now + self._deadline,
                retained_until=now + self._retention,
                build_version=self._build.application_version,
                source_revision=self._build.source_revision,
                created_at=now,
            )
        )
        record = inserted.record
        if record.request_fingerprint != fingerprint:
            raise PlatformError(
                code="IDEMPOTENCY_CONFLICT",
                message="Idempotency key is already associated with a different payload",
                retryable=False,
            )
        if now >= record.deadline_at and not record.terminal:
            timed_out = self._repository.materialize_timeout_scoped(
                run_id=record.id,
                environment_id=context.environment_id,
                tenant_id=context.tenant_id,
                actor_id=context.actor_id,
                now=now,
                retained_until=now + self._retention,
            )
            record = timed_out or record
        should_publish = (
            not record.terminal
            and record.state == "queued"
            and record.dispatch_state in {"pending", "unconfirmed"}
            and now < record.deadline_at
        )
        if should_publish:
            message = SmokeTaskMessageV1(
                schema_version="1.0",
                producer="data-platform-api",
                task_id=record.id,
                idempotency_key=record.idempotency_key,
                payload_checksum=record.request_fingerprint,
                correlation_id=record.correlation_id,
                environment_id=record.environment_id,
                tenant_id=record.tenant_id,
                deadline_at=record.deadline_at,
                published_at=now,
            )
            outcome = self._publisher.publish(message.model_dump(mode="json"), task_id=record.id)
            record = self._repository.record_dispatch(
                run_id=record.id,
                attempts=outcome.attempts,
                confirmed=outcome.confirmed,
                now=self._clock.now(),
            )
            if not outcome.confirmed:
                raise PlatformError(
                    code="PUBLISH_UNCONFIRMED",
                    message="Smoke task dispatch could not be confirmed",
                    retryable=True,
                    details={
                        "dependency": "broker",
                        "task_id": str(record.id),
                        "status_url": f"/api/v1/smoke-runs/{record.id}",
                    },
                )
        logger.info(
            "smoke submit completed",
            extra={
                "operation": "smoke.submit",
                "state": record.state,
                "duration_ms": round((time.perf_counter() - started) * 1000),
                "correlation_id": str(context.correlation_id),
                "environment_id": context.environment_id,
                "tenant_id": context.tenant_id,
                "task_id": str(record.id),
                "attempt": record.dispatch_attempt_count,
            },
        )
        return SubmitSmokeResult(smoke_response(record, self._build), inserted.created)


class GetSmoke:
    """Read one authorized run and materialize its deadline when necessary."""

    def __init__(
        self,
        repository: SmokeRepository,
        clock: Clock,
        build: ApplicationBuild,
        *,
        retention_hours: float,
    ) -> None:
        self._repository = repository
        self._clock = clock
        self._build = build
        self._retention = timedelta(hours=retention_hours)

    def execute(self, run_id: UUID, *, context: SmokeAccessContext) -> SmokeRunResponse:
        now = self._clock.now()
        record = self._repository.materialize_timeout_scoped(
            run_id=run_id,
            environment_id=context.environment_id,
            tenant_id=context.tenant_id,
            actor_id=context.actor_id,
            now=now,
            retained_until=now + self._retention,
        )
        if record is None:
            raise PlatformError(
                code="NOT_FOUND", message="Smoke run was not found", retryable=False
            )
        return smoke_response(record, self._build)
