from datetime import UTC, datetime
from uuid import uuid4

import pytest
from pydantic import ValidationError

from data_platform.layer2_processing.m01_processing_workflow.public.v2 import ExactRefV1
from data_platform.layer2_processing.m05_entity_resolution.public.v1.reader import (
    EntityResolutionBatchPageV1,
)
from data_platform.layer2_processing.m05_entity_resolution.public.v2 import (
    ApplyEntityReviewRequestV2,
    ExactEntityMemberRefV2,
)
from data_platform.layer2_processing.m08_quality_review.public.v1 import (
    ReviewOutcomeV1,
    ReviewRunBindingV1,
    ReviewTargetV1,
)

SHA = "c" * 64


def _outcome(owner: str = "L2-M05") -> ReviewOutcomeV1:
    return ReviewOutcomeV1(
        organization_id="org-1",
        outcome_id="outcome-1",
        requirement_id="requirement-1",
        target=ReviewTargetV1(
            organization_id="org-1",
            owner=owner,
            kind="ENTITY_SNAPSHOT",
            object_id="entity-1",
            version=1,
            checksum=SHA,
        ),
        binding=ReviewRunBindingV1(
            run_id=uuid4(),
            step_id=uuid4(),
            generation=0,
            input_root=SHA,
            fencing_token=1,
        ),
        action="ACCEPT",
        reviewer_ref="reviewer:1",
        decided_at=datetime.now(UTC),
        outcome_checksum=SHA,
    )


@pytest.mark.contract
def test_member_requires_exact_m04_reference() -> None:
    with pytest.raises(ValidationError):
        ExactEntityMemberRefV2(
            organization_id="org-1",
            logical_member_id=SHA,
            member_version_id=SHA,
            entity_type="PERSON",
            normalized_output=ExactRefV1(
                owner="L2-M05",
                kind="OUTPUT",
                organization_id="org-1",
                object_id="output-1",
                version=1,
                schema_name="normalization.output",
                schema_version="2.0",
                checksum=SHA,
            ),
            evidence_root=SHA,
            member_checksum=SHA,
        )


@pytest.mark.contract
def test_m05_applies_only_exact_m05_review_outcomes() -> None:
    request = ApplyEntityReviewRequestV2(
        organization_id="org-1", outcome=_outcome(), expected_entity_root=SHA
    )
    assert request.outcome.target.owner == "L2-M05"
    with pytest.raises(ValidationError):
        ApplyEntityReviewRequestV2(
            organization_id="org-1",
            outcome=_outcome("L2-M06"),
            expected_entity_root=SHA,
        )


@pytest.mark.contract
def test_v1_page_shape_remains_unchanged() -> None:
    fields = EntityResolutionBatchPageV1.model_fields
    assert fields["schema_version"].default == "1.0"
    assert "members" not in fields
    assert "review_requirements" not in fields
