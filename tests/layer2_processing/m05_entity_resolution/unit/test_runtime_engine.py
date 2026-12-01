from datetime import UTC, datetime
from uuid import UUID

from data_platform.layer2_processing.contracts.v1.references import ImmutableArtifactReferenceV1
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    Completeness,
    FieldState,
    InputKind,
    NormalizationInputBindingV1,
    NormalizedFieldV1,
    NormalizedRecordV1,
    NormalizedValueV1,
    PolicyBindingV1,
    RawEvidenceReferenceV1,
    ValueKind,
)
from data_platform.layer2_processing.m05_entity_resolution.composition import (
    build_entity_resolution_runtime,
)
from data_platform.layer2_processing.m05_entity_resolution.domain import digest
from data_platform.layer2_processing.m05_entity_resolution.infrastructure import (
    InMemoryPolicyCatalog,
    seed_development_resolution_catalog,
)
from data_platform.layer2_processing.m05_entity_resolution.public.v1 import (
    CandidateKind,
    DecisionZone,
    EntitySchemaAssignmentV1,
    EntityType,
    FixtureRole,
    GoldFixtureVersionV1,
    RelationRuleV1,
    RelationType,
    ResolutionFieldBindingV1,
    ResolutionFieldRole,
    ResolutionPolicyRecordV1,
    ResolutionPolicyState,
    SegmentPromotionGateV1,
    SegmentPromotionV1,
)


def _record(index: int, *, version: int = 1, customer_code: str = "C-100") -> NormalizedRecordV1:
    artifact = ImmutableArtifactReferenceV1(
        artifact_id=UUID(int=1),
        artifact_kind="RAW_ENVELOPE_BATCH",
        artifact_version=1,
        checksum_sha256="a" * 64,
    )
    binding = NormalizationInputBindingV1(
        organization_id="org-wave3",
        input_kind=InputKind.RAW_ENVELOPE_BATCH,
        artifact=artifact,
        source={
            "source_id": UUID(int=index + 10),
            "config_version_id": UUID(int=3),
            "manifest_id": UUID(int=4),
            "manifest_version": 1,
            "reference_id": UUID(int=5),
            "asset_id": f"asset-{index}",
        },
        upstream_batch_checksum="a" * 64,
        input_binding_digest=f"{index + 1:x}" * 64,
    )
    policy = PolicyBindingV1(
        normalization_policy_id="development-normalization",
        normalization_policy_version="1.0",
        normalization_policy_checksum="c" * 64,
        mapping_policy_id="development-raw_envelope_batch-mapping",
        mapping_policy_version="1.0",
        mapping_policy_checksum="d" * 64,
        binding_digest="e" * 64,
    )
    fields = []
    for offset, (path, value) in enumerate(
        (
            ("/customer_code", customer_code),
            ("/email", "safe@example.test"),
            ("/phone", "+84123456789"),
        )
    ):
        evidence = RawEvidenceReferenceV1(
            upstream_artifact=artifact,
            source_identity=f"source-{index}",
            source_path=path,
            raw_value_checksum=f"{offset + 4:x}" * 64,
        )
        fields.append(
            NormalizedFieldV1(
                field_id=f"{offset + 7:x}" * 64,
                canonical_path=path,
                state=FieldState.VALID,
                value=NormalizedValueV1(kind=ValueKind.TEXT, value=value),
                evidence=(evidence,),
                mapping_rule_id=path.strip("/"),
                transformation_reason="TEST_FIXTURE",
                field_checksum=f"{offset + 10:x}" * 64,
            )
        )
    return NormalizedRecordV1(
        organization_id="org-wave3",
        run_id=UUID(int=20 + index),
        step_run_id=UUID(int=30 + index),
        output_id=f"{index + 1:x}" * 64,
        output_version=version,
        input_binding=binding,
        policy_binding=policy,
        completeness=Completeness.COMPLETE,
        fields=tuple(fields),
        lineage_root="4" * 64,
        observation_root="5" * 64,
        created_at=datetime(2026, 11, 3, tzinfo=UTC),
        output_checksum=f"{index + version + 5:x}" * 64,
        source_record_id=f"{index + 8:x}" * 64,
    )


