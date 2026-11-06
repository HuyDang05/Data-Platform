"""Idempotent M05 owner-side review application."""

from datetime import datetime
from typing import Literal, Protocol

from data_platform.layer2.entity_resolution.public.v2 import ApplyEntityReviewRequestV2
from data_platform.layer2.quality_review.public.v1 import AppliedReviewReceiptV1
from data_platform.layer2.quality_review.public.v2 import AppliedReviewReceiptV2, ReviewOutcomeV2


class EntityReviewStoreV2(Protocol):
    def get_review_receipt(
        self, organization_id: str, outcome_id: str
    ) -> AppliedReviewReceiptV1 | None: ...

    def current_target_checksum(
        self, organization_id: str, object_id: str, version: int
    ) -> str | None: ...

    def apply_review_action(
        self, request: ApplyEntityReviewRequestV2
    ) -> tuple[str, str] | None: ...

    def add_review_receipt(self, receipt: AppliedReviewReceiptV1) -> None: ...


class ApplyEntityReviewV2:
    def __init__(self, store: EntityReviewStoreV2) -> None:
        self._store = store

    def __call__(
        self, request: ApplyEntityReviewRequestV2, *, receipt_id: str, now: datetime
    ) -> AppliedReviewReceiptV1:
        outcome = request.outcome
        existing = self._store.get_review_receipt(request.organization_id, outcome.outcome_id)
        if existing is not None:
            return existing
        current = self._store.current_target_checksum(
            request.organization_id,
            outcome.target.object_id,
            outcome.target.version,
        )
        result = None
        state: Literal["APPLIED", "REJECTED_STALE", "REJECTED_INVALID", "REWORK_REQUESTED"] = (
            "REJECTED_STALE"
        )
        if current == outcome.target.checksum:
            if outcome.action == "REWORK":
                state = "REWORK_REQUESTED"
            else:
                result = self._store.apply_review_action(request)
                state = "APPLIED" if result is not None else "REJECTED_INVALID"
        receipt = AppliedReviewReceiptV1(
            organization_id=request.organization_id,
            receipt_id=receipt_id,
            outcome_id=outcome.outcome_id,
            target=outcome.target,
            binding=outcome.binding,
            application_state=state,
            result_object_id=None if result is None else result[0],
            result_checksum=None if result is None else result[1],
            applied_at=now,
            receipt_checksum=outcome.outcome_checksum,
        )
        self._store.add_review_receipt(receipt)
        return receipt


class EntityReviewBridgeV2:
    """Queryable receipt boundary for M08 V2 without exposing M05 repositories."""

    def __init__(self) -> None:
        self.receipts: dict[tuple[str, str], AppliedReviewReceiptV2] = {}

    def query(self, organization_id: str, outcome_id: str) -> AppliedReviewReceiptV2 | None:
        return self.receipts.get((organization_id, outcome_id))

    def remember(
        self, outcome: ReviewOutcomeV2, receipt: AppliedReviewReceiptV2
    ) -> AppliedReviewReceiptV2:
        if outcome.owner_module != "L2-M05" or receipt.outcome_id != outcome.outcome_id:
            raise ValueError("entity review binding mismatch")
        self.receipts[(outcome.organization_id, outcome.outcome_id)] = receipt
        return receipt


__all__ = ["ApplyEntityReviewV2", "EntityReviewBridgeV2", "EntityReviewStoreV2"]
