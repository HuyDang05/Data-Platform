"""Apply exact M08 outcomes as immutable M06 successors.

Two stored shapes exist: the legacy domain ``SemanticArtifact`` and the public
``SemanticArtifactReadResponseV1`` body that durable M06 steps persist.  For
the latter an ACCEPT / REJECT outcome on a REVIEW_REQUIRED artifact creates
version ``n + 1`` (predecessor = the reviewed version, disposition ACCEPTED
with ``HUMAN_REVIEWED`` basis or REJECTED, bound to the M08 outcome) and moves
the logical head; the head keeps the reviewed *content*, so re-running M06 over
unchanged inputs keeps the human decision instead of re-opening it.

Receipts are idempotent per ``outcome_id`` (stored in ``review_receipts``).
EDIT is not supported by the thesis workflow (only APPROVE/REJECT).
"""

import json
from datetime import datetime
from hashlib import sha256
from typing import Any, Literal

from pydantic import BaseModel

from data_platform.layer2_processing.m01_processing_workflow.public.v2.references import ExactRefV1
from data_platform.layer2_processing.m06_semantic_enrichment.domain.artifacts import (
    SemanticArtifact,
    reviewed_successor,
)
from data_platform.layer2_processing.m06_semantic_enrichment.domain.confidence import Disposition
from data_platform.layer2_processing.m06_semantic_enrichment.ports.persistence import (
    UnitOfWorkFactory,
)
from data_platform.layer2_processing.m06_semantic_enrichment.ports.runtime import ClockPort, IdPort
from data_platform.layer2_processing.m06_semantic_enrichment.public.v1 import (
    ApplySemanticReviewRequestV1,
)
from data_platform.layer2_processing.m06_semantic_enrichment.public.v1.batches import (
    ExactSemanticArtifactRefV1,
    SemanticArtifactReadResponseV1,
)
from data_platform.layer2_processing.m08_quality_review.public.v1 import AppliedReviewReceiptV1

RECEIPTS = "review_receipts"
ReceiptState = Literal[
    "APPLIED",
    "REJECTED_STALE",
    "REJECTED_INVALID",
    "REWORK_REQUESTED",
    "DUPLICATE_REUSED",
]


