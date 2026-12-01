"""Open the M07 gate for a cohort whose accepted M06 results exist.

SEMANTIC_TEXT chunks carry context from the accepted M06 batch of their
document, so M07 starts only by an explicit operator action after every M06
step of the run's documents succeeded.

Run shapes accepted (same rules as the M06 gate):

* a RUNNING run whose snapshot already has MANUAL ``:embedding`` nodes - the
  gate is simply opened;
* a terminal M01-M06 run (``:embedding`` DISABLED) - a REPLAY run is created on
  a successor snapshot that only enables the document ``:embedding`` nodes;
  every committed M02-M06 effect is reused;
* a terminal run whose ``:embedding`` nodes are already MANUAL - M07 alone is
  re-run (fresh effect keys; identical inputs still reproduce identical sets).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from hashlib import sha256
from uuid import UUID

from data_platform.layer2_processing.m01_processing_workflow.domain import (
    TERMINAL_RUN_STATES,
    WorkflowPolicy,
    document_asset_ids,
    extend_snapshot_with_embedding,
)
from data_platform.layer2_processing.m01_processing_workflow.domain.errors import WorkflowError
from data_platform.layer2_processing.m01_processing_workflow.ports import (
    Clock,
    IdGenerator,
    UnitOfWorkFactory,
)

from .dispatch_ready_steps import DispatchReadySteps

# Re-running M07 also invalidates the run-level M08 gate (it judged the old chunks).
_RECOMPUTED = frozenset({"L2-M07", "L2-M08"})


@dataclass(frozen=True, slots=True)
class ChunkingEmbeddingStartOutcome:
    cohort_id: str
    run_ids: tuple[UUID, ...]
    extended: tuple[tuple[UUID, UUID], ...]
    dispatched_steps: int
    outcome: str


class StartChunkingEmbedding:
    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        dispatcher: DispatchReadySteps,
        clock: Clock,
        ids: IdGenerator,
        policy: WorkflowPolicy,
    ) -> None:
        if not policy.enable_m07 or policy.m07_activation != "MANUAL":
            raise ValueError("StartChunkingEmbedding requires a manual-M07 policy")
        self._uow_factory = uow_factory
        self._dispatcher = dispatcher
        self._clock = clock
        self._ids = ids
        self._policy = policy

    def __call__(
        self, organization_id: str, run_ids: tuple[UUID, ...]
    ) -> ChunkingEmbeddingStartOutcome:
        selected = tuple(sorted(set(run_ids), key=str))
        if not selected:
            raise WorkflowError("L2-M07-RUNS-REQUIRED", "NON_RETRYABLE")
        targets: list[UUID] = []
        extended: list[tuple[UUID, UUID]] = []
        already_started = True
        deadline = self._policy.deadline
        with self._uow_factory() as uow:
            store = uow.store
            for run_id in selected:
                run = store.get_run(organization_id, run_id)
                if run is None:
                    raise WorkflowError("L2-M07-RUN-NOT-FOUND", "NON_RETRYABLE")
                snapshot = store.get_snapshot(organization_id, run.snapshot_id)
                if snapshot is None:
                    raise WorkflowError("L2-M07-SNAPSHOT-NOT-FOUND", "NON_RETRYABLE")
                nodes = {node.node_key: node for node in snapshot.nodes}
                steps = {step.node_key: step for step in store.list_steps(organization_id, run_id)}
                documents = document_asset_ids(snapshot)
                if self._policy.m07_asset_scope == "DOCUMENTS_ONLY" and not documents:
                    raise WorkflowError("L2-M07-NO-DOCUMENTS", "NON_RETRYABLE")
                in_scope = (
                    documents
                    if self._policy.m07_asset_scope == "DOCUMENTS_ONLY"
                    else frozenset(node.asset_id for node in snapshot.nodes if node.asset_id)
                )
                m06 = [
                    steps[key]
                    for key, node in nodes.items()
                    if node.target_module == "L2-M06" and node.asset_id in in_scope
                ]
                m07 = [
                    node
                    for node in nodes.values()
                    if node.target_module == "L2-M07" and node.asset_id in in_scope
                ]
                if not m06 or not m07:
                    raise WorkflowError("L2-M07-WORK-NOT-CONFIGURED", "NON_RETRYABLE")
                if any(step.state != "SUCCEEDED" for step in m06):
                    raise WorkflowError("L2-M07-SEMANTICS-INCOMPLETE", "NON_RETRYABLE")
                manual = all(node.activation_mode == "MANUAL" for node in m07)
                if manual and run.state == "RUNNING":
                    if any(steps[node.node_key].state == "PENDING" for node in m07):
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
                    raise WorkflowError("L2-M07-RUN-NOT-ELIGIBLE", "NON_RETRYABLE")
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
                    else extend_snapshot_with_embedding(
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
                        and node.target_module not in _RECOMPUTED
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
                                    f"embedding:{step.semantic_effect_key}:{replayed.run_id}".encode()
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
                worker="m07-cohort-dispatch",
                allowed_manual_modules=frozenset({"L2-M07"}),
            )
        material = f"m07:{organization_id}:{','.join(str(item) for item in selected)}"
        return ChunkingEmbeddingStartOutcome(
            cohort_id=sha256(material.encode("utf-8")).hexdigest()[:24],
            run_ids=tuple(targets),
            extended=tuple(extended),
            dispatched_steps=dispatched,
            outcome="ALREADY_STARTED" if already_started else "STARTED",
        )


__all__ = ["ChunkingEmbeddingStartOutcome", "StartChunkingEmbedding"]
