"""Open the M06 gate for a cohort whose M05 graph is complete.

M06 reads cross-asset M05 relations (a PDF mention resolved against a
customer of another source), so it starts only by an explicit operator action
after every M05 step of the cohort succeeded - the same rule as the M05 gate.

Two run shapes are accepted:

* a RUNNING run whose snapshot already has MANUAL ``:semantics`` nodes - the
  gate is simply opened;
* a terminal run (M01-M05: ``:semantics`` DISABLED, or an M01-M06 run whose
  M06 is re-run) - a REPLAY run
  is created on a successor snapshot that only adds the M06 nodes.  Every
  committed M02-M05 step effect is reused, so nothing upstream is recomputed.

``refresh_entity_resolution`` re-runs M05 as well (M02-M04 are still reused):
used after an M05 policy change such as new identifier aliases.  Only the M05
steps are dispatched; the M06 gate is opened by a later start once M05 is done.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from hashlib import sha256
from uuid import UUID

from data_platform.layer2_processing.m01_processing_workflow.domain import (
    TERMINAL_RUN_STATES,
    WorkflowPolicy,
    extend_snapshot_with_semantics,
)
from data_platform.layer2_processing.m01_processing_workflow.domain.errors import WorkflowError
from data_platform.layer2_processing.m01_processing_workflow.ports import (
    Clock,
    IdGenerator,
    UnitOfWorkFactory,
)

from .dispatch_ready_steps import DispatchReadySteps

#: Fresh effect keys for recomputed steps (never reuse a committed receipt).
_EFFECT_PREFIX = {
    "L2-M05": "refresh",
    "L2-M06": "semantics",
    "L2-M07": "embedding",
    "L2-M08": "quality",
}


@dataclass(frozen=True, slots=True)
class SemanticEnrichmentStartOutcome:
    cohort_id: str
    run_ids: tuple[UUID, ...]
    extended: tuple[tuple[UUID, UUID], ...]
    dispatched_steps: int
    outcome: str


class StartSemanticEnrichment:
    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        dispatcher: DispatchReadySteps,
        clock: Clock,
        ids: IdGenerator,
        policy: WorkflowPolicy,
    ) -> None:
        if not policy.enable_m06 or policy.m06_activation != "MANUAL":
            raise ValueError("StartSemanticEnrichment requires a manual-M06 policy")
        self._uow_factory = uow_factory
        self._dispatcher = dispatcher
        self._clock = clock
        self._ids = ids
        self._policy = policy

    def __call__(
        self,
        organization_id: str,
        run_ids: tuple[UUID, ...],
        *,
        refresh_entity_resolution: bool = False,
    ) -> SemanticEnrichmentStartOutcome:
        # M07 chunks embed accepted M06 context: whenever M06 is recomputed its
        # (manual) M07 steps are invalidated too and wait for the M07 gate.
        recomputed = frozenset(
            {"L2-M06", "L2-M05", "L2-M07", "L2-M08"}
            if refresh_entity_resolution
            else {"L2-M06", "L2-M07", "L2-M08"}
        )
        selected = tuple(sorted(set(run_ids), key=str))
        if not selected:
            raise WorkflowError("L2-M06-RUNS-REQUIRED", "NON_RETRYABLE")
        targets: list[UUID] = []
        extended: list[tuple[UUID, UUID]] = []
        already_started = True
        deadline = self._policy.deadline
        with self._uow_factory() as uow:
            store = uow.store
            for run_id in selected:
                run = store.get_run(organization_id, run_id)
                if run is None:
                    raise WorkflowError("L2-M06-RUN-NOT-FOUND", "NON_RETRYABLE")
                if refresh_entity_resolution and run.state not in TERMINAL_RUN_STATES:
                    raise WorkflowError("L2-M05-REFRESH-REQUIRES-FINISHED-RUN", "NON_RETRYABLE")
                snapshot = store.get_snapshot(organization_id, run.snapshot_id)
                if snapshot is None:
                    raise WorkflowError("L2-M06-SNAPSHOT-NOT-FOUND", "NON_RETRYABLE")
                nodes = {node.node_key: node for node in snapshot.nodes}
                steps = {step.node_key: step for step in store.list_steps(organization_id, run_id)}
                m05 = [steps[key] for key, node in nodes.items() if node.target_module == "L2-M05"]
                m06 = [node for node in nodes.values() if node.target_module == "L2-M06"]
                if not m05 or not m06:
                    raise WorkflowError("L2-M06-WORK-NOT-CONFIGURED", "NON_RETRYABLE")
                if any(step.state != "SUCCEEDED" for step in m05):
                    raise WorkflowError("L2-M06-ENTITY-RESOLUTION-INCOMPLETE", "NON_RETRYABLE")
                manual = all(node.activation_mode == "MANUAL" for node in m06)
                if manual and run.state == "RUNNING":
                    if any(steps[node.node_key].state == "PENDING" for node in m06):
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
                    raise WorkflowError("L2-M06-RUN-NOT-ELIGIBLE", "NON_RETRYABLE")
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
                # A finished M01-M06 run is re-run for M06 only (e.g. to add model
                # readings skipped by a daily quota); an M01-M05 run is extended.
                successor = (
                    snapshot
                    if manual
                    else extend_snapshot_with_semantics(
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
                replay_steps = []
                for step in store.list_steps(organization_id, run.run_id):
                    node = successor_nodes[step.node_key]
                    receipt = store.effect_receipt(organization_id, step.semantic_effect_key)
                    reuse = (
                        step.state == "SUCCEEDED"
                        and receipt is not None
                        and node.target_module not in recomputed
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
                                    f"{_EFFECT_PREFIX.get(node.target_module, 'semantics')}:"
                                    f"{step.semantic_effect_key}:{replayed.run_id}".encode()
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
                worker="m05-refresh-dispatch"
                if refresh_entity_resolution
                else "m06-cohort-dispatch",
                allowed_manual_modules=frozenset(
                    {"L2-M05"} if refresh_entity_resolution else {"L2-M06"}
                ),
            )
        material = f"{organization_id}:{','.join(str(item) for item in selected)}"
        return SemanticEnrichmentStartOutcome(
            cohort_id=sha256(material.encode("utf-8")).hexdigest()[:24],
            run_ids=tuple(targets),
            extended=tuple(extended),
            dispatched_steps=dispatched,
            outcome="ALREADY_STARTED" if already_started else "STARTED",
        )


__all__ = ["SemanticEnrichmentStartOutcome", "StartSemanticEnrichment"]
