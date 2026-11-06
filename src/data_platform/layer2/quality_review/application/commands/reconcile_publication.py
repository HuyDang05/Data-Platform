from data_platform.layer2.quality_review.domain.publication import (
    DesiredReceipt,
    DurableReceipt,
    verify_receipts,
)


def reconcile(
    org: str,
    key: str,
    manifest_id: str,
    desired: tuple[DesiredReceipt, ...],
    actual: tuple[DurableReceipt, ...],
) -> None:
    verify_receipts(org, key, manifest_id, desired, actual)


__all__ = ["reconcile"]
