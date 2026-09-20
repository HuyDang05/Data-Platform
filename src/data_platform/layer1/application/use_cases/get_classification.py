"""Read classification runs, proposals, and cancel via the shared operation."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC
from uuid import UUID

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.application.use_cases.cancel_operation import CancelOperation
from data_platform.layer1.contracts.errors import (
    ClassificationContractError,
    Layer1V5ErrorCode,
    ResourceNotFoundError,
)
from data_platform.layer1.contracts.v5.classification import ClassificationRunResponse
from data_platform.layer1.domain.classification import ClassificationStage
from data_platform.layer1.domain.operation import OperationType
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import Clock

_TERMINAL_PROPOSAL_STAGES = {
    ClassificationStage.SUCCEEDED,
    ClassificationStage.PARTIAL_SUCCESS,
    ClassificationStage.BLOCKED,
    ClassificationStage.NEEDS_MORE_CONTEXT,
}


class GetClassificationRun:
    def __init__(self, repository: CatalogRepository) -> None:
        self._repository = repository

    def execute(self, run_id: UUID, context: AccessContext) -> ClassificationRunResponse:
        with self._repository.transaction() as unit:
            operation = unit.get_operation(context.tenant_id, run_id)
            classification = unit.load_classification_run(context.tenant_id, run_id)
            proposal = unit.load_annotation_proposal(context.tenant_id, run_id)
        if (
            operation is None
            or operation.operation_type is not OperationType.CLASSIFY_ASSET
            or classification is None
        ):
            raise ResourceNotFoundError("Classification run not found")
        return ClassificationRunResponse(
            run_id=classification.id,
            tenant_id=classification.tenant_id,
            asset_id=classification.asset_id,
            asset_version=classification.asset_version,
            classification_mode=classification.mode,
            effective_mode=classification.effective_mode,
            degraded_execution=classification.degraded_execution,
            stage=classification.stage,
            input_fingerprint=classification.input_fingerprint,
            policy_version=classification.policy_version,
            operation_state=operation.state.value,  # type: ignore[arg-type]
            error_code=classification.error_code,
            proposal_id=None if proposal is None else UUID(str(proposal["proposal_id"])),
            created_at=classification.created_at.astimezone(UTC),
        )


class GetClassificationProposal:
    def __init__(self, repository: CatalogRepository) -> None:
        self._repository = repository

    def execute(self, run_id: UUID, context: AccessContext) -> Mapping[str, object]:
        with self._repository.transaction() as unit:
            classification = unit.load_classification_run(context.tenant_id, run_id)
            proposal = unit.load_annotation_proposal(context.tenant_id, run_id)
            claims = unit.list_semantic_claims(context.tenant_id, run_id)
            evidence = unit.list_evidence_links(context.tenant_id, run_id)
            safety = unit.load_safety_decision(context.tenant_id, run_id)
            conflicts = unit.list_conflict_reports(context.tenant_id, run_id)
        if classification is None:
            raise ResourceNotFoundError("Classification run not found")
        if classification.stage in {
            ClassificationStage.CANCELLED,
            ClassificationStage.CANCEL_REQUESTED,
        }:
            raise ClassificationContractError(
                Layer1V5ErrorCode.CANCELLED,
                "Cancelled classification has no valid proposal",
            )
        if classification.stage not in _TERMINAL_PROPOSAL_STAGES or proposal is None:
            raise ClassificationContractError(
                Layer1V5ErrorCode.CLASSIFICATION_CONFLICT,
                "Classification proposal is not ready",
            )
        by_claim: dict[str, list[str]] = {}
        for link in evidence:
            by_claim.setdefault(str(link["claim_id"]), []).append(str(link["evidence_id"]))
        public_claims = []
        for claim in claims:
            if str(claim.get("method")) == "LLM":
                continue
            public_claims.append(
                {
                    "claim_id": str(claim["claim_id"]),
                    "target_level": claim["target_level"],
                    "target_field_path": claim.get("target_field_path"),
                    "claim_type": claim["claim_type"],
                    "proposed_value": claim["proposed_value"],
                    "term_id": claim.get("term_id"),
                    "term_version": claim.get("term_version"),
                    "method": claim["method"],
                    "confidence": claim["confidence"],
                    "confidence_breakdown": claim["confidence_breakdown"],
                    "evidence_ids": by_claim.get(str(claim["claim_id"]), []),
                    "conflict_severity": claim["conflict_severity"],
                    "verification_status": claim["verification_status"],
                    "explanation": claim["explanation"],
                }
            )
        created = proposal["created_at"]
        if hasattr(created, "isoformat"):
            created_at = created.isoformat().replace("+00:00", "Z")
        else:
            created_at = created
        payload: dict[str, object] = {
            "schema_version": "5.0",
            "producer": "data-platform-api",
            "proposal_id": str(proposal["proposal_id"]),
            "run_id": str(run_id),
            "tenant_id": classification.tenant_id,
            "asset_id": str(classification.asset_id),
            "asset_version": classification.asset_version,
            "state": proposal["state"],
            "classification_mode": classification.mode.value,
            "effective_mode": classification.effective_mode.value,
            "degraded_execution": classification.degraded_execution,
            "input_fingerprint": classification.input_fingerprint,
            "policy_version": classification.policy_version,
            "summary_confidence": proposal.get("summary_confidence"),
            "llm_stage_status": proposal.get("llm_stage_status", "NOT_REQUESTED"),
            "claims": public_claims,
            "conflicts": [
                {
                    "conflict_id": str(item["conflict_id"]),
                    "left_ref": item["left_ref"],
                    "right_ref": item["right_ref"],
                    "left_value": item["left_value"],
                    "right_value": item["right_value"],
                    "severity": item["severity"],
                    "reason": item["reason"],
                    "suggested_route": item["suggested_route"],
                }
                for item in conflicts
            ],
            "route": {
                "recommendation": proposal["route_recommendation"],
                "reason_code": proposal["route_reason_code"],
            },
            "created_at": created_at,
        }
        if safety is not None:
            payload["safety"] = {
                "decision": safety["decision"],
                "reason_code": safety["reason_code"],
                "cloud_llm_called": False,
            }
        return payload


class CancelClassification:
    def __init__(
        self, cancel: CancelOperation, repository: CatalogRepository, clock: Clock
    ) -> None:
        self._cancel = cancel
        self._repository = repository
        self._clock = clock
        self._get = GetClassificationRun(repository)

    def execute(self, run_id: UUID, context: AccessContext) -> ClassificationRunResponse:
        self._cancel.execute(run_id, context)
        now = self._clock.now()
        with self._repository.transaction() as unit:
            classification = unit.load_classification_run(context.tenant_id, run_id)
            if classification is None:
                raise ResourceNotFoundError("Classification run not found")
            if classification.stage not in {
                ClassificationStage.CANCELLED,
                ClassificationStage.CANCEL_REQUESTED,
                ClassificationStage.SUCCEEDED,
                ClassificationStage.PARTIAL_SUCCESS,
                ClassificationStage.BLOCKED,
                ClassificationStage.FAILED,
                ClassificationStage.TIMED_OUT,
            }:
                try:
                    updated = classification.with_stage(
                        ClassificationStage.CANCEL_REQUESTED, now=now
                    )
                except ValueError:
                    updated = classification
                else:
                    unit.persist_classification_run(updated)
        return self._get.execute(run_id, context)
