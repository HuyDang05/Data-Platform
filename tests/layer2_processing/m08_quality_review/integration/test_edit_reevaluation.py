import pytest

from data_platform.layer2_processing.m08_quality_review.domain.effects import (
    EffectState,
    OutcomeEffect,
    OwnerReceipt,
)
from data_platform.layer2_processing.m08_quality_review.domain.wait_sets import WaitSet

pytestmark = pytest.mark.integration


def test_edit_successor_receipt_closes_owner_blocker_and_preserves_quality_barrier() -> None:
    effect = OutcomeEffect("out", "old", "binding").reconcile(
        OwnerReceipt("out", "old", "new", "binding", "checksum", "APPLIED")
    )
    wait = WaitSet("wait", 1, frozenset(), frozenset({"out"}), frozenset({"evaluation"}))
    ready = wait.close("OWNER", effect.outcome_id)
    assert effect.state == EffectState.APPLIED
    assert effect.receipt is not None and effect.receipt.result_id == "new"
    assert ready.reevaluation_ready
