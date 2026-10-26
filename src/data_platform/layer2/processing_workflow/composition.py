"""Capability-gated, module-local composition for L2-M01."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import cast
from uuid import UUID

from uuid6 import uuid7

from data_platform.layer2.processing_workflow.application import (
    ApplyStepStatus,
    ConsumeManifest,
    ControlRun,
    DispatchReadySteps,
    ReadRuns,
    RecoverLeases,
)
from data_platform.layer2.processing_workflow.domain import WorkflowPolicy
from data_platform.layer2.processing_workflow.infrastructure.db import (
    InMemoryUnitOfWork,
    InMemoryWorkflowStore,
)
from data_platform.layer2.processing_workflow.infrastructure.policy_catalog import (
    ImmutablePolicyCatalog,
)
from data_platform.layer2.processing_workflow.ports import Clock, IdGenerator, UnitOfWorkFactory


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(UTC)


class Uuid7Generator:
    def new(self) -> UUID:
        return uuid7()


@dataclass(frozen=True, slots=True)
class ProcessingWorkflowGate:
    contract_bridge_passed: bool
    runtime_enabled: bool
    checkpoint_approved: bool


@dataclass(frozen=True, slots=True)
class ProcessingWorkflowComposition:
    consume_manifest: ConsumeManifest
    apply_step_status: ApplyStepStatus
    control_run: ControlRun
    dispatch_ready_steps: DispatchReadySteps
    recover_leases: RecoverLeases
    read_runs: ReadRuns
    store: InMemoryWorkflowStore


def build_processing_workflow_composition(
    gate: ProcessingWorkflowGate,
    *,
    store: InMemoryWorkflowStore | None = None,
    policy: WorkflowPolicy | None = None,
    clock: Clock | None = None,
    ids: IdGenerator | None = None,
) -> ProcessingWorkflowComposition:
    if not gate.contract_bridge_passed:
        raise ValueError("CP-L2-00 contract bridge capability is required")
    if not gate.runtime_enabled or not gate.checkpoint_approved:
        raise ValueError("M01 runtime requires explicit CP-L2-01 approval")
    backing_store = store or InMemoryWorkflowStore()

    def create_uow() -> InMemoryUnitOfWork:
        return InMemoryUnitOfWork(backing_store)

    uow_factory = cast(UnitOfWorkFactory, create_uow)
    selected_policy = policy or WorkflowPolicy(
        "default-processing-policy",
        "1.0",
        "0" * 64,
        timedelta(hours=1),
        timedelta(minutes=5),
        3,
        7000,
    )
    policies = ImmutablePolicyCatalog(
        {selected_policy.policy_id: selected_policy},
        {},
        default_policy_id=selected_policy.policy_id,
    )
    runtime_clock = clock or SystemClock()
    runtime_ids = ids or Uuid7Generator()
    return ProcessingWorkflowComposition(
        consume_manifest=ConsumeManifest(uow_factory, policies, runtime_clock, runtime_ids),
        apply_step_status=ApplyStepStatus(uow_factory),
        control_run=ControlRun(uow_factory, runtime_ids),
        dispatch_ready_steps=DispatchReadySteps(
            uow_factory,
            runtime_clock,
            runtime_ids,
            lease_interval=selected_policy.lease_interval,
        ),
        recover_leases=RecoverLeases(uow_factory),
        read_runs=ReadRuns(uow_factory),
        store=backing_store,
    )


__all__ = [
    "ProcessingWorkflowComposition",
    "ProcessingWorkflowGate",
    "SystemClock",
    "Uuid7Generator",
    "build_processing_workflow_composition",
]
