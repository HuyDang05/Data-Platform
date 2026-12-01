from datetime import UTC, datetime
from uuid import uuid4

import pytest
from pydantic import ValidationError

from data_platform.layer2_processing.m08_quality_review.public.v1 import (
    ExactRefV1,
    ReviewDecisionV1,
)

H = "a" * 64


def ref(name: str = "x") -> ExactRefV1:
    return ExactRefV1(id=name, version=1, checksum=H)


def test_edit_requires_patch_and_contract_is_strict() -> None:
    with pytest.raises(ValidationError):
        ReviewDecisionV1(
            decision_id=uuid4(),
            task_id=uuid4(),
            expected_task_version=1,
            expected_target_ref=ref(),
            expected_generation=0,
            lease_id=uuid4(),
            action="EDIT",
            reason_code="EDIT_VALUE",
            evidence_refs=(ref("e"),),
            requested_at=datetime.now(UTC),
            request_hash=H,
        )


def test_non_edit_rejects_patch() -> None:
    with pytest.raises(ValidationError):
        ReviewDecisionV1(
            decision_id=uuid4(),
            task_id=uuid4(),
            expected_task_version=1,
            expected_target_ref=ref(),
            expected_generation=0,
            lease_id=uuid4(),
            action="APPROVE",
            reason_code="APPROVE_VALUE",
            patch=({"op": "replace"},),
            requested_at=datetime.now(UTC),
            request_hash=H,
        )
