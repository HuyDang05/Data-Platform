# ruff: noqa: ANN001

import pytest

from data_platform.layer2.processing_workflow.application.authorization import (
    require_organization,
)
from data_platform.layer2.processing_workflow.domain import WorkflowError


def test_foreign_tenant_cannot_read_run(workflow_composition, manifest_event) -> None:
    receipt = workflow_composition.consume_manifest(manifest_event)
    assert workflow_composition.store.get_run("foreign", receipt.processing_run_id) is None
    assert workflow_composition.read_runs("foreign").items == ()


def test_authorization_error_does_not_disclose_foreign_tenant() -> None:
    require_organization("org", "org")
    with pytest.raises(WorkflowError, match="NOT-FOUND"):
        require_organization("org", "foreign")