def _digest(domain: str, material: Any) -> str:
    return sha256(
        json.dumps([domain, material], sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def _as_dict(value: Any) -> dict[str, Any] | None:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    return value if isinstance(value, dict) else None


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

    def query(self, organization_id: str, outcome_id: str) -> AppliedReviewReceiptV1 | None:
        """The durable receipt of an outcome (lost-acknowledgement recovery)."""
        with self._uow_factory() as uow:
            value = uow.store.get(RECEIPTS, organization_id, outcome_id)
        return self._receipt_value(value)

    def __call__(self, request: ApplySemanticReviewRequestV1) -> AppliedReviewReceiptV1:
        outcome = request.outcome
        with self._uow_factory() as uow:
            existing = self._receipt_value(
                uow.store.get(RECEIPTS, request.organization_id, outcome.outcome_id)
            )
            if existing is not None:
                return existing
            artifact_value = uow.store.get(
                "artifacts", request.organization_id, outcome.target.object_id
            )
            if isinstance(artifact_value, SemanticArtifact):
                receipt = self._apply_domain(uow, request, artifact_value)
            else:
                receipt = self._apply_public(uow, request, artifact_value)
            uow.store.append(RECEIPTS, request.organization_id, outcome.outcome_id, receipt)
            uow.commit()
            return receipt

    # -- durable public artifacts -------------------------------------------------
    def _apply_public(
        self, uow: Any, request: ApplySemanticReviewRequestV1, value: Any
    ) -> AppliedReviewReceiptV1:
        outcome = request.outcome
        organization_id = request.organization_id
        body = _as_dict(value)
        if body is None:
            return self._receipt(request, "REJECTED_STALE", None, None)
        try:
            response = SemanticArtifactReadResponseV1.model_validate(body)
        except ValueError:
            return self._receipt(request, "REJECTED_INVALID", None, None)
        reference = response.reference
        head = _as_dict(uow.store.get("artifact_heads", organization_id, reference.logical_id))
        if head is None:
            return self._receipt(request, "REJECTED_STALE", None, None)
        exact = (
            reference.organization_id == organization_id
            and reference.version == outcome.target.version
            and reference.checksum == outcome.target.checksum
            and head.get("artifact_id") == reference.artifact_id
        )
        if not exact:
            return self._receipt(request, "REJECTED_STALE", None, None)
        if reference.disposition != "REVIEW_REQUIRED" or outcome.action == "EDIT":
            return self._receipt(request, "REJECTED_INVALID", None, None)
        if outcome.action == "REWORK":
            return self._receipt(request, "REWORK_REQUESTED", None, None)
        state: Literal["ACCEPTED", "REJECTED"] = (
            "ACCEPTED" if outcome.action == "ACCEPT" else "REJECTED"
        )
        version = reference.version + 1
        artifact_id = _digest(
            "m06-reviewed-artifact-id", [reference.logical_id, version, outcome.outcome_id]
        )
        checksum = _digest(
            "m06-reviewed-artifact",
            [artifact_id, reference.logical_id, version, reference.checksum, state],
        )
        artifact = response.artifact.model_dump(mode="json")
        disposition = dict(artifact["disposition"])
        reasons = [
            code for code in disposition.get("reason_codes", ()) if not code.startswith("HUMAN_")
        ]
        reasons.append("HUMAN_REVIEW_ACCEPTED" if state == "ACCEPTED" else "HUMAN_REVIEW_REJECTED")
        disposition.update(
            {
                "state": state,
                "reason_codes": reasons,
                "applied_review_receipt": ExactRefV1(
                    owner="L2-M08",
                    kind="REVIEW_OUTCOME",
                    organization_id=organization_id,
                    object_id=outcome.outcome_id,
                    version=1,
                    schema_name="data-platform.l2.review-outcome",
                    schema_version="1.0",
                    checksum=outcome.outcome_checksum,
                ).model_dump(mode="json"),
            }
        )
        artifact.update(
            {
                "artifact_id": artifact_id,
                "version": version,
                "predecessor": ExactRefV1(
                    owner="L2-M06",
                    kind="SEMANTIC_ARTIFACT",
                    organization_id=organization_id,
                    object_id=reference.artifact_id,
                    version=reference.version,
                    schema_name="data-platform.l2.m06.semantic-artifact",
                    schema_version="1.0",
                    checksum=reference.checksum,
                ).model_dump(mode="json"),
                "disposition": disposition,
                "artifact_checksum": checksum,
            }
        )
        successor_reference = ExactSemanticArtifactRefV1(
            organization_id=organization_id,
            artifact_id=artifact_id,
            logical_id=reference.logical_id,
            version=version,
            artifact_kind=reference.artifact_kind,
            checksum=checksum,
            disposition=state,
            acceptance_basis="HUMAN_REVIEWED" if state == "ACCEPTED" else None,
        )
        try:
            successor = SemanticArtifactReadResponseV1.model_validate(
                {"reference": successor_reference.model_dump(mode="json"), "artifact": artifact}
            )
        except ValueError:
            # e.g. accepting an artifact without full evidence coverage.
            return self._receipt(request, "REJECTED_INVALID", None, None)
        uow.store.append("artifacts", organization_id, artifact_id, successor)
        uow.store.upsert(
            "artifact_heads",
            organization_id,
            reference.logical_id,
            {
                **head,
                "artifact_id": artifact_id,
                "version": version,
                "checksum": checksum,
                "disposition": state,
                "reference": successor_reference.model_dump(mode="json"),
                "review_outcome_id": outcome.outcome_id,
            },
        )
        return self._receipt(request, "APPLIED", artifact_id, checksum)

    # -- legacy domain artifacts ------------------------------------------------
    def _apply_domain(
        self, uow: Any, request: ApplySemanticReviewRequestV1, artifact: SemanticArtifact
    ) -> AppliedReviewReceiptV1:
        outcome = request.outcome
        exact = (
            artifact.identity.version == outcome.target.version
            and artifact.artifact_checksum == outcome.target.checksum
            and artifact.identity.organization_id == request.organization_id
        )
        if not exact:
            return self._receipt(request, "REJECTED_STALE", None, None)
        if outcome.action == "REWORK":
            return self._receipt(request, "REWORK_REQUESTED", None, None)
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
            "artifacts", request.organization_id, successor.identity.artifact_id, successor
        )
        uow.store.compare_and_swap_head(
            request.organization_id,
            successor.identity.logical_id,
            artifact.identity.artifact_id,
            successor,
        )
        return self._receipt(
            request, "APPLIED", successor.identity.artifact_id, successor.artifact_checksum
        )

    @staticmethod
    def _receipt_value(value: Any) -> AppliedReviewReceiptV1 | None:
        if value is None:
            return None
        if isinstance(value, AppliedReviewReceiptV1):
            return value
        return AppliedReviewReceiptV1.model_validate(value)

    def _receipt(
        self,
        request: ApplySemanticReviewRequestV1,
        state: ReceiptState,
        result_id: str | None,
        result_checksum: str | None,
    ) -> AppliedReviewReceiptV1:
        return AppliedReviewReceiptV1(
            organization_id=request.organization_id,
            receipt_id=_digest("m06-review-receipt", [request.outcome.outcome_id, state]),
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
