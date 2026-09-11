"""Transactional PostgreSQL repository for durable diagnostic smoke runs."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from datetime import datetime, timedelta
from typing import Any, cast
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.exc import IntegrityError

from data_platform.foundation.application.ports.smoke import (
    ClaimSmokeRunResult,
    InsertSmokeRunResult,
    NewSmokeRun,
    SmokeRunRecord,
)
from data_platform.foundation.infrastructure.db.models import DispatchState, SmokeRun, SmokeState
from data_platform.foundation.infrastructure.db.session import DatabaseRuntime

logger = logging.getLogger(__name__)


def _record(row: SmokeRun) -> SmokeRunRecord:
    return SmokeRunRecord(
        id=row.id,
        schema_version=row.schema_version,
        producer=row.producer,
        environment_id=row.environment_id,
        tenant_id=row.tenant_id,
        actor_id=row.actor_id,
        idempotency_key=row.idempotency_key,
        request_fingerprint=row.request_fingerprint,
        request_payload=dict(row.request_payload),
        correlation_id=row.correlation_id,
        state=row.state,
        dispatch_state=row.dispatch_state,
        dispatch_attempt_count=row.dispatch_attempt_count,
        execution_attempt_count=row.execution_attempt_count,
        execution_token=row.execution_token,
        deadline_at=row.deadline_at,
        result_payload=dict(row.result_payload) if row.result_payload is not None else None,
        error_code=row.error_code,
        error_message=row.error_message,
        retryable=row.retryable,
        build_version=row.build_version,
        source_revision=row.source_revision,
        created_at=row.created_at,
        updated_at=row.updated_at,
        started_at=row.started_at,
        completed_at=row.completed_at,
        retained_until=row.retained_until,
        row_version=row.row_version,
    )


class SqlSmokeRepository:
    """Keep all idempotency and transition decisions inside database transactions."""

    def __init__(self, database: DatabaseRuntime) -> None:
        self._database = database

    def insert_or_fetch(self, new_run: NewSmokeRun) -> InsertSmokeRunResult:
        created = False
        with self._database.session() as session:
            try:
                with session.begin_nested():
                    session.add(
                        SmokeRun(
                            id=new_run.id,
                            schema_version="1.0",
                            producer="data-platform-api",
                            environment_id=new_run.environment_id,
                            tenant_id=new_run.tenant_id,
                            actor_id=new_run.actor_id,
                            idempotency_key=new_run.idempotency_key,
                            request_fingerprint=new_run.request_fingerprint,
                            request_payload=dict(new_run.request_payload),
                            correlation_id=new_run.correlation_id,
                            state=SmokeState.QUEUED,
                            dispatch_state=DispatchState.PENDING,
                            dispatch_attempt_count=0,
                            execution_attempt_count=0,
                            execution_token=None,
                            deadline_at=new_run.deadline_at,
                            result_payload=None,
                            error_code=None,
                            error_message=None,
                            retryable=None,
                            build_version=new_run.build_version,
                            source_revision=new_run.source_revision,
                            created_at=new_run.created_at,
                            updated_at=new_run.created_at,
                            started_at=None,
                            completed_at=None,
                            retained_until=new_run.retained_until,
                            row_version=1,
                        )
                    )
                    session.flush()
                    created = True
            except IntegrityError as error:
                diagnostic = getattr(error.orig, "diag", None)
                constraint_name = getattr(diagnostic, "constraint_name", None)
                if constraint_name != "uq_smoke_runs_scoped_idempotency":
                    logger.error(
                        "smoke insert constraint failed",
                        extra={
                            "operation": "smoke.insert",
                            "error_code": str(constraint_name or "DATABASE_INTEGRITY_ERROR"),
                        },
                    )
                    raise
                created = False
            row = session.scalar(
                select(SmokeRun).where(
                    SmokeRun.environment_id == new_run.environment_id,
                    SmokeRun.tenant_id == new_run.tenant_id,
                    SmokeRun.actor_id == new_run.actor_id,
                    SmokeRun.idempotency_key == new_run.idempotency_key,
                )
            )
            if row is None:
                logger.error(
                    "smoke repository invariant failed",
                    extra={"operation": "smoke.insert", "error_code": "SMOKE_ROW_NOT_VISIBLE"},
                )
                raise RuntimeError("idempotent smoke row was not visible after insert conflict")
            return InsertSmokeRunResult(_record(row), created)

    def get_scoped(
        self, *, run_id: UUID, environment_id: str, tenant_id: str, actor_id: str
    ) -> SmokeRunRecord | None:
        with self._database.session() as session:
            row = session.scalar(
                select(SmokeRun).where(
                    SmokeRun.id == run_id,
                    SmokeRun.environment_id == environment_id,
                    SmokeRun.tenant_id == tenant_id,
                    SmokeRun.actor_id == actor_id,
                )
            )
            return _record(row) if row is not None else None

    def record_dispatch(
        self, *, run_id: UUID, attempts: int, confirmed: bool, now: datetime
    ) -> SmokeRunRecord:
        with self._database.session() as session:
            row = session.scalar(select(SmokeRun).where(SmokeRun.id == run_id).with_for_update())
            if row is None:
                logger.error(
                    "smoke repository invariant failed",
                    extra={"operation": "smoke.dispatch", "error_code": "SMOKE_ROW_DISAPPEARED"},
                )
                raise RuntimeError("durable smoke row disappeared before publish update")
            if not _record(row).terminal:
                execution_started = row.state == SmokeState.RUNNING
                row.dispatch_attempt_count += attempts
                row.dispatch_state = (
                    DispatchState.PUBLISHED if confirmed else DispatchState.UNCONFIRMED
                )
                row.updated_at = now
                if not execution_started:
                    row.row_version += 1
                session.flush()
            return _record(row)

    def claim(
        self,
        *,
        run_id: UUID,
        execution_token: UUID,
        environment_id: str,
        tenant_id: str,
        payload_checksum: str,
        now: datetime,
        max_attempts: int,
        redelivery_after_seconds: float,
    ) -> ClaimSmokeRunResult | None:
        with self._database.session() as session:
            row = session.scalar(select(SmokeRun).where(SmokeRun.id == run_id).with_for_update())
            if row is None:
                return None
            current = _record(row)
            if (
                current.environment_id != environment_id
                or current.tenant_id != tenant_id
                or current.request_fingerprint != payload_checksum
            ):
                return ClaimSmokeRunResult("conflict", current)
            if current.terminal:
                return ClaimSmokeRunResult("terminal", current)
            if now >= current.deadline_at:
                self._timeout_row(row, now=now, retained_until=current.retained_until)
                session.flush()
                return ClaimSmokeRunResult("expired", _record(row))
            if current.execution_attempt_count >= max_attempts:
                self._fail_row(
                    row,
                    code="WORKER_RETRY_EXHAUSTED",
                    message="Smoke task execution retry budget was exhausted",
                    retryable=False,
                    now=now,
                    retained_until=current.retained_until,
                )
                session.flush()
                return ClaimSmokeRunResult("exhausted", _record(row))
            if current.state == SmokeState.RUNNING:
                if current.execution_token != execution_token:
                    return ClaimSmokeRunResult("conflict", current)
                if current.updated_at > now - timedelta(seconds=redelivery_after_seconds):
                    return ClaimSmokeRunResult("duplicate", current)
            row.state = SmokeState.RUNNING
            row.execution_token = execution_token
            row.execution_attempt_count += 1
            row.started_at = row.started_at or now
            row.updated_at = now
            row.row_version += 1
            session.flush()
            return ClaimSmokeRunResult("claimed", _record(row))

    def complete_success(
        self,
        *,
        run_id: UUID,
        execution_token: UUID,
        expected_row_version: int,
        result: Mapping[str, object],
        now: datetime,
        retained_until: datetime,
    ) -> bool:
        with self._database.session() as session:
            changed = cast(
                CursorResult[Any],
                session.execute(
                    update(SmokeRun)
                    .where(
                        SmokeRun.id == run_id,
                        SmokeRun.state == SmokeState.RUNNING,
                        SmokeRun.execution_token == execution_token,
                        SmokeRun.row_version == expected_row_version,
                    )
                    .values(
                        state=SmokeState.SUCCEEDED,
                        result_payload=dict(result),
                        error_code=None,
                        error_message=None,
                        retryable=None,
                        completed_at=now,
                        updated_at=now,
                        retained_until=retained_until,
                        row_version=SmokeRun.row_version + 1,
                    )
                ),
            ).rowcount
            return changed == 1

    def complete_failure(
        self,
        *,
        run_id: UUID,
        execution_token: UUID,
        expected_row_version: int,
        code: str,
        message: str,
        retryable: bool,
        now: datetime,
        retained_until: datetime,
    ) -> bool:
        with self._database.session() as session:
            changed = cast(
                CursorResult[Any],
                session.execute(
                    update(SmokeRun)
                    .where(
                        SmokeRun.id == run_id,
                        SmokeRun.state == SmokeState.RUNNING,
                        SmokeRun.execution_token == execution_token,
                        SmokeRun.row_version == expected_row_version,
                    )
                    .values(
                        state=SmokeState.FAILED,
                        result_payload=None,
                        error_code=code,
                        error_message=message,
                        retryable=retryable,
                        completed_at=now,
                        updated_at=now,
                        retained_until=retained_until,
                        row_version=SmokeRun.row_version + 1,
                    )
                ),
            ).rowcount
            return changed == 1

    @staticmethod
    def _fail_row(
        row: SmokeRun,
        *,
        code: str,
        message: str,
        retryable: bool,
        now: datetime,
        retained_until: datetime,
    ) -> None:
        row.state = SmokeState.FAILED
        row.result_payload = None
        row.error_code = code
        row.error_message = message
        row.retryable = retryable
        row.completed_at = now
        row.updated_at = now
        row.retained_until = max(row.retained_until, retained_until)
        row.row_version += 1

    @staticmethod
    def _timeout_row(row: SmokeRun, *, now: datetime, retained_until: datetime) -> None:
        unconfirmed = row.dispatch_state == DispatchState.UNCONFIRMED
        row.state = SmokeState.TIMED_OUT
        row.result_payload = None
        row.error_code = "DISPATCH_UNCONFIRMED" if unconfirmed else "WORKER_DEADLINE_EXCEEDED"
        row.error_message = (
            "Smoke task dispatch was not confirmed before its deadline"
            if unconfirmed
            else "Smoke task did not complete before its deadline"
        )
        row.retryable = False
        row.completed_at = now
        row.updated_at = now
        row.retained_until = max(row.retained_until, retained_until)
        row.row_version += 1

    def materialize_timeout_scoped(
        self,
        *,
        run_id: UUID,
        environment_id: str,
        tenant_id: str,
        actor_id: str,
        now: datetime,
        retained_until: datetime,
    ) -> SmokeRunRecord | None:
        with self._database.session() as session:
            row = session.scalar(
                select(SmokeRun)
                .where(
                    SmokeRun.id == run_id,
                    SmokeRun.environment_id == environment_id,
                    SmokeRun.tenant_id == tenant_id,
                    SmokeRun.actor_id == actor_id,
                )
                .with_for_update()
            )
            if row is None:
                return None
            current = _record(row)
            if not current.terminal and now >= current.deadline_at:
                self._timeout_row(row, now=now, retained_until=retained_until)
                session.flush()
            return _record(row)

    def reconcile_expired(self, *, now: datetime, retained_until: datetime, limit: int) -> int:
        if not 1 <= limit <= 100:
            raise ValueError("reconciliation limit must be between 1 and 100")
        with self._database.session() as session:
            rows = list(
                session.scalars(
                    select(SmokeRun)
                    .where(
                        SmokeRun.state.in_((SmokeState.QUEUED, SmokeState.RUNNING)),
                        SmokeRun.deadline_at <= now,
                    )
                    .order_by(SmokeRun.deadline_at, SmokeRun.id)
                    .limit(limit)
                    .with_for_update(skip_locked=True)
                )
            )
            for row in rows:
                self._timeout_row(row, now=now, retained_until=retained_until)
            session.flush()
            return len(rows)
