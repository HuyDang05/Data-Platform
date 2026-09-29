"""Persistence port for Layer 2 intake."""

from __future__ import annotations

from collections.abc import Mapping
from contextlib import AbstractContextManager
from datetime import datetime
from typing import Any, Protocol
from uuid import UUID

from data_platform.layer2.domain.run_states import InboxStatus


class IntakeUnitOfWork(Protocol):
    def upsert_inbox(
        self,
        *,
        tenant_id: str,
        event_id: UUID,
        event_type: str,
        schema_version: str,
        payload_sha256: str,
        correlation_id: UUID,
        processing_plan_id: UUID | None,
        processing_plan_version: int | None,
        status: InboxStatus,
    ) -> UUID: ...

    def get_run(self, tenant_id: str, run_id: UUID) -> dict[str, object] | None: ...

    def get_run_by_plan(
        self, tenant_id: str, plan_id: UUID, version: int
    ) -> dict[str, object] | None: ...

    def get_inbox(self, tenant_id: str, event_id: UUID) -> dict[str, object] | None: ...

    def persist_queued_intake(
        self,
        *,
        inbox_event_id: UUID,
        run: Mapping[str, Any],
        snapshot: Mapping[str, Any],
        step: Mapping[str, Any] | None,
        outbox: Mapping[str, Any],
    ) -> bool: ...

    def persist_blocked_intake(
        self,
        *,
        inbox_event_id: UUID,
        run: Mapping[str, Any],
    ) -> bool: ...

    def attach_inbox(
        self,
        *,
        tenant_id: str,
        event_id: UUID,
        run_id: UUID | None,
        status: InboxStatus,
        error_code: str | None = None,
    ) -> None: ...

    def record_plan_read_attempt(self, tenant_id: str, event_id: UUID) -> int: ...

    def claim_dispatchable_outbox(
        self,
        *,
        tenant_id: str,
        run_id: UUID,
        command_type: str,
        now: datetime,
        max_attempts: int,
    ) -> dict[str, object] | None: ...

    def mark_outbox_sent(self, command_id: UUID, *, now: datetime) -> dict[str, object]: ...

    def mark_outbox_failed(
        self,
        command_id: UUID,
        *,
        error_code: str,
        now: datetime,
        max_attempts: int,
    ) -> dict[str, object]: ...

    def get_workflow_snapshot(
        self, tenant_id: str, run_id: UUID
    ) -> dict[str, object] | None: ...

    def get_step_run(
        self, tenant_id: str, run_id: UUID, step_key: str
    ) -> dict[str, object] | None: ...

    def mark_run_extracting(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        status: str,
        phase: str,
        error_code: str | None,
        now: datetime,
        dataset_disposition: str | None = None,
    ) -> None: ...

    def mark_step_extracting(
        self,
        tenant_id: str,
        run_id: UUID,
        step_key: str,
        *,
        status: str,
        phase: str,
        now: datetime,
    ) -> None: ...

    def record_access_attempt(
        self,
        *,
        access_id: UUID,
        tenant_id: str,
        run_id: UUID,
        binding_id: str,
        outcome: str,
        error_code: str | None,
        duration_ms: int,
        created_at: datetime,
    ) -> None: ...

    def record_extracted_batch(
        self,
        *,
        batch_id: UUID,
        tenant_id: str,
        run_id: UUID,
        step_id: UUID,
        batch_sequence: int,
        cursor_start: str,
        cursor_end: str,
        record_count: int,
        byte_count: int,
        content_checksum: str,
        profile_version: str,
        source_snapshot_marker: str | None,
        status: str,
        created_at: datetime,
        artifact_id: UUID | None = None,
    ) -> None: ...

    def get_batch_checkpoint(
        self, tenant_id: str, run_id: UUID, step_id: UUID
    ) -> dict[str, object] | None: ...

    def upsert_batch_checkpoint(
        self,
        *,
        tenant_id: str,
        run_id: UUID,
        step_id: UUID,
        last_batch_sequence: int,
        cursor_value: str,
        artifact_ref: str | None,
        artifact_checksum: str | None,
        record_count: int,
        byte_count: int,
        source_snapshot_marker: str | None,
        profile_version: str,
        now: datetime,
    ) -> None: ...

    def start_step_attempt(
        self,
        *,
        tenant_id: str,
        run_id: UUID,
        step_id: UUID,
        correlation_id: UUID,
        now: datetime,
    ) -> dict[str, object]: ...

    def finish_step_attempt(
        self,
        attempt_id: UUID,
        *,
        status: str,
        error_code: str | None,
        now: datetime,
    ) -> None: ...

    def record_artifact_manifest(
        self,
        *,
        artifact_id: UUID,
        tenant_id: str,
        run_id: UUID,
        kind: str,
        uri: str,
        checksum_sha256: str,
        size_bytes: int,
        content_type: str,
        record_count: int | None,
        schema_version: str | None,
        state: str,
        created_at: datetime,
    ) -> None: ...

    def mark_artifact_state(self, artifact_id: UUID, *, state: str) -> None: ...

    def get_extracted_batches(
        self, tenant_id: str, run_id: UUID, step_id: UUID
    ) -> list[dict[str, object]]: ...

    def record_quality_report(
        self,
        *,
        report_id: UUID,
        tenant_id: str,
        run_id: UUID,
        step_id: UUID,
        policy_version: str,
        dataset_disposition: str,
        accepted_count: int,
        warning_count: int,
        quarantined_count: int,
        duplicate_count: int,
        issue_counts_by_rule: Mapping[str, int],
        artifact_id: UUID | None,
        created_at: datetime,
    ) -> None: ...

    def get_quality_report(
        self, tenant_id: str, run_id: UUID
    ) -> dict[str, object] | None: ...

    def list_artifact_manifests(
        self, tenant_id: str, run_id: UUID
    ) -> list[dict[str, object]]: ...

    def record_outbox_event(
        self,
        *,
        event_id: UUID,
        tenant_id: str,
        run_id: UUID,
        event_type: str,
        schema_version: str,
        payload: Mapping[str, Any],
        state: str,
        correlation_id: UUID,
        created_at: datetime,
    ) -> None: ...


class IntakeStore(Protocol):
    def transaction(self) -> AbstractContextManager[IntakeUnitOfWork]: ...
