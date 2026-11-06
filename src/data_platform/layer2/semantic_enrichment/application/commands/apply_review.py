"""Apply exact M08 outcomes as immutable M06 successors."""

from datetime import datetime
from typing import Literal, cast

from data_platform.layer2.quality_review.public.v1 import AppliedReviewReceiptV1
from data_platform.layer2.semantic_enrichment.domain.artifacts import (
    SemanticArtifact,
    reviewed_successor,
)
from data_platform.layer2.semantic_enrichment.domain.confidence import Disposition
from data_platform.layer2.semantic_enrichment.ports.persistence import UnitOfWorkFactory
from data_platform.layer2.semantic_enrichment.ports.runtime import ClockPort, IdPort
from data_platform.layer2.semantic_enrichment.public.v1 import ApplySemanticReviewRequestV1


class ApplySemanticReviewOutcome:
    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        clock: ClockPort,
        ids: IdPort,
    ) -> None:
        self._uow_factory = uow_factory
        self._clock = clock
        self._ids = ids

    def __call__(self, request: ApplySemanticReviewRequestV1) -> AppliedReviewReceiptV1:
        outcome = request.outcome
        with self._uow_factory() as uow:
            existing = uow.store.get(
                "review_applications", request.organization_id, outcome.outcome_id
            )
            if existing is not None:
                return cast(AppliedReviewReceiptV1, existing)
            artifact_value = uow.store.get(
                "artifacts", request.organization_id, outcome.target.object_id
            )
            if not isinstance(artifact_value, SemanticArtifact):
                receipt = self._receipt(request, "REJECTED_STALE", None, None)
                uow.store.append(
                    "review_applications",
                    request.organization_id,
                    outcome.outcome_id,
                    receipt,
                )
                uow.commit()
                return receipt
            artifact = artifact_value
            exact = (
                artifact.identity.version == outcome.target.version
                and artifact.artifact_checksum == outcome.target.checksum
                and artifact.identity.organization_id == request.organization_id
            )
            if not exact:
                receipt = self._receipt(request, "REJECTED_STALE", None, None)
            elif outcome.action == "REWORK":
                receipt = self._receipt(request, "REWORK_REQUESTED", None, None)
            else:
                disposition = {
                    "ACCEPT": Disposition.ACCEPTED,
                    "EDIT": Disposition.ACCEPTED,
                    "REJECT": Disposition.REJECTED,
                }[outcome.action]
                successor = reviewed_successor(
                    artifact,
                    artifact_id=self._ids.new_id(),
                    artifact_checksum=outcome.outcome_checksum,
                    receipt_id=outcome.outcome_id,
                    disposition=disposition,
                )
                uow.store.append(
                    "artifacts",
                    request.organization_id,
                    successor.identity.artifact_id,
                    successor,
                )
                uow.store.compare_and_swap_head(
                    request.organization_id,
                    successor.identity.logical_id,
                    artifact.identity.artifact_id,
                    successor,
                )
                receipt = self._receipt(
                    request,
                    "APPLIED",
                    successor.identity.artifact_id,
                    successor.artifact_checksum,
                )
            uow.store.append(
                "review_applications",
                request.organization_id,
                outcome.outcome_id,
                receipt,
            )
            uow.commit()
            return receipt

    def _receipt(
        self,
        request: ApplySemanticReviewRequestV1,
        state: Literal[
            "APPLIED",
            "REJECTED_STALE",
            "REJECTED_INVALID",
            "REWORK_REQUESTED",
            "DUPLICATE_REUSED",
        ],
        result_id: str | None,
        result_checksum: str | None,
    ) -> AppliedReviewReceiptV1:
        return AppliedReviewReceiptV1(
            organization_id=request.organization_id,
            receipt_id=self._ids.new_id(),
            outcome_id=request.outcome.outcome_id,
            target=request.outcome.target,
            binding=request.outcome.binding,
            application_state=state,
            result_object_id=result_id,
            result_checksum=result_checksum,
            applied_at=self._now(),
            receipt_checksum=request.outcome.outcome_checksum,
        )

    def _now(self) -> datetime:
        return self._clock.now()


__all__ = ["ApplySemanticReviewOutcome"]
