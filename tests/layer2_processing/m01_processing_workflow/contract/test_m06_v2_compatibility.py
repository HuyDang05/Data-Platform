from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from pydantic import ValidationError

from data_platform.layer2_processing.m01_processing_workflow.public.v1.common import (
    CorrelationV1,
    WorkflowContextV1,
)
from data_platform.layer2_processing.m01_processing_workflow.public.v1.steps import (
    ProcessingStepCommandV1,
)
from data_platform.layer2_processing.m01_processing_workflow.public.v2 import (
    ExactRefV1,
    InputRole,
    ModuleInputBundleV1,
    ProcessingStepCommandV2,
    RoleBoundRefV1,
)

SHA = "a" * 64


def _bundle() -> ModuleInputBundleV1:
    organization_id = "org-1"
    return ModuleInputBundleV1(
        organization_id=organization_id,
        run_id=uuid4(),
        step_id=uuid4(),
        snapshot_id=uuid4(),
        generation=2,
        inputs=(
            RoleBoundRefV1(
                role=InputRole.NORMALIZATION_BATCH,
                reference=ExactRefV1(
                    owner="L2-M04",
                    kind="NORMALIZATION_BATCH",
                    organization_id=organization_id,
                    object_id="batch-1",
                    version=1,
                    schema_name="normalization.batch",
                    schema_version="2.0",
                    checksum=SHA,
                ),
            ),
        ),
        input_root=SHA,
    )


@pytest.mark.contract
def test_v2_command_binds_generation_roles_and_fence() -> None:
    bundle = _bundle()
    context = WorkflowContextV1(
        organization_id=bundle.organization_id,
        run_id=bundle.run_id,
        step_run_id=bundle.step_id,
        snapshot_id=bundle.snapshot_id,
        snapshot_checksum=SHA,
        policy_id="policy",
        policy_version="1",
        deadline_at=datetime.now(UTC) + timedelta(minutes=5),
        correlation=CorrelationV1(correlation_id=uuid4()),
    )
    command = ProcessingStepCommandV2(
        command_id=uuid4(),
        target_module="L2-M06",
        operation="EXTRACT_SEMANTICS",
        context=context,
        attempt=1,
        max_attempts=3,
        lease_expires_at=datetime.now(UTC) + timedelta(minutes=1),
        idempotency_key=SHA,
        semantic_effect_key=SHA,
        input_bundle=bundle,
    )
    assert command.input_bundle.generation == 2
    assert command.input_bundle.require(InputRole.NORMALIZATION_BATCH).owner == "L2-M04"


@pytest.mark.contract
def test_v2_rejects_duplicate_roles_and_cross_tenant_refs() -> None:
    bundle = _bundle()
    duplicate = bundle.inputs[0]
    with pytest.raises(ValidationError):
        ModuleInputBundleV1.model_validate(
            {**bundle.model_dump(), "inputs": [duplicate.model_dump(), duplicate.model_dump()]}
        )
    cross_tenant = duplicate.model_copy(
        update={
            "reference": duplicate.reference.model_copy(update={"organization_id": "other-org"})
        }
    )
    with pytest.raises(ValidationError):
        ModuleInputBundleV1.model_validate(
            {**bundle.model_dump(), "inputs": [cross_tenant.model_dump()]}
        )


@pytest.mark.contract
def test_v1_command_shape_is_not_reinterpreted() -> None:
    fields = ProcessingStepCommandV1.model_fields
    assert fields["schema_version"].default == "1.0"
    assert "input_artifacts" in fields
    assert "input_bundle" not in fields
    assert "generation" not in fields
