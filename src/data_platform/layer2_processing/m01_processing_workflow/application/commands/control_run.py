"""Idempotent pause, resume, cancel and replay commands."""

from dataclasses import replace
from datetime import timedelta
from hashlib import sha256

from data_platform.layer2_processing.m01_processing_workflow.application.models import (
    ControlOutcome,
)
from data_platform.layer2_processing.m01_processing_workflow.domain import (
    TERMINAL_RUN_STATES,
    TERMINAL_STEP_STATES,
)
from data_platform.layer2_processing.m01_processing_workflow.domain.errors import (
    ConflictError,
    WorkflowError,
)
from data_platform.layer2_processing.m01_processing_workflow.ports import (
    Clock,
    IdGenerator,
    UnitOfWorkFactory,
)
from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    WorkflowControlCommandV1,
)


class ControlRun:
    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        ids: IdGenerator,
        clock: Clock,
        replay_deadline: timedelta,
    ) -> None:
        self._uow_factory = uow_factory
        self._ids = ids
        self._clock = clock
        self._replay_deadline = replay_deadline

    def __call__(self, command: WorkflowControlCommandV1) -> ControlOutcome:
        digest = sha256(command.model_dump_json(exclude_none=False).encode()).hexdigest()
        fresh_restart = (
            command.action == "REPLAY" and command.reason_code == "L2-M01-OPERATOR-FRESH-RESTART"
        )
        with self._uow_factory() as uow:
            prior = uow.store.get_control(command.organization_id, command.command_id)
            if prior is not None:
                if prior.command_digest != digest:
                    raise ConflictError("L2-M01-CONTROL-ID-CONFLICT")
                return prior
            run = uow.store.get_run(command.organization_id, command.run_id)
            if run is None:
                raise WorkflowError("L2-M01-NOT-FOUND", "NON_RETRYABLE")
            replay_expected_revision = command.expected_revision
            if command.action == "REPLAY" and run.state not in {
                "SUCCEEDED",
                "FAILED",
                "CANCELLED",
                "QUARANTINED",
            }:
                if run.state != "CANCEL_REQUESTED":
                    cancel_requested = run.transition(
                        "CANCEL_REQUESTED", expected_revision=command.expected_revision
                    )
                    uow.store.save_run(cancel_requested, expected_revision=run.revision)
                    run = cancel_requested
                cancelled = run.transition("CANCELLED", expected_revision=run.revision)
                uow.store.save_run(cancelled, expected_revision=run.revision)
                run = cancelled
                replay_expected_revision = cancelled.revision
            old_revision = run.revision
            save_expected_revision = old_revision
            if command.action == "PAUSE":
                changed = run.transition(
                    "PAUSE_REQUESTED", expected_revision=command.expected_revision
                )
            elif command.action == "RESUME":
                changed = run.transition("RUNNING", expected_revision=command.expected_revision)
            elif command.action == "CANCEL":
                if run.state in TERMINAL_RUN_STATES:
                    changed = run
                else:
                    if run.state != "CANCEL_REQUESTED":
                        cancel_requested = run.transition(
                            "CANCEL_REQUESTED", expected_revision=command.expected_revision
                        )
                        uow.store.save_run(cancel_requested, expected_revision=run.revision)
                        run = cancel_requested
                        save_expected_revision = run.revision
                    for step in uow.store.list_steps(command.organization_id, run.run_id):
                        if step.state in TERMINAL_STEP_STATES:
                            continue
                        cancelled_step = replace(
                            step.transition("CANCELLED", expected_revision=step.revision),
                            lease_owner=None,
                            lease_expires_at=None,
                            terminal_reason_code="L2-M01-OPERATOR-CANCELLED",
                        )
                        uow.store.save_step(
                            command.organization_id,
                            cancelled_step,
                            expected_revision=step.revision,
                        )
                    changed = run.transition("CANCELLED", expected_revision=run.revision)
            else:
                changed = run.replay(
                    self._ids.new(),
                    expected_revision=replay_expected_revision,
                    deadline_at=self._clock.now() + self._replay_deadline,
                )
            if command.action == "REPLAY":
                replay_steps = tuple(
                    replace(
                        step,
                        step_run_id=self._ids.new(),
                        run_id=changed.run_id,
                        semantic_effect_key=(
                            step.semantic_effect_key
                            if not fresh_restart
                            and uow.store.effect_receipt(
                                command.organization_id, step.semantic_effect_key
                            )
                            else sha256(
                                (
                                    f"{'restart' if fresh_restart else 'replay'}:"
                                    f"{step.semantic_effect_key}:{changed.run_id}"
                                ).encode()
                            ).hexdigest()
                        ),
                        state=(
                            "SUCCEEDED"
                            if not fresh_restart
                            and uow.store.effect_receipt(
                                command.organization_id, step.semantic_effect_key
                            )
                            else "PENDING"
                        ),
                        revision=1,
                        attempt=0,
                        fencing_token=0,
                        lease_owner=None,
                        lease_expires_at=None,
                    )
                    for step in uow.store.list_steps(command.organization_id, run.run_id)
                )
                uow.store.add_replay(changed, replay_steps)
            elif changed is not run:
                uow.store.save_run(changed, expected_revision=save_expected_revision)
            outcome = ControlOutcome(
                command.organization_id,
                command.command_id,
                digest,
                run.run_id,
                command.action,
                "ACCEPTED",
                changed.revision,
                changed.run_id,
            )
            uow.store.add_control(outcome)
            uow.commit()
            return outcome


__all__ = ["ControlRun"]
