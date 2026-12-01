from uuid import UUID

import pytest
from pydantic import ValidationError

from data_platform.layer2_processing.m05_entity_resolution.public.v1 import (
    CandidateKind,
    CanonicalEntitySnapshotV1,
    ConflictAssessmentV1,
    ConflictSeverity,
    DecisionZone,
    EntityCandidateV1,
    EntityLinkDecisionV1,
    EntityMemberVersionV1,
    EntityResolutionBatchReferenceV1,
    EntityResolutionPolicyV1,
    EntityType,
)


def test_policy_member_candidate_and_terminal_reference_invariants() -> None:
    policy = EntityResolutionPolicyV1(
        policy_id="baseline",
        policy_version="1",
        policy_checksum="a" * 64,
        blocking_version="1",
        feature_version="1",
        conflict_version="1",
        threshold_version="1",
        survivorship_version="1",
    )
    assert policy.auto_link_enabled is False
    member = EntityMemberVersionV1(
        organization_id="org-a",
        member_version_id="b" * 64,
        entity_type=EntityType.DOCUMENT_MENTION,
        normalized_output_id="c" * 64,
        normalized_output_version=1,
        normalized_output_checksum="d" * 64,
        document_element_id="element-1",
        citation_locator_id="citation-1",
        evidence_root="e" * 64,
        member_checksum="f" * 64,
    )
    assert member.citation_locator_id == "citation-1"
    candidate = EntityCandidateV1(
        organization_id="org-a",
        candidate_id="1" * 64,
        candidate_version=1,
        candidate_kind=CandidateKind.SAME_ENTITY,
        left_member_version_id="2" * 64,
        right_member_version_id="3" * 64,
        admitted_by=(
            {
                "block_code": "EXACT_EMAIL",
                "block_version": "1",
                "priority": 1,
                "evidence_root": "4" * 64,
            },
        ),
        policy_checksum="a" * 64,
        work_manifest_root="5" * 64,
        candidate_checksum="6" * 64,
    )
    assert candidate.left_member_version_id < candidate.right_member_version_id
    reference = EntityResolutionBatchReferenceV1(
        organization_id="org-a",
        batch_id=UUID(int=1),
        decision_count=1,
        entity_snapshot_count=1,
        relation_count=0,
        root_checksum="7" * 64,
        terminal_checkpoint_id=UUID(int=2),
    )
    assert reference.decision_count == 1


def test_fatal_conflict_and_duplicate_members_fail_closed() -> None:
    base = dict(
        organization_id="org-a",
        decision_id="1" * 64,
        candidate_id="2" * 64,
        candidate_version=1,
        feature_vector_checksum="3" * 64,
        conflicts=(
            ConflictAssessmentV1(
                conflict_code="HARD_ID_CONFLICT",
                severity=ConflictSeverity.FATAL,
                rule_version="1",
                evidence_root="4" * 64,
            ),
        ),
        pre_conflict_score_bp=9999,
        auto_link_threshold_bp=9000,
        review_threshold_bp=7000,
        minimum_evidence_satisfied=True,
        policy_checksum="5" * 64,
        evidence_root="6" * 64,
        decision_checksum="7" * 64,
    )
    with pytest.raises(ValidationError):
        EntityLinkDecisionV1(**base, decision_zone=DecisionZone.AUTO_LINK)
    with pytest.raises(ValidationError):
        CanonicalEntitySnapshotV1(
            organization_id="org-a",
            entity_id="entity-1",
            entity_type=EntityType.CUSTOMER,
            snapshot_id="8" * 64,
            snapshot_version=1,
            member_version_ids=("9" * 64, "9" * 64),
            policy_checksum="a" * 64,
            snapshot_checksum="b" * 64,
        )
