"""Deterministic local repository plus SQL compare-and-set helpers for M01."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from threading import RLock
from typing import Any, cast
from uuid import UUID

from pydantic import TypeAdapter
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session

from data_platform.layer2_processing.m01_processing_workflow.domain import (
    OrchestrationDecision,
    ProcessingRun,
    StepRun,
    WorkflowSnapshot,
)
from data_platform.layer2_processing.m01_processing_workflow.domain.errors import ConflictError
from data_platform.layer2_processing.m01_processing_workflow.ports.messaging import DeliveryIntent
from data_platform.layer2_processing.m01_processing_workflow.ports.persistence import (
    ControlOutcome,
    InboxRecord,
    IntakeBundle,
    Page,
)
from data_platform.layer2_processing.m01_processing_workflow.public.v1 import CheckpointReferenceV1

from .models import (
    CheckpointReferenceRow,
    CommandDeliveryRow,
    ControlCommandRow,
    EffectReceiptLinkRow,
    InboxRecordRow,
    OrchestrationDecisionRow,
    ProcessingRunRow,
    SemanticIntakeKeyRow,
    SnapshotAssetRow,
    SnapshotEdgeRow,
    SnapshotNodeRow,
    StepArtifactLinkRow,
    StepEvidenceLinkRow,
    StepRunRow,
    WorkflowSnapshotRow,
)

_INBOX = TypeAdapter(InboxRecord)
_RUN = TypeAdapter(ProcessingRun)
_SNAPSHOT = TypeAdapter(WorkflowSnapshot)
_STEP = TypeAdapter(StepRun)
_CONTROL = TypeAdapter(ControlOutcome)
_DELIVERY = TypeAdapter(DeliveryIntent)
_CHECKPOINT = TypeAdapter(CheckpointReferenceV1)


def _dump(adapter: TypeAdapter[Any], value: object) -> bytes:
    return adapter.dump_json(value)


def _load(adapter: TypeAdapter[Any], payload: bytes | None) -> Any:
    if payload is None:
        raise ConflictError("L2-M01-DURABLE-PAYLOAD-MISSING")
    return adapter.validate_json(payload)


class InMemoryWorkflowStore:
    """Replaceable checkpoint store; PostgreSQL remains the production authority."""

    def __init__(self) -> None:
        self.lock = RLock()
        self.inbox: dict[tuple[str, UUID], InboxRecord] = {}
        self.originals: dict[tuple[str, str], UUID] = {}
        self.runs: dict[tuple[str, UUID], ProcessingRun] = {}
        self.snapshots: dict[tuple[str, UUID], WorkflowSnapshot] = {}
        self.steps: dict[tuple[str, UUID], StepRun] = {}
        self.controls: dict[tuple[str, UUID], ControlOutcome] = {}
        self.deliveries: dict[tuple[str, UUID], DeliveryIntent] = {}
        self.effects: dict[tuple[str, str], str] = {}
        self.decisions: list[OrchestrationDecision] = []
        self.checkpoints: dict[tuple[str, UUID], CheckpointReferenceV1] = {}

    def get_inbox(self, organization_id: str, event_id: UUID) -> InboxRecord | None:
        return self.inbox.get((organization_id, event_id))

    def record_redelivery(self, organization_id: str, event_id: UUID) -> InboxRecord:
        current = self.inbox[(organization_id, event_id)]
        updated = InboxRecord(
            current.organization_id,
            current.event_id,
            current.payload_digest,
            current.semantic_intake_key,
            current.receipt,
            current.delivery_count + 1,
        )
        self.inbox[(organization_id, event_id)] = updated
        return updated

    def get_original(self, organization_id: str, semantic_key: str) -> ProcessingRun | None:
        run_id = self.originals.get((organization_id, semantic_key))
        return self.runs.get((organization_id, run_id)) if run_id else None

    def add_intake(self, bundle: IntakeBundle) -> None:
        key = (bundle.inbox.organization_id, bundle.inbox.event_id)
        if key in self.inbox:
            raise ConflictError("L2-M01-EVENT-ID-CONFLICT")
        self.inbox[key] = bundle.inbox
        if bundle.run is not None and bundle.snapshot is not None:
            semantic = (bundle.run.organization_id, bundle.run.semantic_intake_key)
            if semantic in self.originals:
                raise ConflictError("L2-M01-SEMANTIC-CONFLICT")
            self.originals[semantic] = bundle.run.run_id
            self.runs[(bundle.run.organization_id, bundle.run.run_id)] = bundle.run
            self.snapshots[(bundle.run.organization_id, bundle.snapshot.snapshot_id)] = (
                bundle.snapshot
            )
            for step in bundle.steps:
                self.steps[(bundle.run.organization_id, step.step_run_id)] = step

    def get_run(self, organization_id: str, run_id: UUID) -> ProcessingRun | None:
        return self.runs.get((organization_id, run_id))

    def list_lineage(self, organization_id: str, root_run_id: UUID) -> tuple[ProcessingRun, ...]:
        return tuple(
            run
            for (org, _), run in self.runs.items()
            if org == organization_id and run.root_run_id == root_run_id
        )

    def delete_lineage(self, organization_id: str, root_run_id: UUID) -> int:
        lineage = self.list_lineage(organization_id, root_run_id)
        if not lineage:
            return 0
        run_ids = {run.run_id for run in lineage}
        snapshot_ids = {run.snapshot_id for run in lineage}
        semantic_keys = {run.semantic_intake_key for run in lineage}
        step_ids = {
            step.step_run_id
            for (org, _), step in self.steps.items()
            if org == organization_id and step.run_id in run_ids
        }
        effect_keys = {
            step.semantic_effect_key
            for (org, _), step in self.steps.items()
            if org == organization_id and step.step_run_id in step_ids
        }
        checkpoint_ids = {
            step.checkpoint_reference_id
            for (org, _), step in self.steps.items()
            if org == organization_id
            and step.step_run_id in step_ids
            and step.checkpoint_reference_id is not None
        }
        self.inbox = {
            key: value
            for key, value in self.inbox.items()
            if not (key[0] == organization_id and value.semantic_intake_key in semantic_keys)
        }
        self.originals = {
            key: value
            for key, value in self.originals.items()
            if not (key[0] == organization_id and key[1] in semantic_keys)
        }
        self.runs = {
            key: value
            for key, value in self.runs.items()
            if not (key[0] == organization_id and key[1] in run_ids)
        }
        self.snapshots = {
            key: value
            for key, value in self.snapshots.items()
            if not (key[0] == organization_id and key[1] in snapshot_ids)
        }
        self.steps = {
            key: value
            for key, value in self.steps.items()
            if not (key[0] == organization_id and key[1] in step_ids)
        }
        self.controls = {
            key: value
            for key, value in self.controls.items()
            if not (
                key[0] == organization_id
                and (value.run_id in run_ids or value.outcome_run_id in run_ids)
            )
        }
        self.deliveries = {
            key: value
            for key, value in self.deliveries.items()
            if not (key[0] == organization_id and value.step_run_id in step_ids)
        }
        self.effects = {
            key: value
            for key, value in self.effects.items()
            if not (key[0] == organization_id and key[1] in effect_keys)
        }
        self.decisions = [
            value
            for value in self.decisions
            if not (
                value.organization_id == organization_id
                and (value.run_id in run_ids or value.step_run_id in step_ids)
            )
        ]
        self.checkpoints = {
            key: value
            for key, value in self.checkpoints.items()
            if not (key[0] == organization_id and key[1] in checkpoint_ids)
        }
        return len(lineage)

    def save_run(self, run: ProcessingRun, *, expected_revision: int) -> None:
        if run.replay_of_run_id is not None and (run.organization_id, run.run_id) not in self.runs:
            self.runs[(run.organization_id, run.run_id)] = run
            return
        current = self.runs.get((run.organization_id, run.run_id))
        if current is None or current.revision != expected_revision:
            raise ConflictError()
        self.runs[(run.organization_id, run.run_id)] = run

    def add_snapshot(self, organization_id: str, snapshot: WorkflowSnapshot) -> None:
        key = (organization_id, snapshot.snapshot_id)
        if key in self.snapshots:
            raise ConflictError("L2-M01-SNAPSHOT-ID-CONFLICT")
        self.snapshots[key] = snapshot

    def add_replay(self, run: ProcessingRun, steps: tuple[StepRun, ...]) -> None:
        key = (run.organization_id, run.run_id)
        if key in self.runs:
            raise ConflictError("L2-M01-REPLAY-ID-CONFLICT")
        self.runs[key] = run
        for step in steps:
            self.steps[(run.organization_id, step.step_run_id)] = step

    def get_snapshot(self, organization_id: str, snapshot_id: UUID) -> WorkflowSnapshot | None:
        return self.snapshots.get((organization_id, snapshot_id))

    def get_snapshots(
        self, organization_id: str, snapshot_ids: tuple[UUID, ...]
    ) -> dict[UUID, WorkflowSnapshot]:
        return {
            snapshot_id: snapshot
            for snapshot_id in snapshot_ids
            if (snapshot := self.snapshots.get((organization_id, snapshot_id))) is not None
        }

    def list_steps(self, organization_id: str, run_id: UUID) -> tuple[StepRun, ...]:
        return tuple(
            sorted(
                (
                    step
                    for (org, _), step in self.steps.items()
                    if org == organization_id and step.run_id == run_id
                ),
                key=lambda item: item.node_key,
            )
        )

    def list_steps_for_runs(
        self, organization_id: str, run_ids: tuple[UUID, ...]
    ) -> dict[UUID, tuple[StepRun, ...]]:
        return {run_id: self.list_steps(organization_id, run_id) for run_id in run_ids}

    def get_step(self, organization_id: str, step_run_id: UUID) -> StepRun | None:
        return self.steps.get((organization_id, step_run_id))

    def save_step(self, organization_id: str, step: StepRun, *, expected_revision: int) -> None:
        current = self.steps.get((organization_id, step.step_run_id))
        if current is None or current.revision != expected_revision:
            raise ConflictError()
        self.steps[(organization_id, step.step_run_id)] = step

    def get_control(self, organization_id: str, command_id: UUID) -> ControlOutcome | None:
        return self.controls.get((organization_id, command_id))

    def add_control(self, outcome: ControlOutcome) -> None:
        self.controls[(outcome.organization_id, outcome.command_id)] = outcome

    def append_decision(self, decision: OrchestrationDecision) -> None:
        self.decisions.append(decision)

    def add_delivery(self, intent: DeliveryIntent) -> None:
        self.deliveries.setdefault((intent.organization_id, intent.command_id), intent)

    def list_deliveries(self, organization_id: str, run_id: UUID) -> tuple[DeliveryIntent, ...]:
        step_ids = {step.step_run_id for step in self.list_steps(organization_id, run_id)}
        return tuple(
            intent
            for (org, _), intent in self.deliveries.items()
            if org == organization_id and intent.step_run_id in step_ids
        )

    def effect_receipt(self, organization_id: str, effect_key: str) -> str | None:
        return self.effects.get((organization_id, effect_key))

    def link_effect(self, organization_id: str, effect_key: str, receipt_id: str) -> None:
        key = (organization_id, effect_key)
        prior = self.effects.get(key)
        if prior is not None and prior != receipt_id:
            raise ConflictError("L2-M01-EFFECT-RECEIPT-CONFLICT")
        self.effects[key] = receipt_id

    def save_checkpoint(
        self, organization_id: str, step_run_id: UUID, checkpoint: CheckpointReferenceV1
    ) -> None:
        allowed_owners = {"L2-M02", "L2-M03", "L2-M04", "L2-M05", "L2-M06", "L2-M07", "L2-M08"}
        if checkpoint.owner_module not in allowed_owners:
            raise ConflictError("L2-M01-CHECKPOINT-OWNER-INVALID")
        step = self.get_step(organization_id, step_run_id)
        if step is None:
            raise ConflictError("L2-M01-CHECKPOINT-STEP-MISSING")
        self.checkpoints[(organization_id, checkpoint.checkpoint_reference_id)] = checkpoint

    def get_checkpoint(
        self, organization_id: str, checkpoint_reference_id: UUID
    ) -> CheckpointReferenceV1 | None:
        return self.checkpoints.get((organization_id, checkpoint_reference_id))

    def page_runs(self, organization_id: str, *, cursor: str | None, limit: int) -> Page:
        ordered = sorted(
            (run for (org, _), run in self.runs.items() if org == organization_id),
            key=lambda item: str(item.run_id),
        )
        start = (
            0
            if cursor is None
            else next(
                (index + 1 for index, item in enumerate(ordered) if str(item.run_id) == cursor),
                len(ordered),
            )
        )
        selected = ordered[start : start + limit]
        next_cursor = (
            str(selected[-1].run_id) if start + limit < len(ordered) and selected else None
        )
        return Page(tuple(selected), next_cursor)


class SqlWorkflowStore:
    """Lossless, organization-scoped M01 store used by the shared runtime."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_inbox(self, organization_id: str, event_id: UUID) -> InboxRecord | None:
        row = self._session.get(InboxRecordRow, event_id)
        if row is None or row.organization_id != organization_id:
            return None
        return cast(InboxRecord, _load(_INBOX, row.domain_payload))

    def record_redelivery(self, organization_id: str, event_id: UUID) -> InboxRecord:
        row = self._session.get(InboxRecordRow, event_id)
        if row is None or row.organization_id != organization_id:
            raise KeyError(event_id)
        current = _load(_INBOX, row.domain_payload)
        updated = InboxRecord(
            current.organization_id,
            current.event_id,
            current.payload_digest,
            current.semantic_intake_key,
            current.receipt,
            current.delivery_count + 1,
        )
        row.delivery_count = updated.delivery_count
        row.last_received_at = updated.receipt.received_at
        row.domain_payload = _dump(_INBOX, updated)
        return updated

    def get_original(self, organization_id: str, semantic_key: str) -> ProcessingRun | None:
        row = self._session.scalar(
            select(ProcessingRunRow).where(
                ProcessingRunRow.organization_id == organization_id,
                ProcessingRunRow.semantic_intake_key == semantic_key,
                ProcessingRunRow.run_kind == "ORIGINAL",
            )
        )
        return None if row is None else _load(_RUN, row.domain_payload)

    def add_intake(self, bundle: IntakeBundle) -> None:
        receipt = bundle.inbox.receipt
        self._session.add(
            InboxRecordRow(
                inbox_id=bundle.inbox.event_id,
                organization_id=bundle.inbox.organization_id,
                event_id=bundle.inbox.event_id,
                event_type="layer1.source-manifest.published.v1",
                event_version="1.0",
                payload_digest=bundle.inbox.payload_digest,
                semantic_intake_key=bundle.inbox.semantic_intake_key,
                delivery_count=bundle.inbox.delivery_count,
                outcome=receipt.outcome,
                reason_code=receipt.reason_code,
                processing_run_id=receipt.processing_run_id,
                first_received_at=receipt.received_at,
                last_received_at=receipt.received_at,
                domain_payload=_dump(_INBOX, bundle.inbox),
            )
        )
        if bundle.run is None or bundle.snapshot is None:
            return
        run, snapshot = bundle.run, bundle.snapshot
        source = snapshot.read_reference
        self._session.add(
            SemanticIntakeKeyRow(
                organization_id=run.organization_id,
                semantic_intake_key=run.semantic_intake_key,
                contract_major=1,
                source_id=source.source_id,
                config_version_id=source.config_version_id,
                manifest_id=source.manifest_id,
                manifest_version=source.manifest_version,
                original_run_id=run.run_id,
                created_at=receipt.received_at,
            )
        )
        self._add_snapshot(run.organization_id, snapshot, receipt.received_at)
        self._add_run(run, receipt.received_at)
        for step in bundle.steps:
            self._add_step(run.organization_id, snapshot.snapshot_id, step, receipt.received_at)

    def _add_snapshot(
        self, organization_id: str, snapshot: WorkflowSnapshot, created_at: datetime
    ) -> None:
        self._session.add(
            WorkflowSnapshotRow(
                snapshot_id=snapshot.snapshot_id,
                organization_id=organization_id,
                policy_id=snapshot.policy_id,
                policy_version=snapshot.policy_version,
                policy_checksum=snapshot.policy_checksum,
                snapshot_checksum=snapshot.checksum,
                deadline_at=snapshot.deadline_at,
                max_attempts_per_step=snapshot.max_attempts_per_step,
                max_total_attempts=snapshot.max_total_attempts,
                sealed_at=created_at,
                domain_payload=_dump(_SNAPSHOT, snapshot),
            )
        )
        for asset in snapshot.assets:
            self._session.add(
                SnapshotAssetRow(
                    snapshot_id=snapshot.snapshot_id,
                    asset_key=asset.asset_id,
                    organization_id=organization_id,
                    data_kind=asset.data_kind,
                    mime_type=asset.mime_type,
                    provider_version=asset.provider_version,
                    route=next(
                        node.target_module
                        for node in snapshot.nodes
                        if node.asset_id == asset.asset_id and node.node_key.endswith(":read")
                    ),
                )
            )
        for node in snapshot.nodes:
            self._session.add(
                SnapshotNodeRow(
                    snapshot_id=snapshot.snapshot_id,
                    node_key=node.node_key,
                    asset_key=node.asset_id,
                    target_module=node.target_module,
                    operation=node.operation,
                    activation_mode=node.activation_mode,
                )
            )
        for edge in snapshot.edges:
            self._session.add(
                SnapshotEdgeRow(
                    snapshot_id=snapshot.snapshot_id,
                    predecessor_node_key=edge.predecessor,
                    successor_node_key=edge.successor,
                )
            )

    def _add_run(self, run: ProcessingRun, created_at: datetime) -> None:
        self._session.add(
            ProcessingRunRow(
                run_id=run.run_id,
                organization_id=run.organization_id,
                run_kind="REPLAY" if run.replay_of_run_id else "ORIGINAL",
                semantic_intake_key=run.semantic_intake_key,
                root_run_id=run.root_run_id,
                replay_of_run_id=run.replay_of_run_id,
                snapshot_id=run.snapshot_id,
                snapshot_checksum=run.snapshot_checksum,
                state=run.state,
                revision=run.revision,
                deadline_at=run.deadline_at,
                attempts_consumed=run.attempts_consumed,
                created_at=created_at,
                updated_at=created_at,
                domain_payload=_dump(_RUN, run),
            )
        )

    def _add_step(
        self, organization_id: str, snapshot_id: UUID, step: StepRun, updated_at: datetime
    ) -> None:
        self._session.add(
            StepRunRow(
                step_run_id=step.step_run_id,
                organization_id=organization_id,
                run_id=step.run_id,
                snapshot_id=snapshot_id,
                node_key=step.node_key,
                state=step.state,
                revision=step.revision,
                attempt=step.attempt,
                fencing_token=step.fencing_token,
                semantic_effect_key=step.semantic_effect_key,
                lease_owner=step.lease_owner,
                lease_expires_at=step.lease_expires_at,
                checkpoint_reference_id=step.checkpoint_reference_id,
                effect_receipt_id=step.effect_receipt_id,
                terminal_reason_code=step.terminal_reason_code,
                blocked_by_step_run_id=step.blocked_by_step_run_id,
                updated_at=updated_at,
                domain_payload=_dump(_STEP, step),
            )
        )

    def get_run(self, organization_id: str, run_id: UUID) -> ProcessingRun | None:
        row = self._session.get(ProcessingRunRow, run_id)
        return (
            None
            if row is None or row.organization_id != organization_id
            else _load(_RUN, row.domain_payload)
        )

    def get_runs(
        self, organization_id: str, run_ids: tuple[UUID, ...]
    ) -> dict[UUID, ProcessingRun]:
        """Read several runs in one round trip (operator views)."""
        if not run_ids:
            return {}
        rows = self._session.scalars(
            select(ProcessingRunRow).where(
                ProcessingRunRow.organization_id == organization_id,
                ProcessingRunRow.run_id.in_(run_ids),
            )
        )
        return {row.run_id: _load(_RUN, row.domain_payload) for row in rows}

    def step_fingerprints(
        self, organization_id: str, run_ids: tuple[UUID, ...]
    ) -> dict[UUID, tuple[int, int, datetime]]:
        """``(count, sum(revision), max(updated_at))`` of each run's steps, without payloads.

        Every step write is a compare-and-set that increments ``revision``, so an unchanged
        fingerprint means unchanged steps; read views use it to avoid downloading them again.
        """
        if not run_ids:
            return {}
        rows = self._session.execute(
            select(
                StepRunRow.run_id,
                func.count(),
                func.sum(StepRunRow.revision),
                func.max(StepRunRow.updated_at),
            )
            .where(
                StepRunRow.organization_id == organization_id,
                StepRunRow.run_id.in_(run_ids),
            )
            .group_by(StepRunRow.run_id)
        ).all()
        return {
            run_id: (int(count), int(revisions), updated_at)
            for run_id, count, revisions, updated_at in rows
        }

    def list_lineage(self, organization_id: str, root_run_id: UUID) -> tuple[ProcessingRun, ...]:
        rows = self._session.scalars(
            select(ProcessingRunRow).where(
                ProcessingRunRow.organization_id == organization_id,
                ProcessingRunRow.root_run_id == root_run_id,
            )
        )
        return tuple(_load(_RUN, row.domain_payload) for row in rows)

    def delete_lineage(self, organization_id: str, root_run_id: UUID) -> int:
        run_rows = tuple(
            self._session.scalars(
                select(ProcessingRunRow).where(
                    ProcessingRunRow.organization_id == organization_id,
                    ProcessingRunRow.root_run_id == root_run_id,
                )
            )
        )
        if not run_rows:
            return 0
        run_ids = tuple(row.run_id for row in run_rows)
        snapshot_ids = tuple({row.snapshot_id for row in run_rows})
        semantic_keys = tuple({row.semantic_intake_key for row in run_rows})
        step_rows = tuple(
            self._session.scalars(
                select(StepRunRow).where(
                    StepRunRow.organization_id == organization_id,
                    StepRunRow.run_id.in_(run_ids),
                )
            )
        )
        step_ids = tuple(row.step_run_id for row in step_rows)
        effect_keys = tuple({row.semantic_effect_key for row in step_rows})
        if step_ids:
            self._session.execute(
                delete(CommandDeliveryRow).where(
                    CommandDeliveryRow.organization_id == organization_id,
                    CommandDeliveryRow.step_run_id.in_(step_ids),
                )
            )
            self._session.execute(
                delete(StepArtifactLinkRow).where(StepArtifactLinkRow.step_run_id.in_(step_ids))
            )
            self._session.execute(
                delete(StepEvidenceLinkRow).where(StepEvidenceLinkRow.step_run_id.in_(step_ids))
            )
            self._session.execute(
                delete(CheckpointReferenceRow).where(
                    CheckpointReferenceRow.organization_id == organization_id,
                    CheckpointReferenceRow.step_run_id.in_(step_ids),
                )
            )
            self._session.execute(
                delete(OrchestrationDecisionRow).where(
                    OrchestrationDecisionRow.organization_id == organization_id,
                    or_(
                        OrchestrationDecisionRow.run_id.in_(run_ids),
                        OrchestrationDecisionRow.step_run_id.in_(step_ids),
                    ),
                )
            )
        if effect_keys:
            self._session.execute(
                delete(EffectReceiptLinkRow).where(
                    EffectReceiptLinkRow.organization_id == organization_id,
                    EffectReceiptLinkRow.semantic_effect_key.in_(effect_keys),
                )
            )
        self._session.execute(
            delete(ControlCommandRow).where(
                ControlCommandRow.organization_id == organization_id,
                or_(
                    ControlCommandRow.run_id.in_(run_ids),
                    ControlCommandRow.outcome_run_id.in_(run_ids),
                ),
            )
        )
        self._session.execute(
            delete(StepRunRow).where(
                StepRunRow.organization_id == organization_id,
                StepRunRow.run_id.in_(run_ids),
            )
        )
        self._session.execute(
            delete(ProcessingRunRow).where(
                ProcessingRunRow.organization_id == organization_id,
                ProcessingRunRow.run_id.in_(run_ids),
            )
        )
        self._session.execute(
            delete(InboxRecordRow).where(
                InboxRecordRow.organization_id == organization_id,
                InboxRecordRow.semantic_intake_key.in_(semantic_keys),
            )
        )
        self._session.execute(
            delete(SemanticIntakeKeyRow).where(
                SemanticIntakeKeyRow.organization_id == organization_id,
                SemanticIntakeKeyRow.semantic_intake_key.in_(semantic_keys),
            )
        )
        self._session.execute(
            delete(SnapshotEdgeRow).where(SnapshotEdgeRow.snapshot_id.in_(snapshot_ids))
        )
        self._session.execute(
            delete(SnapshotNodeRow).where(SnapshotNodeRow.snapshot_id.in_(snapshot_ids))
        )
        self._session.execute(
            delete(SnapshotAssetRow).where(SnapshotAssetRow.snapshot_id.in_(snapshot_ids))
        )
        self._session.execute(
            delete(WorkflowSnapshotRow).where(
                WorkflowSnapshotRow.organization_id == organization_id,
                WorkflowSnapshotRow.snapshot_id.in_(snapshot_ids),
            )
        )
        return len(run_rows)

    def save_run(self, run: ProcessingRun, *, expected_revision: int) -> None:
        row = self._session.get(ProcessingRunRow, run.run_id)
        if row is None:
            self._add_run(run, datetime.now(UTC))
            return
        if row.organization_id != run.organization_id or row.revision != expected_revision:
            raise ConflictError()
        row.state, row.revision = run.state, run.revision
        row.attempts_consumed = run.attempts_consumed
        row.deadline_at = run.deadline_at
        row.updated_at = datetime.now(UTC)
        row.domain_payload = _dump(_RUN, run)

    def add_snapshot(self, organization_id: str, snapshot: WorkflowSnapshot) -> None:
        self._add_snapshot(organization_id, snapshot, datetime.now(UTC))
        # Snapshot assets/nodes reference the snapshot row; flush it first.
        self._session.flush()

    def add_replay(self, run: ProcessingRun, steps: tuple[StepRun, ...]) -> None:
        now = datetime.now(UTC)
        self._add_run(run, now)
        for step in steps:
            self._add_step(run.organization_id, run.snapshot_id, step, now)

    def get_snapshot(self, organization_id: str, snapshot_id: UUID) -> WorkflowSnapshot | None:
        row = self._session.get(WorkflowSnapshotRow, snapshot_id)
        return (
            None
            if row is None or row.organization_id != organization_id
            else _load(_SNAPSHOT, row.domain_payload)
        )

    def get_snapshots(
        self, organization_id: str, snapshot_ids: tuple[UUID, ...]
    ) -> dict[UUID, WorkflowSnapshot]:
        if not snapshot_ids:
            return {}
        rows = self._session.scalars(
            select(WorkflowSnapshotRow).where(
                WorkflowSnapshotRow.organization_id == organization_id,
                WorkflowSnapshotRow.snapshot_id.in_(snapshot_ids),
            )
        )
        return {row.snapshot_id: _load(_SNAPSHOT, row.domain_payload) for row in rows}

    def list_steps(self, organization_id: str, run_id: UUID) -> tuple[StepRun, ...]:
        rows = self._session.scalars(
            select(StepRunRow)
            .where(
                StepRunRow.organization_id == organization_id,
                StepRunRow.run_id == run_id,
            )
            .order_by(StepRunRow.node_key)
        )
        return tuple(_load(_STEP, row.domain_payload) for row in rows)

    def list_steps_for_runs(
        self, organization_id: str, run_ids: tuple[UUID, ...]
    ) -> dict[UUID, tuple[StepRun, ...]]:
        if not run_ids:
            return {}
        rows = self._session.scalars(
            select(StepRunRow)
            .where(
                StepRunRow.organization_id == organization_id,
                StepRunRow.run_id.in_(run_ids),
            )
            .order_by(StepRunRow.run_id, StepRunRow.node_key)
        )
        grouped: dict[UUID, list[StepRun]] = {run_id: [] for run_id in run_ids}
        for row in rows:
            grouped[row.run_id].append(_load(_STEP, row.domain_payload))
        return {run_id: tuple(steps) for run_id, steps in grouped.items()}

    def run_timestamps(
        self, organization_id: str, run_ids: tuple[UUID, ...]
    ) -> dict[UUID, tuple[datetime, datetime]]:
        """Read-only ``(created_at, updated_at)`` columns for operator views (no payloads)."""
        if not run_ids:
            return {}
        rows = self._session.execute(
            select(
                ProcessingRunRow.run_id, ProcessingRunRow.created_at, ProcessingRunRow.updated_at
            ).where(
                ProcessingRunRow.organization_id == organization_id,
                ProcessingRunRow.run_id.in_(run_ids),
            )
        ).all()
        return {run_id: (created_at, updated_at) for run_id, created_at, updated_at in rows}

    def step_timestamps(self, organization_id: str, run_id: UUID) -> dict[UUID, datetime]:
        """Read-only ``updated_at`` of every step of one run (last state transition)."""
        rows = self._session.execute(
            select(StepRunRow.step_run_id, StepRunRow.updated_at).where(
                StepRunRow.organization_id == organization_id, StepRunRow.run_id == run_id
            )
        ).all()
        return {step_run_id: updated_at for step_run_id, updated_at in rows}

    def get_step(self, organization_id: str, step_run_id: UUID) -> StepRun | None:
        row = self._session.get(StepRunRow, step_run_id)
        return (
            None
            if row is None or row.organization_id != organization_id
            else _load(_STEP, row.domain_payload)
        )

    def save_step(self, organization_id: str, step: StepRun, *, expected_revision: int) -> None:
        row = self._session.get(StepRunRow, step.step_run_id)
        if (
            row is None
            or row.organization_id != organization_id
            or row.revision != expected_revision
        ):
            raise ConflictError()
        row.state, row.revision = step.state, step.revision
        row.attempt, row.fencing_token = step.attempt, step.fencing_token
        row.lease_owner, row.lease_expires_at = step.lease_owner, step.lease_expires_at
        row.checkpoint_reference_id = step.checkpoint_reference_id
        row.effect_receipt_id = step.effect_receipt_id
        row.terminal_reason_code = step.terminal_reason_code
        row.blocked_by_step_run_id = step.blocked_by_step_run_id
        row.updated_at = datetime.now(UTC)
        row.domain_payload = _dump(_STEP, step)

    def get_control(self, organization_id: str, command_id: UUID) -> ControlOutcome | None:
        row = self._session.get(ControlCommandRow, (organization_id, command_id))
        return None if row is None else _load(_CONTROL, row.domain_payload)

    def add_control(self, outcome: ControlOutcome) -> None:
        self._session.add(
            ControlCommandRow(
                organization_id=outcome.organization_id,
                command_id=outcome.command_id,
                command_digest=outcome.command_digest,
                run_id=outcome.run_id,
                action=outcome.action,
                expected_revision=max(0, outcome.resulting_revision - 1),
                outcome=outcome.outcome,
                outcome_run_id=outcome.outcome_run_id,
                resulting_revision=outcome.resulting_revision,
                completed_at=datetime.now(UTC),
                domain_payload=_dump(_CONTROL, outcome),
            )
        )

    def append_decision(self, decision: OrchestrationDecision) -> None:
        self._session.add(
            OrchestrationDecisionRow(
                decision_id=decision.decision_id,
                organization_id=decision.organization_id,
                run_id=decision.run_id,
                step_run_id=decision.step_run_id,
                kind=decision.kind,
                outcome=decision.outcome,
                reason_code=decision.reason_code,
                actor=decision.actor,
                occurred_at=decision.occurred_at,
                correlation_id=decision.correlation_id,
                causation_id=decision.causation_id,
            )
        )

    def add_delivery(self, intent: DeliveryIntent) -> None:
        if self._session.scalar(
            select(CommandDeliveryRow).where(CommandDeliveryRow.command_id == intent.command_id)
        ):
            return
        self._session.add(
            CommandDeliveryRow(
                delivery_id=intent.command_id,
                organization_id=intent.organization_id,
                command_id=intent.command_id,
                step_run_id=intent.step_run_id,
                command_digest=sha256(intent.payload).hexdigest(),
                semantic_effect_key=intent.semantic_effect_key,
                attempt=intent.attempt,
                fencing_token=intent.fencing_token,
                state="PENDING",
                publish_attempts=0,
                next_attempt_at=intent.next_attempt_at,
                domain_payload=_dump(_DELIVERY, intent),
            )
        )

    def list_deliveries(self, organization_id: str, run_id: UUID) -> tuple[DeliveryIntent, ...]:
        step_ids = select(StepRunRow.step_run_id).where(
            StepRunRow.organization_id == organization_id, StepRunRow.run_id == run_id
        )
        rows = self._session.scalars(
            select(CommandDeliveryRow).where(
                CommandDeliveryRow.organization_id == organization_id,
                CommandDeliveryRow.step_run_id.in_(step_ids),
            )
        )
        return tuple(_load(_DELIVERY, row.domain_payload) for row in rows)

    def effect_receipt(self, organization_id: str, effect_key: str) -> str | None:
        row = self._session.get(EffectReceiptLinkRow, (organization_id, effect_key))
        return None if row is None else row.receipt_id

    def link_effect(self, organization_id: str, effect_key: str, receipt_id: str) -> None:
        prior = self._session.get(EffectReceiptLinkRow, (organization_id, effect_key))
        if prior is not None:
            if prior.receipt_id != receipt_id:
                raise ConflictError("L2-M01-EFFECT-RECEIPT-CONFLICT")
            return
        self._session.add(
            EffectReceiptLinkRow(
                organization_id=organization_id,
                semantic_effect_key=effect_key,
                receipt_id=receipt_id,
                producer_module=None,
                command_id=None,
                checksum_sha256=None,
                observed_at=datetime.now(UTC),
            )
        )

    def save_checkpoint(
        self, organization_id: str, step_run_id: UUID, checkpoint: CheckpointReferenceV1
    ) -> None:
        step = self.get_step(organization_id, step_run_id)
        if step is None:
            raise ConflictError("L2-M01-CHECKPOINT-STEP-MISSING")
        self._session.add(
            CheckpointReferenceRow(
                checkpoint_reference_id=checkpoint.checkpoint_reference_id,
                organization_id=organization_id,
                run_id=step.run_id,
                step_run_id=step_run_id,
                owner_module=checkpoint.owner_module,
                checkpoint_version=checkpoint.checkpoint_version,
                checkpoint_id=checkpoint.checkpoint_id,
                checksum_sha256=checkpoint.checksum_sha256,
                created_at=datetime.now(UTC),
                domain_payload=_dump(_CHECKPOINT, checkpoint),
            )
        )

    def get_checkpoint(
        self, organization_id: str, checkpoint_reference_id: UUID
    ) -> CheckpointReferenceV1 | None:
        row = self._session.get(CheckpointReferenceRow, checkpoint_reference_id)
        return (
            None
            if row is None or row.organization_id != organization_id
            else _load(_CHECKPOINT, row.domain_payload)
        )

    def page_runs(self, organization_id: str, *, cursor: str | None, limit: int) -> Page:
        query = select(ProcessingRunRow).where(ProcessingRunRow.organization_id == organization_id)
        if cursor is not None:
            query = query.where(ProcessingRunRow.run_id > UUID(cursor))
        rows = tuple(
            self._session.scalars(query.order_by(ProcessingRunRow.run_id).limit(limit + 1))
        )
        selected = rows[:limit]
        next_cursor = str(selected[-1].run_id) if len(rows) > limit and selected else None
        return Page(tuple(_load(_RUN, row.domain_payload) for row in selected), next_cursor)


