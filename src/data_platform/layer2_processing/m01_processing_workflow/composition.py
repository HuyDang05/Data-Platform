"""Capability-gated, module-local composition for L2-M01."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, cast
from uuid import UUID

from uuid6 import uuid7

from data_platform.layer2_processing.m01_processing_workflow.application import (
    ApplyStepStatus,
    ConsumeManifest,
    ControlRun,
    DeleteProcess,
    DispatchReadySteps,
    ReadRuns,
    RecoverLeases,
    StartChunkingEmbedding,
    StartEntityResolution,
    StartQualityReview,
    StartSemanticEnrichment,
)
from data_platform.layer2_processing.m01_processing_workflow.domain import WorkflowPolicy
from data_platform.layer2_processing.m01_processing_workflow.infrastructure.db import (
    InMemoryUnitOfWork,
    InMemoryWorkflowStore,
)
from data_platform.layer2_processing.m01_processing_workflow.infrastructure.policy_catalog import (
    ImmutablePolicyCatalog,
)
from data_platform.layer2_processing.m01_processing_workflow.ports import (
    Clock,
    IdGenerator,
    UnitOfWorkFactory,
)


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(UTC)


class Uuid7Generator:
    def new(self) -> UUID:
        return uuid7()


#: Matches the default broker visibility timeout: an unacknowledged Redis
#: delivery is redelivered within this window, so a queued command is only
#: presumed lost after it.
DEFAULT_DISPATCH_QUEUE_LEASE = timedelta(hours=4)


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
    delete_process: DeleteProcess
    dispatch_ready_steps: DispatchReadySteps
    recover_leases: RecoverLeases
    start_entity_resolution: StartEntityResolution
    read_runs: ReadRuns
    store: Any
    uow_factory: UnitOfWorkFactory
    #: Manual M06 gate; present only when an M06-enabled policy is composed.
    start_semantic_enrichment: StartSemanticEnrichment | None = None
    #: Manual M07 gate; present only when a manual-M07 policy is composed.
    start_chunking_embedding: StartChunkingEmbedding | None = None
    #: Manual run-level M08 gate; present only when a manual-M08 policy is composed.
    start_quality_review: StartQualityReview | None = None


def build_processing_workflow_composition(
    gate: ProcessingWorkflowGate,
    *,
    store: InMemoryWorkflowStore | None = None,
    uow_factory: UnitOfWorkFactory | None = None,
    policy: WorkflowPolicy | None = None,
    clock: Clock | None = None,
    ids: IdGenerator | None = None,
    dispatch_queue_lease: timedelta | None = DEFAULT_DISPATCH_QUEUE_LEASE,
    semantic_policy: WorkflowPolicy | None = None,
    embedding_policy: WorkflowPolicy | None = None,
    quality_policy: WorkflowPolicy | None = None,
) -> ProcessingWorkflowComposition:
    if not gate.contract_bridge_passed:
        raise ValueError("CP-L2-00 contract bridge capability is required")
    if not gate.runtime_enabled or not gate.checkpoint_approved:
        raise ValueError("M01 runtime requires explicit CP-L2-01 approval")
    if store is not None and uow_factory is not None:
        raise ValueError("provide either store or uow_factory, not both")
    backing_store: Any = store
    selected_uow_factory = uow_factory
    if selected_uow_factory is None:
        backing_store = store or InMemoryWorkflowStore()

        def create_uow() -> InMemoryUnitOfWork:
            return InMemoryUnitOfWork(backing_store)

        selected_uow_factory = cast(UnitOfWorkFactory, create_uow)
    selected_policy = policy or WorkflowPolicy(
        "thesis-m01-m05-v1",
        "1.0",
        "f22961b41a266977717d9714f620ae6ad24401fcc934b03ad63213d590f507a0",
        timedelta(hours=12),
        # A run may dispatch tens of assets to a single Windows worker.  The
        # lease must cover time spent waiting in that worker's queue as well
        # as execution time; five minutes made healthy queued PDF work expire.
        timedelta(minutes=15),
        3,
        7000,
        enable_m05=True,
        enable_m06=False,
        enable_m07=False,
        enable_m08=False,
    )
    policies = ImmutablePolicyCatalog(
        {selected_policy.policy_id: selected_policy},
        {},
        default_policy_id=selected_policy.policy_id,
    )
    runtime_clock = clock or SystemClock()
    runtime_ids = ids or Uuid7Generator()
    ready_dispatcher = DispatchReadySteps(
        selected_uow_factory,
        runtime_clock,
        runtime_ids,
        lease_interval=selected_policy.lease_interval,
        queue_lease_interval=dispatch_queue_lease,
    )
    return ProcessingWorkflowComposition(
        consume_manifest=ConsumeManifest(
            selected_uow_factory, policies, runtime_clock, runtime_ids
        ),
        apply_step_status=ApplyStepStatus(selected_uow_factory, selected_policy.lease_interval),
        control_run=ControlRun(
            selected_uow_factory,
            runtime_ids,
            runtime_clock,
            selected_policy.deadline,
        ),
        delete_process=DeleteProcess(selected_uow_factory),
        dispatch_ready_steps=ready_dispatcher,
        recover_leases=RecoverLeases(selected_uow_factory),
        start_entity_resolution=StartEntityResolution(
            selected_uow_factory,
            ready_dispatcher,
            runtime_clock,
            selected_policy.deadline,
        ),
        read_runs=ReadRuns(selected_uow_factory),
        store=backing_store,
        uow_factory=selected_uow_factory,
        start_semantic_enrichment=(
            StartSemanticEnrichment(
                selected_uow_factory,
                ready_dispatcher,
                runtime_clock,
                runtime_ids,
                semantic_policy,
            )
            if semantic_policy is not None
            else None
        ),
        start_chunking_embedding=(
            StartChunkingEmbedding(
                selected_uow_factory,
                ready_dispatcher,
                runtime_clock,
                runtime_ids,
                embedding_policy,
            )
            if embedding_policy is not None
            else None
        ),
        start_quality_review=(
            StartQualityReview(
                selected_uow_factory,
                ready_dispatcher,
                runtime_clock,
                runtime_ids,
                quality_policy,
            )
            if quality_policy is not None
            else None
        ),
    )


__all__ = [
    "ProcessingWorkflowComposition",
    "ProcessingWorkflowGate",
    "SystemClock",
    "Uuid7Generator",
    "build_processing_workflow_composition",
]
