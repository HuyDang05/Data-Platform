import pytest

from data_platform.layer3_storage.m04_metadata_lineage.domain.receipts import (
    ReceiptCandidate,
    ReceiptState,
    StoreResult,
    finalize_receipt,
)

H = "a" * 64


def test_partial_business_manifest_can_complete_with_332_omissions() -> None:
    receipt = finalize_receipt(
        ReceiptCandidate(
            manifest_completeness="PARTIAL",
            required_entry_count=1390,
            verified_entry_count=1390,
            failed_entry_count=0,
            omissions={"REVIEW_PENDING": 332},
            stores=(StoreResult("L3-M02", "VERIFIED", 1390, H),),
            reference_root=H,
            evidence_root=H,
            lineage_root=H,
            required_links_complete=True,
        )
    )
    assert receipt.state == ReceiptState.COMPLETED


def test_missing_required_lineage_blocks_completion() -> None:
    with pytest.raises(ValueError, match="REQUIRED_LINEAGE_MISSING"):
        finalize_receipt(ReceiptCandidate("COMPLETE", 1, 1, 0, {}, (), H, H, H, False))