class SqlDeliveryStore:
    """Transactional M01 outbox adapter used by the runtime dispatcher."""

    def __init__(self, session_factory: Callable[[], Session]) -> None:
        self._session_factory = session_factory

    def claim_pending(self, *, limit: int) -> tuple[DeliveryIntent, ...]:
        with self._session_factory() as session:
            rows = tuple(
                session.scalars(
                    select(CommandDeliveryRow)
                    .where(
                        CommandDeliveryRow.state == "PENDING",
                        CommandDeliveryRow.next_attempt_at <= datetime.now(UTC),
                    )
                    .order_by(CommandDeliveryRow.next_attempt_at, CommandDeliveryRow.delivery_id)
                    .limit(limit)
                    .with_for_update(skip_locked=True)
                )
            )
            intents = tuple(_load(_DELIVERY, row.domain_payload) for row in rows)
            for row in rows:
                row.publish_attempts += 1
                row.next_attempt_at = datetime.now(UTC) + timedelta(minutes=5)
            session.commit()
            return intents

    def mark_published(self, intent: DeliveryIntent) -> None:
        with self._session_factory() as session:
            row = session.scalar(
                select(CommandDeliveryRow).where(
                    CommandDeliveryRow.organization_id == intent.organization_id,
                    CommandDeliveryRow.command_id == intent.command_id,
                )
            )
            if row is not None and row.state != "PUBLISHED":
                row.state = "PUBLISHED"
                session.commit()

    def reschedule(self, intent: DeliveryIntent, *, reason_code: str) -> None:
        del reason_code
        with self._session_factory() as session:
            row = session.scalar(
                select(CommandDeliveryRow).where(
                    CommandDeliveryRow.organization_id == intent.organization_id,
                    CommandDeliveryRow.command_id == intent.command_id,
                )
            )
            if row is not None and row.state != "PUBLISHED":
                row.state = "PENDING"
                row.next_attempt_at = datetime.now(UTC) + timedelta(
                    seconds=min(300, 2 ** min(row.publish_attempts, 8))
                )
                session.commit()


