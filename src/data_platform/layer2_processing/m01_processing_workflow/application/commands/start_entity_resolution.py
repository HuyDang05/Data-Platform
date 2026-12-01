"""Explicitly open the cross-source M05 gate after normalization is complete."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import timedelta
from hashlib import sha256
from uuid import UUID

from data_platform.layer2_processing.m01_processing_workflow.domain.errors import WorkflowError
from data_platform.layer2_processing.m01_processing_workflow.ports import Clock, UnitOfWorkFactory

from .dispatch_ready_steps import DispatchReadySteps


@dataclass(frozen=True, slots=True)
class EntityResolutionStartOutcome:
    cohort_id: str
    run_ids: tuple[UUID, ...]
    dispatched_steps: int
    outcome: str


class StartEntityResolution:
    """Validate a source cohort and dispatch its M05 work as one operator action."""

    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        dispatcher: DispatchReadySteps,
        clock: Clock | None = None,
        processing_deadline: timedelta | None = None,
    ) -> None:
        self._uow_factory = uow_factory
        self._dispatcher = dispatcher
        self._clock = clock
        self._processing_deadline = processing_deadline

    def __call__(
        self,
        organization_id: str,
        run_ids: tuple[UUID, ...],
    ) -> EntityResolutionStartOutcome:
        selected = tuple(sorted(set(run_ids), key=str))
        if len(selected) < 2:
            raise WorkflowError("L2-M05-MULTI-SOURCE-REQUIRED", "NON_RETRYABLE")

        source_ids: set[str] = set()
        already_started = True
        with self._uow_factory() as uow:
            for run_id in selected:
                run = uow.store.get_run(organization_id, run_id)
                if run is None:
                    raise WorkflowError("L2-M05-RUN-NOT-FOUND", "NON_RETRYABLE")
                if run.state != "RUNNING":
                    raise WorkflowError("L2-M05-RUN-NOT-ACTIVE", "NON_RETRYABLE")
                snapshot = uow.store.get_snapshot(organization_id, run.snapshot_id)
                if snapshot is None:
                    raise WorkflowError("L2-M05-SNAPSHOT-NOT-FOUND", "NON_RETRYABLE")
                source_ids.add(str(snapshot.read_reference.source_id))
                nodes = {node.node_key: node for node in snapshot.nodes}
                steps = {
                    step.node_key: step for step in uow.store.list_steps(organization_id, run_id)
                }
                m04 = [steps[key] for key, node in nodes.items() if node.target_module == "L2-M04"]
                m05 = [steps[key] for key, node in nodes.items() if node.target_module == "L2-M05"]
                if not m04 or not m05:
                    raise WorkflowError("L2-M05-WORK-NOT-CONFIGURED", "NON_RETRYABLE")
                if any(step.state != "SUCCEEDED" for step in m04):
                    raise WorkflowError("L2-M05-NORMALIZATION-INCOMPLETE", "NON_RETRYABLE")
                if any(nodes[step.node_key].activation_mode != "MANUAL" for step in m05):
                    raise WorkflowError("L2-M05-LEGACY-RUN-RESTART-REQUIRED", "NON_RETRYABLE")
                if any(step.state == "PENDING" for step in m05):
                    already_started = False

        if len(source_ids) < 2:
            raise WorkflowError("L2-M05-DISTINCT-SOURCES-REQUIRED", "NON_RETRYABLE")

        self._renew_deadlines(organization_id, selected)
        dispatched = 0
        for run_id in selected:
            dispatched += self._dispatcher(
                organization_id,
                run_id,
                worker="m05-cohort-dispatch",
                allowed_manual_modules=frozenset({"L2-M05"}),
            )
        material = f"{organization_id}:{','.join(str(item) for item in selected)}"
        cohort_id = sha256(material.encode("utf-8")).hexdigest()[:24]
        return EntityResolutionStartOutcome(
            cohort_id=cohort_id,
            run_ids=selected,
            dispatched_steps=dispatched,
            outcome="ALREADY_STARTED" if already_started else "STARTED",
        )

    def _renew_deadlines(self, organization_id: str, run_ids: tuple[UUID, ...]) -> None:
        """Give the cohort a full processing window from the moment M05 is opened.

        A run's deadline bounds processing time.  The manual M05 gate can be
        opened hours after M04 finished; counting that operator wait against
        the run made a late start fail with L2-M01-DEADLINE-EXCEEDED half way
        through entity resolution.  Deadlines are only ever extended.
        """
        if self._clock is None or self._processing_deadline is None:
            return
        renewed_until = self._clock.now() + self._processing_deadline
        with self._uow_factory() as uow:
            for run_id in run_ids:
                run = uow.store.get_run(organization_id, run_id)
                if run is None or run.deadline_at >= renewed_until:
                    continue
                uow.store.save_run(
                    replace(run, deadline_at=renewed_until, revision=run.revision + 1),
                    expected_revision=run.revision,
                )
            uow.commit()


__all__ = ["EntityResolutionStartOutcome", "StartEntityResolution"]
