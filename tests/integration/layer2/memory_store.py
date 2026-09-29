"""In-memory intake persistence for Layer 2 tests."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from datetime import UTC, datetime
from threading import Lock
from typing import Any
from uuid import UUID, uuid4

from data_platform.layer2.domain.outbox import (
    ENQUEUE_STRUCTURED_EXTRACTION,
    Layer2OutboxState,
    apply_layer2_outbox_transition,
    logical_outbox_key,
    retry_available_at,
)
from data_platform.layer2.domain.run_states import InboxStatus
from data_platform.layer2.domain.workflow_snapshot import reject_snapshot_mutation
from data_platform.layer2.infrastructure.staging.memory import MemoryArtifactStaging


class MemoryIntakeUnit:
    def __init__(self, store: MemoryIntakeStore) -> None:
        self._store = store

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
    ) -> UUID:
        existing = self.get_inbox(tenant_id, event_id)
        if existing is not None:
            return UUID(str(existing["inbox_id"]))
        inbox_id = uuid4()
        now = datetime.now(tz=UTC)
        self._store.inbox[(tenant_id, event_id)] = {
            "inbox_id": inbox_id,
            "tenant_id": tenant_id,
            "event_id": event_id,
            "event_type": event_type,
            "schema_version": schema_version,
            "payload_sha256": payload_sha256,
            "correlation_id": correlation_id,
            "processing_plan_id": processing_plan_id,
            "processing_plan_version": processing_plan_version,
            "status": status.value,
            "run_id": None,
            "error_code": None,
            "attempt_count": 0,
            "received_at": now,
            "updated_at": now,
        }
        return inbox_id

    def get_run(self, tenant_id: str, run_id: UUID) -> dict[str, object] | None:
        row = self._store.runs.get(run_id)
        if row is None or row["tenant_id"] != tenant_id:
            return None
        return dict(row)

    def get_run_by_plan(
        self, tenant_id: str, plan_id: UUID, version: int
    ) -> dict[str, object] | None:
        for row in self._store.runs.values():
            if (
                row["tenant_id"] == tenant_id
                and row["processing_plan_id"] == plan_id
                and row["processing_plan_version"] == version
            ):
                return dict(row)
        return None

    def get_inbox(self, tenant_id: str, event_id: UUID) -> dict[str, object] | None:
        row = self._store.inbox.get((tenant_id, event_id))
        return dict(row) if row is not None else None

    def attach_inbox(
        self,
        *,
        tenant_id: str,
        event_id: UUID,
        run_id: UUID | None,
        status: InboxStatus,
        error_code: str | None = None,
    ) -> None:
        inbox = self._store.inbox.get((tenant_id, event_id))
        if inbox is None:
            return
        inbox["status"] = status.value
        inbox["run_id"] = run_id
        if error_code is not None:
            inbox["error_code"] = error_code
        inbox["updated_at"] = datetime.now(tz=UTC)

    def record_plan_read_attempt(self, tenant_id: str, event_id: UUID) -> int:
        inbox = self._store.inbox.get((tenant_id, event_id))
        if inbox is None:
            return 0
        inbox["attempt_count"] = int(inbox.get("attempt_count") or 0) + 1
        inbox["updated_at"] = datetime.now(tz=UTC)
        return int(inbox["attempt_count"])

    def _outbox_row(self, command_id: UUID) -> dict[str, object]:
        for item in self._store.outbox:
            if item["command_id"] == command_id:
                return item
        raise LookupError("outbox command was not found")

    def claim_dispatchable_outbox(
        self,
        *,
        tenant_id: str,
        run_id: UUID,
        command_type: str,
        now: datetime,
        max_attempts: int,
    ) -> dict[str, object] | None:
        selected: dict[str, object] | None = None
        for item in self._store.outbox:
            if (
                item["tenant_id"] != tenant_id
                or item["run_id"] != run_id
                or str(item["command_type"]) != command_type
            ):
                continue
            state = str(item["state"])
            available = item.get("available_at")
            if state == Layer2OutboxState.PENDING.value:
                selected = item
                break
            if state == Layer2OutboxState.CLAIMED.value:
                selected = item
                break
            if state == Layer2OutboxState.FAILED.value and (
                available is None or available <= now
            ):
                selected = item
                break
        if selected is None:
            return None
        if (
            str(selected["state"]) == Layer2OutboxState.FAILED.value
            and int(selected.get("attempt_count") or 0) >= max_attempts
        ):
            apply_layer2_outbox_transition(str(selected["state"]), Layer2OutboxState.DEAD_LETTER.value)
            selected["state"] = Layer2OutboxState.DEAD_LETTER.value
            selected["updated_at"] = now
            return dict(selected)
        if str(selected["state"]) != Layer2OutboxState.CLAIMED.value:
            apply_layer2_outbox_transition(str(selected["state"]), Layer2OutboxState.CLAIMED.value)
            selected["state"] = Layer2OutboxState.CLAIMED.value
            selected["attempt_count"] = int(selected.get("attempt_count") or 0) + 1
            selected["available_at"] = None
            selected["updated_at"] = now
        return dict(selected)

    def mark_outbox_sent(self, command_id: UUID, *, now: datetime) -> dict[str, object]:
        if self._store.crash_before_sent:
            self._store.crash_before_sent = False
            raise RuntimeError("crash-after-publish")
        row = self._outbox_row(command_id)
        apply_layer2_outbox_transition(str(row["state"]), Layer2OutboxState.SENT.value)
        row["state"] = Layer2OutboxState.SENT.value
        row["updated_at"] = now
        return dict(row)

    def mark_outbox_failed(
        self,
        command_id: UUID,
        *,
        error_code: str,
        now: datetime,
        max_attempts: int,
    ) -> dict[str, object]:
        row = self._outbox_row(command_id)
        target = (
            Layer2OutboxState.DEAD_LETTER.value
            if int(row.get("attempt_count") or 0) >= max_attempts
            else Layer2OutboxState.FAILED.value
        )
        apply_layer2_outbox_transition(str(row["state"]), target)
        row["state"] = target
        row["last_error_code"] = error_code
        row["available_at"] = (
            None
            if target == Layer2OutboxState.DEAD_LETTER.value
            else retry_available_at(now, int(row.get("attempt_count") or 0))
        )
        row["updated_at"] = now
        return dict(row)

    def get_workflow_snapshot(self, tenant_id: str, run_id: UUID) -> dict[str, object] | None:
        row = self._store.snapshots.get(run_id)
        if row is None or str(row["tenant_id"]) != tenant_id:
            return None
        return dict(row)

    def get_step_run(
        self, tenant_id: str, run_id: UUID, step_key: str
    ) -> dict[str, object] | None:
        for row in self._store.steps:
            if (
                str(row["tenant_id"]) == tenant_id
                and row["run_id"] == run_id
                and str(row["step_key"]) == step_key
            ):
                return dict(row)
        return None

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
    ) -> None:
        row = self._store.runs.get(run_id)
        if row is None or str(row["tenant_id"]) != tenant_id:
            return
        row["status"] = status
        row["current_phase"] = phase
        row["error_code"] = error_code
        if dataset_disposition is not None:
            row["dataset_disposition"] = dataset_disposition
        row["optimistic_version"] = int(row.get("optimistic_version") or 0) + 1
        row["updated_at"] = now

    def mark_step_extracting(
        self,
        tenant_id: str,
        run_id: UUID,
        step_key: str,
        *,
        status: str,
        phase: str,
        now: datetime,
    ) -> None:
        for row in self._store.steps:
            if (
                str(row["tenant_id"]) == tenant_id
                and row["run_id"] == run_id
                and str(row["step_key"]) == step_key
            ):
                row["status"] = status
                row["phase"] = phase
                row["updated_at"] = now
                return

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
    ) -> None:
        self._store.access_attempts.append(
            {
                "access_id": access_id,
                "tenant_id": tenant_id,
                "run_id": run_id,
                "binding_id": binding_id,
                "outcome": outcome,
                "error_code": error_code,
                "duration_ms": duration_ms,
                "created_at": created_at,
            }
        )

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
    ) -> None:
        if any(
            item["run_id"] == run_id and int(item["batch_sequence"]) == batch_sequence
            for item in self._store.extracted_batches
        ):
            return
        self._store.extracted_batches.append(
            {
                "batch_id": batch_id,
                "tenant_id": tenant_id,
                "run_id": run_id,
                "step_id": step_id,
                "batch_sequence": batch_sequence,
                "cursor_start": cursor_start,
                "cursor_end": cursor_end,
                "record_count": record_count,
                "byte_count": byte_count,
                "content_checksum": content_checksum,
                "profile_version": profile_version,
                "source_snapshot_marker": source_snapshot_marker,
                "status": status,
                "created_at": created_at,
                "artifact_id": artifact_id,
            }
        )

    def get_batch_checkpoint(
        self, tenant_id: str, run_id: UUID, step_id: UUID
    ) -> dict[str, object] | None:
        row = self._store.checkpoints.get((run_id, step_id))
        if row is None or str(row["tenant_id"]) != tenant_id:
            return None
        return dict(row)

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
    ) -> None:
        key = (run_id, step_id)
        existing = self._store.checkpoints.get(key)
        payload = {
            "checkpoint_id": uuid4() if existing is None else existing["checkpoint_id"],
            "tenant_id": tenant_id,
            "run_id": run_id,
            "step_id": step_id,
            "last_batch_sequence": last_batch_sequence,
            "cursor_value": cursor_value,
            "artifact_ref": artifact_ref,
            "artifact_checksum": artifact_checksum,
            "record_count": record_count,
            "byte_count": byte_count,
            "source_snapshot_marker": source_snapshot_marker,
            "profile_version": profile_version,
            "updated_at": now,
        }
        self._store.checkpoints[key] = payload

    def start_step_attempt(
        self,
        *,
        tenant_id: str,
        run_id: UUID,
        step_id: UUID,
        correlation_id: UUID,
        now: datetime,
    ) -> dict[str, object]:
        for row in self._store.attempts:
            if row["step_id"] == step_id and str(row["status"]) == "RUNNING":
                row["status"] = "FAILED"
                row["error_code"] = "L2_INTERNAL_ERROR"
                row["finished_at"] = now
        numbers = [int(row["attempt_number"]) for row in self._store.attempts if row["step_id"] == step_id]
        attempt_number = (max(numbers) if numbers else 0) + 1
        attempt_id = uuid4()
        row = {
            "attempt_id": attempt_id,
            "tenant_id": tenant_id,
            "run_id": run_id,
            "step_id": step_id,
            "attempt_number": attempt_number,
            "status": "RUNNING",
            "error_code": None,
            "correlation_id": correlation_id,
            "started_at": now,
            "finished_at": None,
        }
        self._store.attempts.append(row)
        for step in self._store.steps:
            if step["step_id"] == step_id:
                step["attempt_count"] = attempt_number
        return dict(row)

    def finish_step_attempt(
        self,
        attempt_id: UUID,
        *,
        status: str,
        error_code: str | None,
        now: datetime,
    ) -> None:
        for row in self._store.attempts:
            if row["attempt_id"] == attempt_id:
                row["status"] = status
                row["error_code"] = error_code
                row["finished_at"] = now
                return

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
    ) -> None:
        self._store.artifacts.append(
            {
                "artifact_id": artifact_id,
                "tenant_id": tenant_id,
                "run_id": run_id,
                "kind": kind,
                "uri": uri,
                "checksum_sha256": checksum_sha256,
                "size_bytes": size_bytes,
                "content_type": content_type,
                "record_count": record_count,
                "schema_version": schema_version,
                "state": state,
                "created_at": created_at,
            }
        )

    def mark_artifact_state(self, artifact_id: UUID, *, state: str) -> None:
        for row in self._store.artifacts:
            if row["artifact_id"] == artifact_id:
                row["state"] = state
                return

    def get_extracted_batches(
        self, tenant_id: str, run_id: UUID, step_id: UUID
    ) -> list[dict[str, object]]:
        rows = [
            dict(item)
            for item in self._store.extracted_batches
            if item["run_id"] == run_id
            and item["step_id"] == step_id
            and str(item["tenant_id"]) == tenant_id
        ]
        return sorted(rows, key=lambda item: int(item["batch_sequence"]))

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
    ) -> None:
        self._store.quality_reports.append(
            {
                "report_id": report_id,
                "tenant_id": tenant_id,
                "run_id": run_id,
                "step_id": step_id,
                "policy_version": policy_version,
                "dataset_disposition": dataset_disposition,
                "accepted_count": accepted_count,
                "warning_count": warning_count,
                "quarantined_count": quarantined_count,
                "duplicate_count": duplicate_count,
                "issue_counts_by_rule": dict(issue_counts_by_rule),
                "artifact_id": artifact_id,
                "created_at": created_at,
            }
        )

    def get_quality_report(
        self, tenant_id: str, run_id: UUID
    ) -> dict[str, object] | None:
        matches = [
            dict(item)
            for item in self._store.quality_reports
            if item["run_id"] == run_id and str(item["tenant_id"]) == tenant_id
        ]
        if not matches:
            return None
        matches.sort(key=lambda item: str(item["created_at"]), reverse=True)
        return matches[0]

    def list_artifact_manifests(
        self, tenant_id: str, run_id: UUID
    ) -> list[dict[str, object]]:
        return [
            dict(item)
            for item in self._store.artifacts
            if item["run_id"] == run_id and str(item["tenant_id"]) == tenant_id
        ]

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
    ) -> None:
        self._store.outbox_events.append(
            {
                "event_id": event_id,
                "tenant_id": tenant_id,
                "run_id": run_id,
                "event_type": event_type,
                "schema_version": schema_version,
                "payload": dict(payload),
                "state": state,
                "correlation_id": correlation_id,
                "created_at": created_at,
            }
        )

    def replace_workflow_snapshot(self, snapshot_id: UUID, **changes: object) -> None:
        del snapshot_id, changes
        reject_snapshot_mutation()

    def persist_queued_intake(
        self,
        *,
        inbox_event_id: UUID,
        run: Mapping[str, Any],
        snapshot: Mapping[str, Any],
        step: Mapping[str, Any] | None,
        outbox: Mapping[str, Any],
    ) -> bool:
        tenant_id = str(run["tenant_id"])
        existing = self.get_run_by_plan(
            tenant_id, run["processing_plan_id"], run["processing_plan_version"]
        )
        if existing is not None:
            self.attach_inbox(
                tenant_id=tenant_id,
                event_id=inbox_event_id,
                run_id=UUID(str(existing["run_id"])),
                status=InboxStatus.DEDUPLICATED,
            )
            return False
        run_id = run["run_id"]
        self._store.runs[run_id] = dict(run)
        self._store.snapshots[run_id] = dict(snapshot)
        if step is not None:
            self._store.steps.append(dict(step))
        command_type = str(outbox.get("command_type") or ENQUEUE_STRUCTURED_EXTRACTION)
        key = logical_outbox_key(tenant_id, run_id, command_type)
        already = any(
            logical_outbox_key(str(item["tenant_id"]), item["run_id"], str(item["command_type"]))
            == key
            for item in self._store.outbox
        )
        if not already:
            self._store.outbox.append(dict(outbox))
        self.attach_inbox(
            tenant_id=tenant_id,
            event_id=inbox_event_id,
            run_id=run_id,
            status=InboxStatus.ACCEPTED,
        )
        return True

    def persist_blocked_intake(
        self,
        *,
        inbox_event_id: UUID,
        run: Mapping[str, Any],
    ) -> bool:
        tenant_id = str(run["tenant_id"])
        existing = self.get_run_by_plan(
            tenant_id, run["processing_plan_id"], run["processing_plan_version"]
        )
        if existing is not None:
            self.attach_inbox(
                tenant_id=tenant_id,
                event_id=inbox_event_id,
                run_id=UUID(str(existing["run_id"])),
                status=InboxStatus.DEDUPLICATED,
                error_code=str(run.get("error_code") or existing.get("error_code")),
            )
            return False
        run_id = run["run_id"]
        self._store.runs[run_id] = dict(run)
        self.attach_inbox(
            tenant_id=tenant_id,
            event_id=inbox_event_id,
            run_id=run_id,
            status=InboxStatus.ACCEPTED,
            error_code=str(run["error_code"]) if run.get("error_code") else None,
        )
        return True


class MemoryIntakeStore:
    def __init__(self) -> None:
        self.inbox: dict[tuple[str, UUID], dict[str, object]] = {}
        self.runs: dict[UUID, dict[str, object]] = {}
        self.snapshots: dict[UUID, dict[str, object]] = {}
        self.steps: list[dict[str, object]] = []
        self.outbox: list[dict[str, object]] = []
        self.access_attempts: list[dict[str, object]] = []
        self.extracted_batches: list[dict[str, object]] = []
        self.checkpoints: dict[tuple[UUID, UUID], dict[str, object]] = {}
        self.attempts: list[dict[str, object]] = []
        self.artifacts: list[dict[str, object]] = []
        self.quality_reports: list[dict[str, object]] = []
        self.outbox_events: list[dict[str, object]] = []
        self.staging = MemoryArtifactStaging()
        self.source_adapter_calls = 0
        self.crash_before_sent = False
        self._lock = Lock()

    @contextmanager
    def transaction(self) -> Iterator[MemoryIntakeUnit]:
        with self._lock:
            yield MemoryIntakeUnit(self)


class FakePlanReader:
    def __init__(self, document: object) -> None:
        self._document = document
        self.calls = 0
        self.requested_version: int | None = None

    def read(self, tenant_id: str, plan_id: UUID, *, version: int) -> object | None:
        del tenant_id, plan_id
        self.calls += 1
        self.requested_version = version
        return self._document


class FlakyPlanReader:
    def __init__(
        self, document: object, *, failures: int = 1, error: BaseException | None = None
    ) -> None:
        self._document = document
        self._remaining = failures
        self._error = error or TimeoutError("plan read timed out")
        self.calls = 0
        self.requested_version: int | None = None

    def read(self, tenant_id: str, plan_id: UUID, *, version: int) -> object | None:
        del tenant_id, plan_id
        self.calls += 1
        self.requested_version = version
        if self._remaining > 0:
            self._remaining -= 1
            raise self._error
        return self._document
