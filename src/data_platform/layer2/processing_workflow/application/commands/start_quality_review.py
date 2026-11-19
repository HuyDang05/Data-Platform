"""Open the run-level M08 quality gate for cohorts whose M05-M07 work is done.

M08 judges the exact outputs of a finished run, so it starts only by an
explicit operator action once every active M05, M06 and M07 step succeeded.

Run shapes accepted (same rules as the M06/M07 gates):

* a RUNNING run whose snapshot already has the MANUAL ``run:quality`` node
  (e.g. M06/M07 were re-run and the gate waits) - the gate is simply opened;
* a terminal run without a quality node (an M01-M07 run) - a REPLAY run is
  created on a successor snapshot that adds the node and completes by
  FINAL_PUBLISH; every committed M02-M07 effect is reused;
* a terminal run that already has the quality node - M08 alone is re-run
  (a fresh effect key, so review outcomes applied since are re-evaluated).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from hashlib import sha256
from uuid import UUID

from data_platform.layer2.processing_workflow.domain import (
    QUALITY_NODE_KEY,
    TERMINAL_RUN_STATES,
    StepRun,
    WorkflowPolicy,
    document_asset_ids,
    extend_snapshot_with_quality,
)
from data_platform.layer2.processing_workflow.domain.errors import WorkflowError
from data_platform.layer2.processing_workflow.ports import Clock, IdGenerator, UnitOfWorkFactory

from .dispatch_ready_steps import DispatchReadySteps

_UPSTREAM = frozenset({"L2-M05", "L2-M06", "L2-M07"})


@dataclass(frozen=True, slots=True)
class QualityReviewStartOutcome:
    cohort_id: str
    run_ids: tuple[UUID, ...]
    extended: tuple[tuple[UUID, UUID], ...]
    dispatched_steps: int
    outcome: str


def quality_effect_key(run_id: UUID, snapshot_checksum: str) -> str:
    return sha256(f"quality:{run_id}:{snapshot_checksum}".encode()).hexdigest()


class StartQualityReview:
    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        dispatcher: DispatchReadySteps,
        clock: Clock,
        ids: IdGenerator,
        policy: WorkflowPolicy,
    ) -> None:
        if not policy.enable_m08 or policy.m08_activation != "MANUAL":
            raise ValueError("StartQualityReview requires a manual-M08 policy")
        self._uow_factory = uow_factory
        self._dispatcher = dispatcher
        self._clock = clock
        self._ids = ids
        self._policy = policy

    def __call__(
        self, organization_id: str, run_ids: tuple[UUID, ...]
    ) -> QualityReviewStartOutcome:
        selected = tuple(sorted(set(run_ids), key=str))
        if not selected:
            raise WorkflowError("L2-M08-RUNS-REQUIRED", "NON_RETRYABLE")
        targets: list[UUID] = []
        extended: list[tuple[UUID, UUID]] = []
        already_started = True
        deadline = self._policy.deadline
        with self._uow_factory() as uow:
            store = uow.store
            for run_id in selected:
                run = store.get_run(organization_id, run_id)
                if run is None:
                    raise WorkflowError("L2-M08-RUN-NOT-FOUND", "NON_RETRYABLE")
                snapshot = store.get_snapshot(organization_id, run.snapshot_id)
                if snapshot is None:
                    raise WorkflowError("L2-M08-SNAPSHOT-NOT-FOUND", "NON_RETRYABLE")
                nodes = {node.node_key: node for node in snapshot.nodes}
                if self._policy.m07_asset_scope == "DOCUMENTS_ONLY" and not document_asset_ids(
                    snapshot
                ):
                    raise WorkflowError("L2-M08-NO-DOCUMENTS", "NON_RETRYABLE")
                steps = {step.node_key: step for step in store.list_steps(organization_id, run_id)}
                upstream = [
                    steps[key]
                    for key, node in nodes.items()
                    if node.target_module in _UPSTREAM
                    and node.activation_mode != "DISABLED"
                    and key in steps
                ]
                if not upstream:
                    raise WorkflowError("L2-M08-WORK-NOT-CONFIGURED", "NON_RETRYABLE")
                if any(step.state != "SUCCEEDED" for step in upstream):
                    raise WorkflowError("L2-M08-UPSTREAM-INCOMPLETE", "NON_RETRYABLE")
                quality = nodes.get(QUALITY_NODE_KEY)
                manual = quality is not None and quality.activation_mode == "MANUAL"
                if manual and run.state == "RUNNING":
                    if steps[QUALITY_NODE_KEY].state == "PENDING":
                        already_started = False
                    renewed = self._clock.now() + deadline
                    if run.deadline_at < renewed:
                        store.save_run(
                            replace(run, deadline_at=renewed, revision=run.revision + 1),
                            expected_revision=run.revision,
                        )
                    targets.append(run_id)
                    continue
                if run.state not in TERMINAL_RUN_STATES:
                    raise WorkflowError("L2-M08-RUN-NOT-ELIGIBLE", "NON_RETRYABLE")
                # Re-use an extension created by an earlier click.
                prior = next(
                    (
                        item
                        for item in store.list_lineage(organization_id, run.root_run_id)
                        if item.replay_of_run_id == run.run_id
                        and item.state not in TERMINAL_RUN_STATES
                    ),
                    None,
                )
                if prior is not None:
                    targets.append(prior.run_id)
                    extended.append((run.run_id, prior.run_id))
                    continue
                already_started = False
                now = self._clock.now()
                successor = (
                    snapshot
                    if manual
                    else extend_snapshot_with_quality(
                        snapshot,
                        snapshot_id=self._ids.new(),
                        policy=self._policy,
                        deadline_at=now + deadline,
                    )
                )
                replayed = run.replay(
                    self._ids.new(), expected_revision=run.revision, deadline_at=now + deadline
                )
                replayed = replace(
                    replayed,
                    snapshot_id=successor.snapshot_id,
                    snapshot_checksum=successor.checksum,
                )
                successor_nodes = {node.node_key: node for node in successor.nodes}
                replay_steps: list[StepRun] = []
                for step in store.list_steps(organization_id, run.run_id):
                    node = successor_nodes[step.node_key]
                    receipt = store.effect_receipt(organization_id, step.semantic_effect_key)
                    reuse = (
                        step.state == "SUCCEEDED"
                        and receipt is not None
                        and node.target_module != "L2-M08"
                    )
                    replay_steps.append(
                        replace(
                            step,
                            step_run_id=self._ids.new(),
                            run_id=replayed.run_id,
                            semantic_effect_key=(
                                step.semantic_effect_key
                                if reuse
                                else sha256(
                                    f"quality:{step.semantic_effect_key}:{replayed.run_id}".encode()
                                ).hexdigest()
                            ),
                            state="SUCCEEDED" if reuse else "PENDING",
                            revision=1,
                            attempt=0,
                            fencing_token=0,
                            lease_owner=None,
                            lease_expires_at=None,
                            terminal_reason_code=None,
                            output_artifacts=step.output_artifacts if reuse else (),
                        )
                    )
                if not any(step.node_key == QUALITY_NODE_KEY for step in replay_steps):
                    replay_steps.append(
                        StepRun(
                            step_run_id=self._ids.new(),
                            run_id=replayed.run_id,
                            node_key=QUALITY_NODE_KEY,
                            semantic_effect_key=quality_effect_key(
                                replayed.run_id, successor.checksum
                            ),
                        )
                    )
                if successor is not snapshot:
                    store.add_snapshot(organization_id, successor)
                store.add_replay(replayed, tuple(replay_steps))
                targets.append(replayed.run_id)
                extended.append((run.run_id, replayed.run_id))
            uow.commit()

        dispatched = 0
        for run_id in targets:
            dispatched += self._dispatcher(
                organization_id,
                run_id,
                worker="m08-cohort-dispatch",
                allowed_manual_modules=frozenset({"L2-M08"}),
            )
        material = f"m08:{organization_id}:{','.join(str(item) for item in selected)}"
        return QualityReviewStartOutcome(
            cohort_id=sha256(material.encode("utf-8")).hexdigest()[:24],
            run_ids=tuple(targets),
            extended=tuple(extended),
            dispatched_steps=dispatched,
            outcome="ALREADY_STARTED" if already_started else "STARTED",
        )


__all__ = ["QualityReviewStartOutcome", "StartQualityReview", "quality_effect_key"]
