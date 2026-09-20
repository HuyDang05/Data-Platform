"""Execute a claimed CLASSIFY_ASSET run: rules, safety, persist proposal."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID, uuid5

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.contracts.errors import ClassificationContractError, Layer1V5ErrorCode
from data_platform.layer1.contracts.v5.classification import Layer1OperationTaskV3
from data_platform.layer1.domain.classification import (
    ClaimVerificationStatus,
    ClassificationMode,
    ClassificationStage,
    LlmStageStatus,
)
from data_platform.layer1.domain.metadata import CanonicalMetadata, CanonicalMetadataLike
from data_platform.layer1.domain.operation import OperationRun
from data_platform.layer1.domain.rules import RULE_VERSION, evaluate_rules
from data_platform.layer1.domain.safety import FieldObservation, detect_credential_like
from data_platform.shared.kernel.clock import Clock

_CLAIM_NAMESPACE = UUID("c1a00500-0000-4000-8000-000000000005")
_PROPOSAL_NAMESPACE = UUID("b5a00500-0000-4000-8000-000000000005")


@dataclass(frozen=True, slots=True)
class ClassificationExecutionOutcome:
    status: Literal["succeeded", "failed"]
    run_id: UUID
    attempt: int
    effective_result: bool = False


def fields_from_metadata(metadata: CanonicalMetadataLike) -> tuple[FieldObservation, ...]:
    if isinstance(metadata, CanonicalMetadata):
        return tuple(
            FieldObservation(
                name=field.name,
                source_datatype=field.source_datatype,
                comment=field.comment,
            )
            for field in metadata.fields
        )
    return ()


class ExecuteClassification:
    def __init__(self, repository: CatalogRepository, clock: Clock) -> None:
        self._repository = repository
        self._clock = clock

    def execute(
        self, run: OperationRun, message: Layer1OperationTaskV3
    ) -> ClassificationExecutionOutcome:
        token = run.execution_token
        if token is None:
            return ClassificationExecutionOutcome("failed", run.id, run.execution_attempt_count)
        now = self._clock.now()
        try:
            self._classify(run, message, token, now)
        except ClassificationContractError as error:
            with self._repository.transaction() as unit:
                unit.complete_classify_failure(
                    run.tenant_id,
                    run.id,
                    execution_token=token,
                    expected_row_version=run.row_version,
                    code=error.code,
                    message=error.message,
                    retryable=error.retryable,
                    now=now,
                )
            return ClassificationExecutionOutcome(
                "failed", run.id, run.execution_attempt_count, True
            )
        return ClassificationExecutionOutcome(
            "succeeded", run.id, run.execution_attempt_count, True
        )

    def _classify(
        self,
        run: OperationRun,
        message: Layer1OperationTaskV3,
        token: UUID,
        now: datetime,
    ) -> None:
        with self._repository.transaction() as unit:
            classification = unit.load_classification_run(run.tenant_id, run.id)
            if classification is None:
                raise ClassificationContractError(
                    Layer1V5ErrorCode.CLASSIFICATION_INPUT_INVALID,
                    "Classification run is missing",
                )
            version = unit.load_asset_version_number(
                run.tenant_id, classification.asset_id, classification.asset_version
            )
            if version is None:
                raise ClassificationContractError(
                    Layer1V5ErrorCode.ASSET_VERSION_NOT_FOUND,
                    "Classification target version is missing",
                )
            running = classification.with_stage(ClassificationStage.RULES_RUNNING, now=now)
            unit.persist_classification_run(running)
            fields = fields_from_metadata(version.canonical_metadata)
            signals = evaluate_rules(fields, run_id=run.id, rule_version=RULE_VERSION)
            safety = detect_credential_like(fields)
            blocked = bool(safety)
            unit.persist_rule_signals(
                run.tenant_id, run.id, tuple(item.as_record(created_at=now) for item in signals)
            )
            claims: list[dict[str, object]] = []
            evidence: list[dict[str, object]] = []
            for signal in signals:
                claim_id = uuid5(_CLAIM_NAMESPACE, str(signal.signal_id))
                verification = (
                    ClaimVerificationStatus.BLOCKED
                    if blocked
                    else ClaimVerificationStatus.PROPOSED
                )
                rule_score = round(0.30 * signal.score, 4)
                claims.append(
                    {
                        "claim_id": claim_id,
                        "asset_id": classification.asset_id,
                        "asset_version": classification.asset_version,
                        "target_level": signal.target_level,
                        "target_field_path": signal.target_field_path,
                        "claim_type": signal.claim_type,
                        "proposed_value": signal.proposed_value,
                        "term_id": None,
                        "term_version": None,
                        "method": "RULE",
                        "confidence": rule_score,
                        "confidence_breakdown": {
                            "rule": rule_score,
                            "glossary": 0.0,
                            "document": 0.0,
                            "llm_self": 0.0,
                            "cap_applied": None,
                        },
                        "conflict_severity": "NONE",
                        "verification_status": verification.value,
                        "explanation": signal.explanation,
                        "input_fingerprint": classification.input_fingerprint,
                        "created_at": now,
                    }
                )
                evidence.append(
                    {
                        "claim_id": claim_id,
                        "evidence_id": signal.evidence_ref,
                        "evidence_kind": "RULE",
                        "support_note": signal.explanation,
                    }
                )
            unit.persist_semantic_claims(run.tenant_id, run.id, claims)
            unit.persist_evidence_links(run.tenant_id, evidence)
            proposal_id = uuid5(_PROPOSAL_NAMESPACE, str(run.id))
            if blocked:
                stage = ClassificationStage.BLOCKED
                route = "BLOCKED"
                reason = safety[0].reason_code
                proposal_state = "BLOCKED"
                unit.persist_safety_decision(
                    {
                        "run_id": run.id,
                        "tenant_id": run.tenant_id,
                        "decision": "BLOCKED",
                        "detector": safety[0].detector,
                        "reason_code": reason,
                        "cloud_llm_called": False,
                    }
                )
            else:
                stage = ClassificationStage.SUCCEEDED
                route = "PENDING_REVIEW"
                reason = "BELOW_PROVISIONAL" if claims else "NO_RULE_EVIDENCE"
                proposal_state = "PROPOSED"
            unit.persist_annotation_proposal(
                {
                    "proposal_id": proposal_id,
                    "tenant_id": run.tenant_id,
                    "run_id": run.id,
                    "asset_id": classification.asset_id,
                    "asset_version": classification.asset_version,
                    "state": proposal_state,
                    "summary_confidence": None,
                    "llm_stage_status": LlmStageStatus.NOT_REQUESTED.value,
                    "route_recommendation": route,
                    "route_reason_code": reason,
                    "created_at": now,
                }
            )
            terminal = running.with_stage(
                stage,
                now=now,
                error_code=None if not blocked else Layer1V5ErrorCode.SAFETY_CHECK_FAILED.value,
            )
            unit.persist_classification_run(terminal)
            unit.complete_classify_success(
                run.tenant_id,
                run.id,
                execution_token=token,
                expected_row_version=run.row_version,
                result={
                    "result_type": "CLASSIFICATION",
                    "mode": ClassificationMode.RULE_ONLY.value,
                    "proposal_id": str(proposal_id),
                    "signal_count": len(signals),
                },
                now=now,
            )
        del message