class SqlCompareAndSet:
    """SQL primitive for optimistic revisions."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def run_revision(
        self, organization_id: str, run_id: UUID, expected: int, next_revision: int, state: str
    ) -> None:
        result: Any = self._session.execute(
            update(ProcessingRunRow)
            .where(
                ProcessingRunRow.organization_id == organization_id,
                ProcessingRunRow.run_id == run_id,
                ProcessingRunRow.revision == expected,
            )
            .values(revision=next_revision, state=state)
        )
        if result.rowcount != 1:
            raise ConflictError()

    def step_revision(
        self, organization_id: str, step_run_id: UUID, expected: int, step: StepRun
    ) -> None:
        result: Any = self._session.execute(
            update(StepRunRow)
            .where(
                StepRunRow.organization_id == organization_id,
                StepRunRow.step_run_id == step_run_id,
                StepRunRow.revision == expected,
            )
            .values(
                revision=step.revision,
                state=step.state,
                attempt=step.attempt,
                fencing_token=step.fencing_token,
                checkpoint_reference_id=step.checkpoint_reference_id,
                effect_receipt_id=step.effect_receipt_id,
                terminal_reason_code=step.terminal_reason_code,
                blocked_by_step_run_id=step.blocked_by_step_run_id,
            )
        )
        if result.rowcount != 1:
            raise ConflictError()


__all__ = [
    "InMemoryWorkflowStore",
    "SqlCompareAndSet",
    "SqlDeliveryStore",
    "SqlWorkflowStore",
]
