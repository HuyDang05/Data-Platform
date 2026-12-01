# ruff: noqa: ANN001

from datetime import timedelta

import pytest

from data_platform.layer2_processing.m01_processing_workflow.composition import (
    ProcessingWorkflowGate,
    build_processing_workflow_composition,
)
from data_platform.layer2_processing.m01_processing_workflow.workers import (
    processing_workflow_registration,
)
from data_platform.layer2_processing.m01_processing_workflow.workers.tasks import (
    consume_manifest_task,
)
from data_platform.layer2_processing.wiring.composition import (
    Layer2CapabilityGate,
    build_layer2_foundation_composition,
)


def test_module_composition_requires_explicit_checkpoint_approval() -> None:
    with pytest.raises(ValueError, match="CP-L2-01"):
        build_processing_workflow_composition(ProcessingWorkflowGate(True, True, False))


def test_default_lease_covers_work_waiting_in_a_serial_worker_queue() -> None:
    composition = build_processing_workflow_composition(ProcessingWorkflowGate(True, True, True))

    # Queued commands are only presumed lost after the broker redelivery window;
    # the 15-minute execution lease starts when a worker reports RUNNING.
    assert composition.dispatch_ready_steps._lease_interval == timedelta(hours=4)


def test_layer2_composition_remains_not_globally_mounted() -> None:
    composition = build_layer2_foundation_composition(
        Layer2CapabilityGate(
            True,
            "checkpoint",
            enable_processing_workflow=True,
            processing_workflow_checkpoint_approved=True,
        )
    )
    assert composition.processing_workflow is not None
    assert composition.business_runtime_mounted is False


def test_worker_registration_is_inert_without_both_gates() -> None:
    assert not processing_workflow_registration(
        checkpoint_approved=False, runtime_enabled=True
    ).enabled


def test_worker_entrypoint_delegates_to_application(workflow_composition, manifest_event) -> None:
    receipt = consume_manifest_task(
        workflow_composition, manifest_event.model_dump_json().encode("utf-8")
    )
    assert receipt.outcome == "ACCEPTED"
    assert processing_workflow_registration(checkpoint_approved=True, runtime_enabled=True).enabled
