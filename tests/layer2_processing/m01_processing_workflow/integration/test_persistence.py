# ruff: noqa: ANN001

from dataclasses import replace

import pytest

from data_platform.layer2_processing.m01_processing_workflow.domain import ConflictError


def test_store_is_tenant_scoped_and_compare_and_set(workflow_composition, manifest_event) -> None:
    receipt = workflow_composition.consume_manifest(manifest_event)
    run = workflow_composition.store.get_run(
        manifest_event.organization_id, receipt.processing_run_id
    )
    assert workflow_composition.store.get_run("other-org", run.run_id) is None
    with pytest.raises(ConflictError):
        workflow_composition.store.save_run(
            replace(run, state="RUNNING", revision=2), expected_revision=9
        )
