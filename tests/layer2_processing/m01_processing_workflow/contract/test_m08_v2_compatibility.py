from data_platform.layer2_processing.m01_processing_workflow.public.v2 import (
    InputRole,
    M08FinalCompletionV2,
)


def test_m08_roles_and_completion_are_versioned() -> None:
    assert InputRole.QUALITY_RULE_BUNDLE.value == "QUALITY_RULE_BUNDLE"
    assert M08FinalCompletionV2.model_fields["schema_version"].default == "2.0"
