"""Activate dependency-ready steps and create durable fenced command intents."""

from dataclasses import replace
from datetime import timedelta
from typing import cast
from uuid import UUID

from data_platform.layer2_processing.contracts.v1.references import ImmutableArtifactReferenceV1
from data_platform.layer2_processing.m01_processing_workflow.application.propagation import (
    propagate_dependency_failures,
    terminalize_run_if_complete,
)
from data_platform.layer2_processing.m01_processing_workflow.domain import (
    RUN_OUTPUT_SET_KIND,
    command_idempotency_key,
    run_output_set,
)
from data_platform.layer2_processing.m01_processing_workflow.domain.errors import WorkflowError
from data_platform.layer2_processing.m01_processing_workflow.ports import (
    Clock,
    IdGenerator,
    UnitOfWorkFactory,
)
from data_platform.layer2_processing.m01_processing_workflow.ports.messaging import DeliveryIntent
from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    CorrelationV1,
    ProcessingStepCommandV1,
    SourceHandoffV1,
    WorkflowContextV1,
)
from data_platform.layer2_processing.m01_processing_workflow.public.v1.common import ModuleId
from data_platform.layer2_processing.m01_processing_workflow.public.v1.steps import StepOperation


class DispatchReadySteps:
    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        clock: Clock,
        ids: IdGenerator,
        *,
        lease_interval: timedelta,
        queue_lease_interval: timedelta | None = None,
    ) -> None:
        self._uow_factory = uow_factory
        self._clock = clock
        self._ids = ids
        # A dispatched command may legitimately wait in a solo worker's queue
        # behind other runs.  Its lease therefore covers the broker's own
        # redelivery window; the shorter execution lease starts once a worker
        # reports RUNNING.  Expiring queued work re-dispatched duplicates and
        # burned the attempt budget of healthy steps.
        self._lease_interval = max(lease_interval, queue_lease_interval or lease_interval)

    def __call__(
        self,
        organization_id: str,
        run_id: UUID,
        *,
        worker: str = "m01-dispatch",
        allowed_manual_modules: frozenset[str] = frozenset(),
    ) -> int:
        with self._uow_factory() as uow:
            run = uow.store.get_run(organization_id, run_id)
            if run is None:
                raise WorkflowError("L2-M01-NOT-FOUND", "NON_RETRYABLE")
            if run.state == "PLANNED":
                started = run.transition("RUNNING", expected_revision=run.revision)
                uow.store.save_run(started, expected_revision=run.revision)
                run = started
            if run.state != "RUNNING":
                uow.commit()
                return 0
            now = self._clock.now()
            if now >= run.deadline_at:
                for step in uow.store.list_steps(organization_id, run_id):
                    if step.state in {
                        "PENDING",
                        "READY",
                        "DISPATCHED",
                        "RUNNING",
                        "RETRY_WAIT",
                    }:
                        blocked = step.transition("BLOCKED", expected_revision=step.revision)
                        blocked = replace(
                            blocked,
                            terminal_reason_code="L2-M01-DEADLINE-EXCEEDED",
                            lease_owner=None,
                            lease_expires_at=None,
                        )
                        uow.store.save_step(
                            organization_id, blocked, expected_revision=step.revision
                        )
                failed = run.transition("FAILED", expected_revision=run.revision)
                uow.store.save_run(failed, expected_revision=run.revision)
                uow.commit()
                return 0
            snapshot = uow.store.get_snapshot(organization_id, run.snapshot_id)
            if snapshot is None:
                raise WorkflowError("L2-M01-SNAPSHOT-NOT-FOUND", "QUARANTINED")
            nodes = {node.node_key: node for node in snapshot.nodes}
            assets = {asset.asset_id: asset for asset in snapshot.assets}
            steps = {step.node_key: step for step in uow.store.list_steps(organization_id, run_id)}
            predecessors = {
                key: tuple(edge.predecessor for edge in snapshot.edges if edge.successor == key)
                for key in nodes
            }
            dispatched = 0
            in_flight = {
                module: sum(
                    1
                    for key, active in steps.items()
                    if nodes[key].target_module == module
                    and active.state in {"DISPATCHED", "RUNNING"}
                )
                for module in ("L2-M02", "L2-M04")
            }
            for node_key in sorted(nodes):
                node = nodes[node_key]
                step = steps[node_key]
                capacity = {"L2-M02": 1, "L2-M04": 1}.get(node.target_module)
                if capacity is not None and in_flight[node.target_module] >= capacity:
                    continue
                if (
                    step.state == "PENDING"
                    and node.activation_mode == "MANUAL"
                    and node.target_module not in allowed_manual_modules
                ):
                    continue
                if step.state == "PENDING" and node.activation_mode == "DISABLED":
                    skipped = step.transition("SKIPPED", expected_revision=step.revision)
                    uow.store.save_step(organization_id, skipped, expected_revision=step.revision)
                    steps[node_key] = skipped
                    continue
                if step.state == "PENDING":
                    prior = tuple(steps[key] for key in predecessors[node_key])
                    if prior and not all(item.state == "SUCCEEDED" for item in prior):
                        continue
                    ready = step.transition("READY", expected_revision=step.revision)
                elif step.state in {"READY", "RETRY_WAIT"}:
                    ready = step
                else:
                    continue
                is_reader = node.target_module in {"L2-M02", "L2-M03"}
                if is_reader and (
                    snapshot.read_reference.status != "ACTIVE"
                    or now >= snapshot.read_reference.expires_at
                ):
                    quarantined = ready.transition("QUARANTINED", expected_revision=ready.revision)
                    quarantined = replace(
                        quarantined,
                        terminal_reason_code=(
                            "L2-M01-READ-REFERENCE-EXPIRED"
                            if now >= snapshot.read_reference.expires_at
                            else "L2-M01-READ-REFERENCE-INACTIVE"
                        ),
                    )
                    uow.store.save_step(
                        organization_id, quarantined, expected_revision=step.revision
                    )
                    steps[node_key] = quarantined
                    continue
                artifact_by_id = {}
                for predecessor in predecessors[node_key]:
                    for artifact in steps[predecessor].output_artifacts:
                        artifact_by_id[artifact.artifact_id] = artifact
                artifacts = tuple(artifact_by_id.values())
                if node.target_module == "L2-M08" and artifacts:
                    # A run-level gate depends on hundreds of outputs; the
                    # command carries one exact digest of them all and M08
                    # re-derives it from the run before reading anything.
                    set_id, set_checksum = run_output_set(
                        [
                            (
                                predecessor,
                                artifact.artifact_kind,
                                str(artifact.artifact_id),
                                artifact.artifact_version,
                                artifact.checksum_sha256,
                            )
                            for predecessor in predecessors[node_key]
                            for artifact in steps[predecessor].output_artifacts
                        ]
                    )
                    artifacts = (
                        ImmutableArtifactReferenceV1(
                            artifact_id=set_id,
                            artifact_kind=RUN_OUTPUT_SET_KIND,
                            artifact_version=1,
                            checksum_sha256=set_checksum,
                        ),
                    )
                if not is_reader and not artifacts:
                    continue
                claimed = ready.claim(
                    owner=worker,
                    expires_at=min(now + self._lease_interval, run.deadline_at),
                    max_attempts=snapshot.max_attempts_per_step,
                )
                command_id = self._ids.new()
                lease_expires_at = claimed.lease_expires_at
                if lease_expires_at is None:
                    raise WorkflowError("L2-M01-LEASE-NOT-SET", "QUARANTINED")
                source_handoff = None
                if is_reader:
                    source_handoff = SourceHandoffV1(
                        read_reference=snapshot.read_reference,
                        published_asset=assets[node.asset_id],
                    )
                checkpoint = None
                if claimed.checkpoint_reference_id is not None:
                    checkpoint = uow.store.get_checkpoint(
                        organization_id, claimed.checkpoint_reference_id
                    )
                    if checkpoint is None:
                        raise WorkflowError("L2-M01-CHECKPOINT-NOT-FOUND", "QUARANTINED")
                command = ProcessingStepCommandV1(
                    command_id=command_id,
                    target_module=cast(ModuleId, node.target_module),
                    operation=cast(StepOperation, node.operation),
                    context=WorkflowContextV1(
                        organization_id=organization_id,
                        run_id=run.run_id,
                        step_run_id=claimed.step_run_id,
                        snapshot_id=snapshot.snapshot_id,
                        snapshot_checksum=snapshot.checksum,
                        policy_id=snapshot.policy_id,
                        policy_version=snapshot.policy_version,
                        deadline_at=run.deadline_at,
                        correlation=CorrelationV1(
                            correlation_id=run.correlation_id,
                            causation_id=run.causation_id,
                        ),
                    ),
                    attempt=claimed.attempt,
                    max_attempts=snapshot.max_attempts_per_step,
                    fencing_token=claimed.fencing_token,
                    lease_expires_at=lease_expires_at,
                    idempotency_key=command_idempotency_key(
                        step_run_id=claimed.step_run_id,
                        attempt=claimed.attempt,
                        effect_key=claimed.semantic_effect_key,
                    ),
                    semantic_effect_key=claimed.semantic_effect_key,
                    source_handoff=source_handoff,
                    input_artifacts=artifacts,
                    checkpoint=checkpoint,
                )
                intent = DeliveryIntent(
                    organization_id,
                    command_id,
                    claimed.step_run_id,
                    command.model_dump_json(exclude_none=False).encode("utf-8"),
                    claimed.semantic_effect_key,
                    claimed.attempt,
                    claimed.fencing_token,
                    now,
                )
                uow.store.save_step(organization_id, claimed, expected_revision=step.revision)
                uow.store.add_delivery(intent)
                steps[node_key] = claimed
                if capacity is not None:
                    in_flight[node.target_module] += 1
                dispatched += 1
            steps = propagate_dependency_failures(uow.store, organization_id, snapshot, steps)
            terminalize_run_if_complete(uow.store, run, tuple(steps.values()), snapshot)
            uow.commit()
            return dispatched


__all__ = ["DispatchReadySteps"]
