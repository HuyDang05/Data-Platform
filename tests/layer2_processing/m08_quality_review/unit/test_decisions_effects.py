import pytest

from data_platform.layer2_processing.m08_quality_review.domain.decisions import (
    ReviewDecision,
    reuse_duplicate,
)
from data_platform.layer2_processing.m08_quality_review.domain.effects import (
    EffectState,
    OutcomeEffect,
    OwnerReceipt,
)
from data_platform.layer2_processing.m08_quality_review.domain.errors import (
    ConflictError,
    PublicationIntegrityError,
)

pytestmark = pytest.mark.unit


def test_decision_idempotency_patch_allowlist_and_actor_binding() -> None:
    decision = ReviewDecision(
        "d",
        "t",
        "EDIT",
        "FIX",
        "hash",
        "actor",
        ({"op": "replace", "path": "/label", "value": "x"},),
    )
    assert reuse_duplicate(decision, "hash") is decision
    with pytest.raises(ConflictError):
        reuse_duplicate(decision, "other")
    with pytest.raises(ValueError):
        ReviewDecision(
            "d2",
            "t",
            "EDIT",
            "FIX",
            "h",
            "actor",
            ({"op": "replace", "path": "/checksum", "value": "x"},),
        )


def test_owner_effect_is_separate_and_requires_exact_receipt_binding() -> None:
    effect = OutcomeEffect("out", "old", "binding")
    receipt = OwnerReceipt("out", "old", "new", "binding", "checksum", "APPLIED")
    assert effect.reconcile(receipt).state == EffectState.APPLIED
    with pytest.raises(PublicationIntegrityError):
        effect.reconcile(OwnerReceipt("other", "old", "new", "binding", "c", "APPLIED"))
