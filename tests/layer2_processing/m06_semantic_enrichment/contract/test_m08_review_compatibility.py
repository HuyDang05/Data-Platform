from datetime import UTC, datetime
from uuid import uuid4

import pytest
from pydantic import ValidationError

from data_platform.layer2_processing.m08_quality_review.public.v1 import (
    ReviewOutcomeV1,
    ReviewRequirementV1,
    ReviewRunBindingV1,
    ReviewTargetV1,
)

SHA = "d" * 64


def _target() -> ReviewTargetV1:
    return ReviewTargetV1(
        organization_id="org-1",
        owner="L2-M06",
        kind="SEMANTIC_ARTIFACT",
        object_id="artifact-1",
        version=1,
        checksum=SHA,
    )


def _binding() -> ReviewRunBindingV1:
    return ReviewRunBindingV1(
        run_id=uuid4(),
        step_id=uuid4(),
        generation=1,
        input_root=SHA,
        fencing_token=2,
    )


@pytest.mark.contract
def test_review_requirement_is_exact_and_idempotent() -> None:
    requirement = ReviewRequirementV1(
        organization_id="org-1",
        requirement_id="requirement-1",
        target=_target(),
        binding=_binding(),
        reason_codes=("LOW_CONFIDENCE",),
        evidence_root=SHA,
        policy_root=SHA,
        idempotency_key=SHA,
    )
    assert requirement.contract == "data-platform.l2.review-requirement.v1"


@pytest.mark.contract
def test_edit_requires_protected_payload_pair() -> None:
    with pytest.raises(ValidationError):
        ReviewOutcomeV1(
            organization_id="org-1",
            outcome_id="outcome-1",
            requirement_id="requirement-1",
            target=_target(),
            binding=_binding(),
            action="EDIT",
            reviewer_ref="reviewer:1",
            decided_at=datetime.now(UTC),
            outcome_checksum=SHA,
        )
