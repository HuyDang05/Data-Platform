from data_platform.layer2_processing.m04_cleaning_normalization.domain import map_enum, select_rule
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    InputKind,
    MappingPolicyV1,
    MappingRuleV1,
    UnknownFieldAction,
)


def policy() -> MappingPolicyV1:
    return MappingPolicyV1(
        policy_id="map",
        policy_version="1",
        policy_checksum="a" * 64,
        input_kind=InputKind.RAW_ENVELOPE_BATCH,
        rules=(
            MappingRuleV1(
                rule_id="status",
                rule_version="1",
                source_paths=("status",),
                canonical_path="customer.status",
                target_kind="ENUM",
                enum_map=(("A", "ACTIVE"),),
                transformation_reason="ENUM_MAP",
            ),
        ),
        unknown_field_action=UnknownFieldAction.OBSERVE_AND_REVIEW,
    )


def test_mapping_is_exact_and_unknowns_are_reviewable() -> None:
    decision = select_rule(policy(), "status")
    assert decision.rule is not None
    assert map_enum(decision.rule, "A") == ("ACTIVE", None)
    assert map_enum(decision.rule, "X") == (None, "UNMAPPED_ENUM")
    unknown = select_rule(policy(), "new_field")
    assert unknown.observation_code == "UNMAPPED_FIELD" and unknown.review_required


def test_explicit_ignore_policy_does_not_create_unknown_observations() -> None:
    ignored = policy().model_copy(update={"unknown_field_action": UnknownFieldAction.IGNORE})

    decision = select_rule(ignored, "new_field")

    assert decision.rule is None
    assert decision.observation_code is None
    assert decision.review_required is False
