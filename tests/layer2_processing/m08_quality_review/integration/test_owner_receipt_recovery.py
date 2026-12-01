import pytest

from data_platform.layer2_processing.m08_quality_review.domain.effects import (
    EffectState,
    OutcomeEffect,
    OwnerReceipt,
)

pytestmark = pytest.mark.integration


def test_lost_owner_receipt_query_reconciles_once_and_duplicate_is_stable() -> None:
    pending = OutcomeEffect("out", "old", "binding")
    receipt = OwnerReceipt("out", "old", "new", "binding", "checksum", "DUPLICATE_REUSED")
    first = pending.reconcile(receipt)
    second = first.reconcile(receipt)
    assert first.state == second.state == EffectState.APPLIED
    assert first.receipt == second.receipt
