"""Organization-bound persistence ports owned by M01."""

from __future__ import annotations

from dataclasses import dataclass
from types import TracebackType
from typing import Protocol
from uuid import UUID

from data_platform.layer2_processing.m01_processing_workflow.domain import (
    OrchestrationDecision,
    ProcessingRun,
    StepRun,
    WorkflowSnapshot,
)
from data_platform.layer2_processing.m01_processing_workflow.ports.messaging import DeliveryIntent
from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    CheckpointReferenceV1,
    ManifestIntakeReceiptV1,
)


@dataclass(frozen=True, slots=True)
class InboxRecord:
    organization_id: str
    event_id: UUID
    payload_digest: str
    semantic_intake_key: str
    receipt: ManifestIntakeReceiptV1
    delivery_count: int = 1


@dataclass(frozen=True, slots=True)
class IntakeBundle:
    inbox: InboxRecord
    run: ProcessingRun | None
    snapshot: WorkflowSnapshot | None
    steps: tuple[StepRun, ...] = ()


@dataclass(frozen=True, slots=True)
class ControlOutcome:
    organization_id: str
    command_id: UUID
    command_digest: str
    run_id: UUID
    action: str
    outcome: str
    resulting_revision: int
    outcome_run_id: UUID


@dataclass(frozen=True, slots=True)
class Page:
    items: tuple[object, ...]
    next_cursor: str | None


class WorkflowStore(Protocol):
    def get_inbox(self, organization_id: str, event_id: UUID) -> InboxRecord | None: ...
    def record_redelivery(self, organization_id: str, event_id: UUID) -> InboxRecord: ...
    def get_original(self, organization_id: str, semantic_key: str) -> ProcessingRun | None: ...
    def add_intake(self, bundle: IntakeBundle) -> None: ...
    def get_run(self, organization_id: str, run_id: UUID) -> ProcessingRun | None: ...
    def list_lineage(
        self, organization_id: str, root_run_id: UUID
    ) -> tuple[ProcessingRun, ...]: ...
    def delete_lineage(self, organization_id: str, root_run_id: UUID) -> int: ...
    def save_run(self, run: ProcessingRun, *, expected_revision: int) -> None: ...
    def add_replay(self, run: ProcessingRun, steps: tuple[StepRun, ...]) -> None: ...
    def add_snapshot(self, organization_id: str, snapshot: WorkflowSnapshot) -> None: ...
    def get_snapshot(self, organization_id: str, snapshot_id: UUID) -> WorkflowSnapshot | None: ...
    def get_snapshots(
        self, organization_id: str, snapshot_ids: tuple[UUID, ...]
    ) -> dict[UUID, WorkflowSnapshot]: ...
    def list_steps(self, organization_id: str, run_id: UUID) -> tuple[StepRun, ...]: ...
    def list_steps_for_runs(
        self, organization_id: str, run_ids: tuple[UUID, ...]
    ) -> dict[UUID, tuple[StepRun, ...]]: ...
    def get_step(self, organization_id: str, step_run_id: UUID) -> StepRun | None: ...
    def save_step(self, organization_id: str, step: StepRun, *, expected_revision: int) -> None: ...
    def get_control(self, organization_id: str, command_id: UUID) -> ControlOutcome | None: ...
    def add_control(self, outcome: ControlOutcome) -> None: ...
    def append_decision(self, decision: OrchestrationDecision) -> None: ...
    def add_delivery(self, intent: DeliveryIntent) -> None: ...
    def list_deliveries(self, organization_id: str, run_id: UUID) -> tuple[DeliveryIntent, ...]: ...
    def effect_receipt(self, organization_id: str, effect_key: str) -> str | None: ...
    def link_effect(self, organization_id: str, effect_key: str, receipt_id: str) -> None: ...
    def save_checkpoint(
        self, organization_id: str, step_run_id: UUID, checkpoint: CheckpointReferenceV1
    ) -> None: ...
    def get_checkpoint(
        self, organization_id: str, checkpoint_reference_id: UUID
    ) -> CheckpointReferenceV1 | None: ...
    def page_runs(self, organization_id: str, *, cursor: str | None, limit: int) -> Page: ...


class UnitOfWork(Protocol):
    store: WorkflowStore

    def __enter__(self) -> UnitOfWork: ...
    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> bool | None: ...
    def commit(self) -> None: ...
    def rollback(self) -> None: ...


class UnitOfWorkFactory(Protocol):
    def __call__(self) -> UnitOfWork: ...


__all__ = [
    "ControlOutcome",
    "InboxRecord",
    "IntakeBundle",
    "Page",
    "UnitOfWork",
    "UnitOfWorkFactory",
    "WorkflowStore",
]
