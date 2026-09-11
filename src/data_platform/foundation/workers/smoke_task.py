"""Validated idempotent Celery consumer for the F000 smoke workflow."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID

from celery import Celery, Task
from pydantic import ValidationError

from data_platform.foundation.application.ports.smoke import SmokeRepository, SmokeRunRecord
from data_platform.foundation.application.use_cases.audit import AuditCommand, RecordAudit
from data_platform.foundation.application.use_cases.smoke import deterministic_result
from data_platform.foundation.contracts.smoke import SmokeTaskMessageV1
from data_platform.foundation.infrastructure.queue.smoke_publisher import SMOKE_TASK_NAME
from data_platform.shared.kernel.clock import Clock

logger = logging.getLogger(__name__)


class TransientSmokeFailure(Exception):
    """Internal retry signal with no raw dependency detail."""


class WorkerRetryRequested(Exception):
    """Request one bounded Celery retry after a durable attempt was recorded."""

    def __init__(self, countdown: int) -> None:
        super().__init__("transient smoke execution failure")
        self.countdown = countdown


@dataclass(frozen=True, slots=True)
class WorkerOutcome:
    status: str
    task_id: UUID | None
    attempt: int
    effective_result: bool = False


class SmokeTaskHandler:
    """Validate, claim, execute and compare-and-set one reference message."""

    def __init__(
        self,
        repository: SmokeRepository,
        clock: Clock,
        *,
        max_attempts: int,
        retention_hours: float,
        redelivery_after_seconds: float = 30,
        processor: Callable[[SmokeRunRecord], Mapping[str, object]] = deterministic_result,
        audit: RecordAudit | None = None,
    ) -> None:
        self._repository = repository
        self._clock = clock
        self._max_attempts = max_attempts
        self._retention = timedelta(hours=retention_hours)
        self._redelivery_after_seconds = redelivery_after_seconds
        self._processor = processor
        self._audit = audit

    def execute(self, raw_message: Mapping[str, object], *, execution_token: UUID) -> WorkerOutcome:
        started = time.perf_counter()
        try:
            message = SmokeTaskMessageV1.model_validate(raw_message)
        except ValidationError:
            self._log("rejected", None, 0, started, "MESSAGE_SCHEMA_INVALID")
            return WorkerOutcome("rejected", None, 0)
        if message.task_id != execution_token:
            self._log("rejected", message.task_id, 0, started, "EXECUTION_TOKEN_MISMATCH")
            return WorkerOutcome("rejected", message.task_id, 0)
        now = self._clock.now()
        claim = self._repository.claim(
            run_id=message.task_id,
            execution_token=execution_token,
            environment_id=message.environment_id,
            tenant_id=message.tenant_id,
            payload_checksum=message.payload_checksum,
            now=now,
            max_attempts=self._max_attempts,
            redelivery_after_seconds=self._redelivery_after_seconds,
        )
        if claim is None:
            self._log("missing", message.task_id, 0, started, "RUN_NOT_FOUND")
            return WorkerOutcome("missing", message.task_id, 0)
        if claim.outcome != "claimed":
            self._log(claim.outcome, message.task_id, claim.record.execution_attempt_count, started)
            self._record_audit(
                claim.record,
                result="denied" if claim.outcome == "conflict" else "failed",
                error_code={
                    "conflict": "EXECUTION_CONTEXT_MISMATCH",
                    "expired": "WORKER_DEADLINE_EXCEEDED",
                    "exhausted": "WORKER_RETRY_EXHAUSTED",
                }.get(claim.outcome),
            )
            return WorkerOutcome(
                claim.outcome, message.task_id, claim.record.execution_attempt_count
            )
        attempt = claim.record.execution_attempt_count
        try:
            result = dict(self._processor(claim.record))
        except TransientSmokeFailure as error:
            if attempt < self._max_attempts and self._clock.now() < claim.record.deadline_at:
                self._record_audit(
                    claim.record, result="failed", error_code="WORKER_RETRY_REQUESTED"
                )
                raise WorkerRetryRequested(2 ** (attempt - 1)) from error
            completed = self._complete_failure(
                claim.record,
                execution_token,
                "WORKER_RETRY_EXHAUSTED",
                "Smoke task execution retry budget was exhausted",
            )
            self._log("failed", message.task_id, attempt, started, "WORKER_RETRY_EXHAUSTED")
            self._record_audit(claim.record, result="failed", error_code="WORKER_RETRY_EXHAUSTED")
            return WorkerOutcome("failed", message.task_id, attempt, completed)
        except Exception:
            completed = self._complete_failure(
                claim.record,
                execution_token,
                "WORKER_EXECUTION_FAILED",
                "Smoke task execution failed",
            )
            self._log("failed", message.task_id, attempt, started, "WORKER_EXECUTION_FAILED")
            self._record_audit(claim.record, result="failed", error_code="WORKER_EXECUTION_FAILED")
            return WorkerOutcome("failed", message.task_id, attempt, completed)
        completed_at = self._clock.now()
        if completed_at >= claim.record.deadline_at:
            self._repository.materialize_timeout_scoped(
                run_id=claim.record.id,
                environment_id=claim.record.environment_id,
                tenant_id=claim.record.tenant_id,
                actor_id=claim.record.actor_id,
                now=completed_at,
                retained_until=completed_at + self._retention,
            )
            self._log("timed_out", message.task_id, attempt, started, "WORKER_DEADLINE_EXCEEDED")
            self._record_audit(claim.record, result="failed", error_code="WORKER_DEADLINE_EXCEEDED")
            return WorkerOutcome("timed_out", message.task_id, attempt)
        effective = self._repository.complete_success(
            run_id=claim.record.id,
            execution_token=execution_token,
            expected_row_version=claim.record.row_version,
            result=result,
            now=completed_at,
            retained_until=completed_at + self._retention,
        )
        self._log("succeeded" if effective else "duplicate", message.task_id, attempt, started)
        self._record_audit(
            claim.record,
            result="allowed" if effective else "failed",
            error_code=None if effective else "DUPLICATE_COMPLETION",
        )
        return WorkerOutcome(
            "succeeded" if effective else "duplicate", message.task_id, attempt, effective
        )

    def _complete_failure(
        self, record: SmokeRunRecord, execution_token: UUID, code: str, message: str
    ) -> bool:
        now = self._clock.now()
        return self._repository.complete_failure(
            run_id=record.id,
            execution_token=execution_token,
            expected_row_version=record.row_version,
            code=code,
            message=message,
            retryable=False,
            now=now,
            retained_until=now + self._retention,
        )

    def _record_audit(
        self,
        record: SmokeRunRecord,
        *,
        result: str,
        error_code: str | None,
    ) -> None:
        if self._audit is None:
            return
        self._audit.execute(
            AuditCommand(
                actor_id=record.actor_id,
                action="smoke.execute",
                target_type="smoke_run",
                target_id=record.id,
                environment_id=record.environment_id,
                tenant_id=record.tenant_id,
                correlation_id=record.correlation_id,
                result=result,  # type: ignore[arg-type]
                error_code=error_code,
            )
        )

    @staticmethod
    def _log(
        state: str,
        task_id: UUID | None,
        attempt: int,
        started: float,
        error_code: str | None = None,
    ) -> None:
        logger.info(
            "smoke worker transition",
            extra={
                "operation": "smoke.execute",
                "state": state,
                "duration_ms": round((time.perf_counter() - started) * 1000),
                "task_id": str(task_id) if task_id else None,
                "attempt": attempt,
                "error_code": error_code,
            },
        )


def register_smoke_task(
    app: Celery,
    handler: SmokeTaskHandler,
    *,
    max_attempts: int,
    soft_time_limit: float,
    hard_time_limit: float,
) -> Task:
    """Register exactly one bounded task on the shared Celery application."""

    @app.task(  # type: ignore[untyped-decorator]
        bind=True,
        name=SMOKE_TASK_NAME,
        acks_late=True,
        reject_on_worker_lost=True,
        ignore_result=True,
        soft_time_limit=soft_time_limit,
        time_limit=hard_time_limit,
        max_retries=max_attempts - 1,
    )
    def run(task: Task, message: Mapping[str, object]) -> dict[str, object]:
        try:
            execution_token = UUID(str(task.request.id))
        except ValueError:
            return {"status": "rejected", "error_code": "EXECUTION_TOKEN_INVALID"}
        try:
            outcome = handler.execute(message, execution_token=execution_token)
        except WorkerRetryRequested as retry:
            raise task.retry(countdown=retry.countdown, max_retries=max_attempts - 1) from retry
        return {
            "status": outcome.status,
            "task_id": str(outcome.task_id) if outcome.task_id else None,
            "attempt": outcome.attempt,
            "effective_result": outcome.effective_result,
        }

    return run
