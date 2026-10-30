# ruff: noqa: ANN001

from dataclasses import replace
from datetime import timedelta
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
    replayed_effect = next(item for item in replay_steps if item.node_key == step.node_key)
    assert replayed_effect.semantic_effect_key == step.semantic_effect_key


def test_replay_finalizes_cancel_requested_run_before_creating_replay(
    workflow_composition, manifest_event
) -> None:
    receipt = workflow_composition.consume_manifest(manifest_event)
    run = workflow_composition.store.get_run(
        manifest_event.organization_id, receipt.processing_run_id
    )
    cancelling = replace(
        run,
        state="CANCEL_REQUESTED",
        revision=3,
        deadline_at=run.deadline_at - timedelta(days=1),
    )
    workflow_composition.store.runs[(run.organization_id, run.run_id)] = cancelling
    replay = WorkflowControlCommandV1(
        command_id=UUID(int=84),
        organization_id=run.organization_id,
        run_id=run.run_id,
        action="REPLAY",
        expected_revision=3,
        actor_id="operator",
        reason_code="L2-OPERATOR-REQUEST",
        requested_at=manifest_event.occurred_at,
        correlation=CorrelationV1(correlation_id=manifest_event.correlation_id),
    )

    outcome = workflow_composition.control_run(replay)

    original = workflow_composition.store.get_run(run.organization_id, run.run_id)
    replayed = workflow_composition.store.get_run(run.organization_id, outcome.outcome_run_id)
    assert original.state == "CANCELLED"
    assert original.revision == 4
    assert replayed.state == "PLANNED"
    assert replayed.revision == 1
    assert replayed.deadline_at > cancelling.deadline_at
    original_steps = workflow_composition.store.list_steps(run.organization_id, run.run_id)
    replay_steps = workflow_composition.store.list_steps(
        run.organization_id, outcome.outcome_run_id
    )
    assert replay_steps[0].semantic_effect_key != original_steps[0].semantic_effect_key
    with pytest.raises(ConflictError):
        workflow_composition.control_run(
            replay.model_copy(update={"command_id": UUID(int=85), "expected_revision": 2})
        )


def test_replay_supersedes_running_run_with_pending_dependents(
    workflow_composition, manifest_event
) -> None:
    receipt = workflow_composition.consume_manifest(manifest_event)
    run = workflow_composition.store.get_run(
        manifest_event.organization_id, receipt.processing_run_id
    )
    running = replace(run, state="RUNNING", revision=2)
    workflow_composition.store.runs[(run.organization_id, run.run_id)] = running
    replay = WorkflowControlCommandV1(
        command_id=UUID(int=86),
        organization_id=run.organization_id,
        run_id=run.run_id,
        action="REPLAY",
        expected_revision=2,
        actor_id="operator",
        reason_code="L2-OPERATOR-REQUEST",
        requested_at=manifest_event.occurred_at,
        correlation=CorrelationV1(correlation_id=manifest_event.correlation_id),
    )

    outcome = workflow_composition.control_run(replay)

    assert workflow_composition.store.get_run(run.organization_id, run.run_id).state == (
        "CANCELLED"
    )
    assert outcome.outcome_run_id != run.run_id