def test_runtime_creates_bounded_candidate_review_and_idempotent_members() -> None:
    runtime = build_entity_resolution_runtime(organization_id="org-wave3")
    outputs = (_record(1), _record(2))

    first = runtime.engine.execute(outputs, "f" * 64)
    replay = runtime.engine.execute(outputs, "f" * 64)

    assert len(first.members) == 2
    assert tuple(item.member_version_id for item in replay.members) == tuple(
        item.member_version_id for item in first.members
    )
    assert len(first.candidates) == len(replay.candidates) == 1
    assert first.decisions[0].decision_zone == DecisionZone.NEEDS_REVIEW
    assert first.review_requirements[0].candidate_checksum == first.candidates[0].candidate_checksum
    assert len(first.snapshots) == 2
    assert all(item.attributes for item in first.snapshots)
    assert all(item.evidence_root != "0" * 64 for item in first.decisions[0].conflicts)


def test_runtime_correction_creates_new_member_and_transition() -> None:
    runtime = build_entity_resolution_runtime(organization_id="org-wave3")
    original = _record(1)
    original_result = runtime.engine.execute((original,), "a" * 64)

    correction = _record(1, version=2, customer_code="C-101")
    result = runtime.engine.execute((correction,), "b" * 64)

    assert result.members[0].predecessor_member_version_id is not None
    assert result.members[0].member_version_id != original.output_id
    assert result.transitions[0].transition_kind == "CORRECTION"
    assert result.snapshots[0].entity_id == original_result.snapshots[0].entity_id
    assert result.snapshots[0].snapshot_version == 2
    assert result.snapshots[0].predecessor_snapshot_id == original_result.snapshots[0].snapshot_id
    assert (
        original_result.members[0].member_version_id not in result.snapshots[0].member_version_ids
    )


def test_typed_relation_candidate_uses_persistent_blocks_across_pages() -> None:
    catalog = InMemoryPolicyCatalog()
    seed_development_resolution_catalog(catalog, "org-wave3")
    _, base_policy = next(iter(catalog.policies.values()))
    policy_data = base_policy.model_dump(mode="python", exclude={"policy_checksum"})
    policy_data.update(policy_id="relation-review-policy", policy_version="1.0")
    policy_checksum = digest("relation-review-policy", policy_data)
    policy = base_policy.model_validate({**policy_data, "policy_checksum": policy_checksum})
    record = ResolutionPolicyRecordV1(
        identity=digest("relation-review-policy-record", policy_checksum),
        policy_id=policy.policy_id,
        policy_version=policy.policy_version,
        policy_checksum=policy_checksum,
        state=ResolutionPolicyState.REVIEW_ONLY,
        allowed_candidate_kinds=(CandidateKind.SAME_ENTITY, CandidateKind.TYPED_RELATION),
    )
    catalog.register_policy("org-wave3", record, policy)
    relation_rule = RelationRuleV1(
        relation_type=RelationType.PLACED,
        source_type=EntityType.CUSTOMER,
        target_type=EntityType.ORDER,
        source_role=ResolutionFieldRole.CUSTOMER_REFERENCE,
        target_role=ResolutionFieldRole.CUSTOMER_REFERENCE,
        review_required=True,
    )
    field = ResolutionFieldBindingV1(
        role=ResolutionFieldRole.CUSTOMER_REFERENCE,
        canonical_path="/customer_code",
        feature_code="EXACT_CUSTOMER_REFERENCE",
        block_code="CUSTOMER_REFERENCE",
        weight_bp=10_000,
        minimum_evidence=True,
    )
    for mapping_id, entity_type in (
        ("relation-customer-mapping", EntityType.CUSTOMER),
        ("relation-order-mapping", EntityType.ORDER),
    ):
        material = [mapping_id, entity_type, policy_checksum]
        catalog.register_schema_assignment(
            "org-wave3",
            EntitySchemaAssignmentV1(
                assignment_id=digest("relation-assignment-id", material),
                canonical_schema_id=f"relation-{entity_type.value.lower()}",
                canonical_schema_version="1.0",
                mapping_policy_id=mapping_id,
                mapping_policy_version="1.0",
                resolution_policy_id=policy.policy_id,
                resolution_policy_version=policy.policy_version,
                input_kind="RAW_ENVELOPE_BATCH",
                entity_type=entity_type,
                segment_id=f"relation-{entity_type.value.lower()}",
                field_bindings=(field,),
                relation_rules=(relation_rule,),
                assignment_checksum=digest("relation-assignment", material),
            ),
        )
    runtime = build_entity_resolution_runtime(environment="test", policy_catalog=catalog)
    customer_base = _record(1)
    customer = customer_base.model_copy(
        update={
            "policy_binding": customer_base.policy_binding.model_copy(
                update={"mapping_policy_id": "relation-customer-mapping"}
            )
        }
    )
    order_base = _record(2)
    order = order_base.model_copy(
        update={
            "policy_binding": order_base.policy_binding.model_copy(
                update={"mapping_policy_id": "relation-order-mapping"}
            )
        }
    )

    first_page = runtime.engine.execute((customer,), "1" * 64)
    second_page = runtime.engine.execute((order,), "2" * 64)

    assert first_page.candidates == ()
    relation_candidates = [
        item
        for item in second_page.candidates
        if item.candidate_kind == CandidateKind.TYPED_RELATION
    ]
    assert len(relation_candidates) == 1
    assert relation_candidates[0].relation_type == RelationType.PLACED
    assert second_page.decisions[-1].decision_zone == DecisionZone.NEEDS_REVIEW
    assert second_page.review_requirements[-1].reason_codes == ("TYPED_RELATION_REVIEW_REQUIRED",)
    assert second_page.relations == ()


