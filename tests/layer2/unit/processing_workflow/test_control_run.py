# ruff: noqa: ANN001

from dataclasses import replace
from uuid import UUID

import pytest

from data_platform.layer2.processing_workflow.domain import ConflictError
from data_platform.layer2.processing_workflow.public.v1 import (
    CorrelationV1,
    WorkflowControlCommandV1,
)


def test_control_redelivery_is_idempotent(workflow_composition, manifest_event) -> None:
    receipt = workflow_composition.consume_manifest(manifest_event)
    run = workflow_composition.store.get_run(
        manifest_event.organization_id, receipt.processing_run_id
    )
    workflow_composition.store.runs[(run.organization_id, run.run_id)] = replace(
        run, state="RUNNING"
    )
    command = WorkflowControlCommandV1(
        command_id=UUID(int=77),
        organization_id=run.organization_id,
        run_id=run.run_id,
        action="PAUSE",
        expected_revision=1,
        actor_id="operator",
        reason_code="L2-OPERATOR-REQUEST",
        requested_at=manifest_event.occurred_at,
        correlation=CorrelationV1(correlation_id=manifest_event.correlation_id, causation_id=None),
    )
    first = workflow_composition.control_run(command)
    for _ in range(99):
        assert workflow_composition.control_run(command) == first
    with pytest.raises(ConflictError):
        workflow_composition.control_run(command.model_copy(update={"action": "CANCEL"}))


def test_resume_cancel_and_replay_paths(workflow_composition, manifest_event) -> None:
    receipt = workflow_composition.consume_manifest(manifest_event)
    run = workflow_composition.store.get_run(
        manifest_event.organization_id, receipt.processing_run_id
    )
    workflow_composition.store.runs[(run.organization_id, run.run_id)] = replace(
        run, state="PAUSED"
    )
    resume = WorkflowControlCommandV1(
        command_id=UUID(int=81),
        organization_id=run.organization_id,
        run_id=run.run_id,
        action="RESUME",
        expected_revision=1,
        actor_id="operator",
        reason_code="L2-OPERATOR-REQUEST",
        requested_at=manifest_event.occurred_at,
        correlation=CorrelationV1(correlation_id=manifest_event.correlation_id),
    )
    assert workflow_composition.control_run(resume).resulting_revision == 2
    cancel = resume.model_copy(
        update={"command_id": UUID(int=82), "action": "CANCEL", "expected_revision": 2}
    )
    assert workflow_composition.control_run(cancel).outcome == "ACCEPTED"
    current = workflow_composition.store.get_run(run.organization_id, run.run_id)
    terminal = replace(current, state="SUCCEEDED", revision=3)
    workflow_composition.store.runs[(run.organization_id, run.run_id)] = terminal
    step = next(iter(workflow_composition.store.steps.values()))
    workflow_composition.store.link_effect(run.organization_id, step.semantic_effect_key, "e" * 64)
    replay = resume.model_copy(
        update={"command_id": UUID(int=83), "action": "REPLAY", "expected_revision": 3}
    )
    outcome = workflow_composition.control_run(replay)
    assert outcome.outcome_run_id != run.run_id
    replay_steps = workflow_composition.store.list_steps(
        run.organization_id, outcome.outcome_run_id
    )
    assert any(item.state == "SUCCEEDED" for item in replay_steps)
