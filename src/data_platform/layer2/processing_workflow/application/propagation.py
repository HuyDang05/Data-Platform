"""Deterministic dependency-failure propagation and run terminalization."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from data_platform.layer2.processing_workflow.domain import (
    TERMINAL_RUN_STATES,
    TERMINAL_STEP_STATES,
    ProcessingRun,
    StepRun,
    WorkflowSnapshot,
)

_BLOCK_REASONS = {
    "FAILED": "L2-M01-UPSTREAM-FAILED",
    "QUARANTINED": "L2-M01-UPSTREAM-QUARANTINED",
    "CANCELLED": "L2-M01-UPSTREAM-CANCELLED",
    "SKIPPED": "L2-M01-UPSTREAM-SKIPPED",
    "BLOCKED": "L2-M01-DEPENDENCY-UNSATISFIABLE",
}


def propagate_dependency_failures(
    store: Any,
    organization_id: str,
    snapshot: WorkflowSnapshot,
    steps: dict[str, StepRun],
) -> dict[str, StepRun]:
    predecessors = {
        node.node_key: tuple(
            edge.predecessor for edge in snapshot.edges if edge.successor == node.node_key
        )
        for node in snapshot.nodes
    }
    progress = True
    while progress:
        progress = False
        for node_key in sorted(predecessors):
            step = steps[node_key]
            if step.state in TERMINAL_STEP_STATES:
                continue
            blocker = next(
                (
                    steps[key]
                    for key in predecessors[node_key]
                    if steps[key].state in _BLOCK_REASONS
                ),
                None,
            )
            if blocker is None:
                continue
            changed = step.transition("BLOCKED", expected_revision=step.revision)
            changed = replace(
                changed,
                terminal_reason_code=_BLOCK_REASONS[blocker.state],
                blocked_by_step_run_id=blocker.step_run_id,
                lease_owner=None,
                lease_expires_at=None,
            )
            store.save_step(organization_id, changed, expected_revision=step.revision)
            steps[node_key] = changed
            progress = True
    return steps


def terminalize_run_if_complete(
    store: Any,
    run: ProcessingRun,
    steps: tuple[StepRun, ...],
    snapshot: WorkflowSnapshot | None = None,
) -> ProcessingRun:
    if run.state in TERMINAL_RUN_STATES or not steps:
        return run
    if not all(step.state in TERMINAL_STEP_STATES for step in steps):
        return run
    if snapshot is not None and snapshot.completion_mode == "FINAL_PUBLISH":
        quality_keys = {node.node_key for node in snapshot.nodes if node.target_module == "L2-M08"}
        quality_steps = tuple(step for step in steps if step.node_key in quality_keys)
        has_final_manifest = any(
            artifact.artifact_kind == "FINAL_MANIFEST"
            for step in quality_steps
            for artifact in step.output_artifacts
        )
        if not quality_steps or not all(step.state == "SUCCEEDED" for step in quality_steps):
            return run
        if not has_final_manifest:
            return run
    hard_failure = any(step.state in {"FAILED", "CANCELLED"} for step in steps)
    has_quarantine = any(step.state == "QUARANTINED" for step in steps)
    active_keys = (
        {
            node.node_key
            for node in snapshot.nodes
            if node.activation_mode != "DISABLED"
        }
        if snapshot is not None
        else set()
    )
    predecessor_keys = (
        {
            edge.predecessor
            for edge in snapshot.edges
            if edge.predecessor in active_keys and edge.successor in active_keys
        }
        if snapshot is not None
        else set()
    )
    leaf_keys = active_keys - predecessor_keys
    has_successful_leaf = any(
        step.node_key in leaf_keys and step.state == "SUCCEEDED" for step in steps
    )
    if run.state == "CANCEL_REQUESTED":
        target = "CANCELLED"
    elif hard_failure:
        target = "FAILED"
    elif has_quarantine:
        # Content-local exceptions must not fail successfully completed asset
        # branches in the same manifest. If no branch reached its enabled
        # leaf, quarantine the whole run instead.
        target = "SUCCEEDED" if has_successful_leaf else "QUARANTINED"
    elif any(step.state == "BLOCKED" for step in steps):
        target = "FAILED"
    else:
        target = "SUCCEEDED"
    completed = run.transition(target, expected_revision=run.revision)
    store.save_run(completed, expected_revision=run.revision)
    return completed


__all__ = ["propagate_dependency_failures", "terminalize_run_if_complete"]