def test_auto_link_requires_persisted_evaluation_and_segment_promotion() -> None:
    seed = InMemoryPolicyCatalog()
    seed_development_resolution_catalog(seed, "org-wave3")
    _, base_policy = next(iter(seed.policies.values()))
    base_assignment = next(iter(seed.schema_assignments.values()))
    catalog = InMemoryPolicyCatalog()
    policy_data = base_policy.model_dump(mode="python", exclude={"policy_checksum"})
    policy_data.update(
        policy_id="promoted-customer-policy",
        policy_version="1.0",
        auto_link_enabled=True,
        promotion_gates=(
            SegmentPromotionGateV1(
                segment_id=base_assignment.segment_id,
                entity_type=base_assignment.entity_type,
                minimum_positive_pairs=1,
                minimum_negative_pairs=1,
                minimum_precision_bp=9000,
                minimum_precision_lower_bound_bp=9000,
                minimum_candidate_recall_bp=9000,
                minimum_auto_or_review_recall_bp=9000,
                maximum_false_merge_bp=100,
                maximum_false_split_bp=100,
            ),
        ),
    )
    policy_checksum = digest("test-promoted-policy", policy_data)
    promoted_policy = base_policy.model_validate(
        {**policy_data, "policy_checksum": policy_checksum}
    )
    record = ResolutionPolicyRecordV1(
        identity=digest("test-promoted-record", policy_checksum),
        policy_id=promoted_policy.policy_id,
        policy_version=promoted_policy.policy_version,
        policy_checksum=policy_checksum,
        state=ResolutionPolicyState.REVIEW_ONLY,
        minimum_evidence_roles=(base_assignment.field_bindings[0].role,),
    )
    catalog.register_policy("org-wave3", record, promoted_policy)
    assignment_data = base_assignment.model_dump(
        mode="python", exclude={"assignment_id", "assignment_checksum"}
    )
    assignment_data.update(
        resolution_policy_id=promoted_policy.policy_id,
        resolution_policy_version=promoted_policy.policy_version,
    )
    assignment_id = digest("test-promoted-assignment", assignment_data)
    catalog.register_schema_assignment(
        "org-wave3",
        base_assignment.model_validate(
            {
                **assignment_data,
                "assignment_id": assignment_id,
                "assignment_checksum": digest("test-promoted-assignment-checksum", assignment_data),
            }
        ),
    )
    evaluation_checksum = "9" * 64
    catalog.record_evaluation(
        "org-wave3",
        evaluation_checksum,
        {
            "evaluation_checksum": evaluation_checksum,
            "sample_sufficient": True,
            "promotion_decision": "PROMOTE_AUTO_LINK",
        },
    )
    catalog.promote(
        "org-wave3",
        SegmentPromotionV1(
            promotion_id="8" * 64,
            segment_id=base_assignment.segment_id,
            policy_checksum=policy_checksum,
            evaluation_checksum=evaluation_checksum,
            state="PROMOTED",
            operator_id="operator-test",
            promotion_checksum="7" * 64,
        ),
    )
    assert any(
        item[0].state == ResolutionPolicyState.AUTO_LINK_PROMOTED
        for item in catalog.policies.values()
    )
    runtime = build_entity_resolution_runtime(environment="test", policy_catalog=catalog)

    result = runtime.engine.execute((_record(1), _record(2)), "f" * 64)

    assert result.decisions[0].decision_zone == DecisionZone.AUTO_LINK
    assert len(result.snapshots) == 1
    assert len(result.snapshots[0].member_version_ids) == 2

    correction = runtime.engine.execute((_record(1, version=2, customer_code="C-999"),), "6" * 64)
    assert correction.transitions[0].transition_kind == "SPLIT"
    assert correction.transitions[0].state == "PROPOSED"


