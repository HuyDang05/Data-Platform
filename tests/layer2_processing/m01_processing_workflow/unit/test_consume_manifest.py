# ruff: noqa: ANN001

from uuid import UUID

import pytest

from data_platform.layer2_processing.m01_processing_workflow.domain import QuarantineError


def test_manifest_redelivery_creates_one_original_run(workflow_composition, manifest_event) -> None:
    first = workflow_composition.consume_manifest(manifest_event)
    for _ in range(99):
        duplicate = workflow_composition.consume_manifest(manifest_event)
        assert duplicate.outcome == "DUPLICATE"
        assert duplicate.processing_run_id == first.processing_run_id
    assert len(workflow_composition.store.runs) == 1
    inbox = workflow_composition.store.get_inbox(
        manifest_event.organization_id, manifest_event.event_id
    )
    assert inbox.delivery_count == 100
    different_delivery = manifest_event.model_copy(update={"event_id": UUID(int=999)})
    assert workflow_composition.consume_manifest(different_delivery).outcome == "DUPLICATE"
    assert len(workflow_composition.store.runs) == 1


def test_event_identity_collision_is_quarantined(workflow_composition, manifest_event) -> None:
    workflow_composition.consume_manifest(manifest_event)
    changed = manifest_event.model_copy(update={"aggregate_version": 99})
    with pytest.raises(QuarantineError, match="EVENT-ID-CONFLICT"):
        workflow_composition.consume_manifest(changed)


def test_invalid_intake_persists_quarantine(workflow_composition, manifest_event) -> None:
    invalid = manifest_event.model_copy(update={"organization_id": "wrong"})
    receipt = workflow_composition.consume_manifest(invalid)
    assert receipt.outcome == "QUARANTINED"
    assert receipt.processing_run_id is None
    assert workflow_composition.store.runs == {}
