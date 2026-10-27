"""Deterministic local repository plus SQL compare-and-set helpers for M01."""

from __future__ import annotations

from threading import RLock
from typing import Any
from uuid import UUID

from sqlalchemy import update
from sqlalchemy.orm import Session

from data_platform.layer2.processing_workflow.domain import (
    OrchestrationDecision,
    ProcessingRun,
    StepRun,
    WorkflowSnapshot,
)
from data_platform.layer2.processing_workflow.domain.errors import ConflictError
from data_platform.layer2.processing_workflow.ports.messaging import DeliveryIntent
from data_platform.layer2.processing_workflow.ports.persistence import (
    ControlOutcome,
    InboxRecord,
    IntakeBundle,
    Page,
)
from data_platform.layer2.processing_workflow.public.v1 import CheckpointReferenceV1

from .models import ProcessingRunRow, StepRunRow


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

    def save_run(self, run: ProcessingRun, *, expected_revision: int) -> None:
        if run.replay_of_run_id is not None and (run.organization_id, run.run_id) not in self.runs:
            self.runs[(run.organization_id, run.run_id)] = run
            return
        current = self.runs.get((run.organization_id, run.run_id))
        if current is None or current.revision != expected_revision:
            raise ConflictError()
        self.runs[(run.organization_id, run.run_id)] = run

    def add_replay(self, run: ProcessingRun, steps: tuple[StepRun, ...]) -> None:
        key = (run.organization_id, run.run_id)
        if key in self.runs:
            raise ConflictError("L2-M01-REPLAY-ID-CONFLICT")
        self.runs[key] = run
        for step in steps:
            self.steps[(run.organization_id, step.step_run_id)] = step

    def get_snapshot(self, organization_id: str, snapshot_id: UUID) -> WorkflowSnapshot | None:
        return self.snapshots.get((organization_id, snapshot_id))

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
        allowed_owners = {
            "L2-M02", "L2-M03", "L2-M04", "L2-M05", "L2-M06", "L2-M07", "L2-M08"
        }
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
            )
        )
        if result.rowcount != 1:
            raise ConflictError()


__all__ = ["InMemoryWorkflowStore", "SqlCompareAndSet"]