def test_gold_evaluation_is_persisted_and_defaults_to_review_only() -> None:
    catalog = InMemoryPolicyCatalog()
    seed_development_resolution_catalog(catalog, "org-wave3")
    _, policy = next(iter(catalog.policies.values()))
    calibration_labels = {"clusters": ["calibration-customer"], "pairs": []}
    held_out_labels = {"clusters": ["held-out-customer"], "pairs": []}
    calibration_checksum = digest("gold-fixture-labels", calibration_labels)
    held_out_checksum = digest("gold-fixture-labels", held_out_labels)
    catalog.register_gold_fixture(
        "org-wave3",
        GoldFixtureVersionV1(
            fixture_id="calibration-customers",
            fixture_version="1.0",
            fixture_checksum=calibration_checksum,
            role=FixtureRole.CALIBRATION,
            entity_cluster_ids=("calibration-customer",),
            positive_pair_count=0,
            negative_pair_count=0,
        ),
        calibration_labels,
    )
    catalog.register_gold_fixture(
        "org-wave3",
        GoldFixtureVersionV1(
            fixture_id="held-out-customers",
            fixture_version="1.0",
            fixture_checksum=held_out_checksum,
            role=FixtureRole.HELD_OUT,
            entity_cluster_ids=("held-out-customer",),
            positive_pair_count=1,
            negative_pair_count=1,
        ),
        held_out_labels,
    )

    evaluation = catalog.evaluate_policy(
        "org-wave3",
        {
            "policy_checksum": policy.policy_checksum,
            "segment_id": "development-customer",
            "calibration_fixture_checksum": calibration_checksum,
            "held_out_fixture_checksum": held_out_checksum,
            "calibration_cluster_ids": ["calibration-customer"],
            "held_out_cluster_ids": ["held-out-customer"],
            "positive_pairs": [["member-a", "member-b"]],
            "negative_pairs": [["member-a", "member-c"]],
            "predicted_links": [["member-a", "member-b"]],
            "candidates": [["member-a", "member-b"]],
        },
    )

    assert evaluation.promotion_decision == "REVIEW_ONLY"
    assert not evaluation.sample_sufficient
    assert ("org-wave3", evaluation.evaluation_checksum) in catalog.evaluations
