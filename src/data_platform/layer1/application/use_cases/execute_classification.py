"""Execute a claimed CLASSIFY_ASSET run: rules, glossary, safety, persist proposal."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID, uuid5

from data_platform.layer1.application.ports.catalog import CatalogRepository, CatalogUnitOfWork
from data_platform.layer1.application.ports.glossary_snapshot import GlossarySnapshot
from data_platform.layer1.application.ports.llm_classifier import LlmClassifier
from data_platform.layer1.application.ports.review_intake import ReviewIntake
from data_platform.layer1.application.use_cases.retrieve_context import RetrieveContext
from data_platform.layer1.contracts.errors import ClassificationContractError, Layer1V5ErrorCode
from data_platform.layer1.contracts.v4.context import RetrieveContextRequest
from data_platform.layer1.contracts.v5.classification import Layer1OperationTaskV3
from data_platform.layer1.domain.classification import (
    LLM_FALLBACK_ERROR_CODES,
    ClaimVerificationStatus,
    ClassificationMode,
    ClassificationRun,
    ClassificationStage,
    LlmStageStatus,
    apply_llm_fallback_methods,
    llm_fallback_effective_mode,
    llm_fallback_required,
)
from data_platform.layer1.domain.confidence import finalize_claims, summary_confidence
from data_platform.layer1.domain.conflict import apply_conflict_severity, detect_conflicts
from data_platform.layer1.domain.context_evidence import (
    apply_document_scores,
    link_evidence_to_claims,
    needs_expanded_retrieval,
    validate_context_package,
)
from data_platform.layer1.domain.glossary import GlossaryCandidate, match_query
from data_platform.layer1.domain.llm_gate import llm_gate_allows
from data_platform.layer1.domain.llm_output import complete_with_repair, llm_claim_record
from data_platform.layer1.domain.metadata import CanonicalMetadata, CanonicalMetadataLike
from data_platform.layer1.domain.operation import OperationRun, OperationState
from data_platform.layer1.domain.routing import recommend_route
from data_platform.layer1.domain.rules import RULE_VERSION, RuleSignal, evaluate_rules
from data_platform.layer1.domain.safety import FieldObservation, detect_credential_like
from data_platform.layer1.infrastructure.llm.prompt_classify_f005_v1 import assemble_classify_prompt
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import Clock

_CLAIM_NAMESPACE = UUID("c1a00500-0000-4000-8000-000000000005")
_PROPOSAL_NAMESPACE = UUID("b5a00500-0000-4000-8000-000000000005")
_GLOSSARY_NAMESPACE = UUID("a1050000-0000-4000-8000-000000000005")
_LLM_NAMESPACE = UUID("e1a00500-0000-4000-8000-000000000005")
_GLOSSARY_MODES = frozenset(
    {
        ClassificationMode.RULE_GLOSSARY,
        ClassificationMode.RULE_GLOSSARY_CONTEXT,
        ClassificationMode.FULL,
    }
)
_CONTEXT_MODES = frozenset(
    {
        ClassificationMode.RULE_GLOSSARY_CONTEXT,
        ClassificationMode.FULL,
    }
)
_LLM_MODES = frozenset({ClassificationMode.FULL})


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


def _asset_type_name(metadata: CanonicalMetadataLike) -> str | None:
    if isinstance(metadata, CanonicalMetadata):
        return metadata.asset_type.value
    return None


def _identity_texts(metadata: CanonicalMetadataLike) -> tuple[str, ...]:
    if not isinstance(metadata, CanonicalMetadata):
        return ()
    identity = metadata.identity
    texts = [identity.database_name, identity.schema_name, identity.object_name]
    if metadata.object_comment:
        texts.append(metadata.object_comment)
    return tuple(texts)


def _claim_from_signal(
    signal: RuleSignal,
    *,
    classification: ClassificationRun,
    blocked: bool,
    now: datetime,
) -> dict[str, object]:
    claim_id = uuid5(_CLAIM_NAMESPACE, str(signal.signal_id))
    verification = ClaimVerificationStatus.BLOCKED if blocked else ClaimVerificationStatus.PROPOSED
    rule_score = round(0.30 * signal.score, 4)
    return {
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


class ExecuteClassification:
    def __init__(
        self,
        repository: CatalogRepository,
        clock: Clock,
        glossary: GlossarySnapshot | None = None,
        retriever: RetrieveContext | None = None,
        llm: LlmClassifier | None = None,
        review_intake: ReviewIntake | None = None,
    ) -> None:
        self._repository = repository
        self._clock = clock
        self._glossary = glossary
        self._retriever = retriever
        self._llm = llm
        self._review_intake = review_intake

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
        if self._review_intake is not None:
            self._review_intake.ingest_classification(run.tenant_id, run.id)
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
            self._raise_if_cancelled(unit, run, now)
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
            claims = [
                _claim_from_signal(signal, classification=running, blocked=blocked, now=now)
                for signal in signals
            ]
            evidence: list[dict[str, object]] = [
                {
                    "claim_id": claim["claim_id"],
                    "evidence_id": signal.evidence_ref,
                    "evidence_kind": "RULE_SIGNAL",
                    "support_note": signal.explanation,
                }
                for claim, signal in zip(claims, signals, strict=True)
            ]
            candidates: list[dict[str, object]] = []
            if running.mode in _GLOSSARY_MODES and not blocked:
                running = running.with_stage(ClassificationStage.GLOSSARY_RUNNING, now=now)
                unit.persist_classification_run(running)
                running, extra_claims, extra_evidence, candidates = self._apply_glossary(
                    running,
                    version.canonical_metadata,
                    claims,
                    now=now,
                )
                claims.extend(extra_claims)
                evidence.extend(extra_evidence)
                if candidates:
                    unit.persist_glossary_candidates(run.tenant_id, run.id, candidates)
                unit.persist_classification_run(running)
            if running.mode in _CONTEXT_MODES and not blocked:
                running = running.with_stage(ClassificationStage.CONTEXT_READY, now=now)
                unit.persist_classification_run(running)
                running, context_links = self._apply_context(
                    running, claims, unit, message, now=now
                )
                evidence.extend(context_links)
                unit.persist_classification_run(running)
            llm_stage = LlmStageStatus.NOT_REQUESTED
            if running.mode in _LLM_MODES and not blocked:
                running = running.with_stage(ClassificationStage.LLM_RUNNING, now=now)
                unit.persist_classification_run(running)
                extra_llm, extra_llm_evidence, llm_stage = self._apply_llm(
                    running,
                    fields,
                    claims,
                    evidence,
                    candidates,
                    now=now,
                )
                self._raise_if_cancelled(unit, run, now)
                claims.extend(extra_llm)
                evidence.extend(extra_llm_evidence)
                if llm_fallback_required(running.mode, llm_stage):
                    apply_llm_fallback_methods(claims)
                    running = running.mark_degraded(
                        now=now,
                        effective_mode=llm_fallback_effective_mode(running.effective_mode),
                        error_code=LLM_FALLBACK_ERROR_CODES[llm_stage],
                    )
                running = running.with_stage(ClassificationStage.VALIDATING, now=now)
                unit.persist_classification_run(running)
            verified = unit.list_verified_annotations(
                run.tenant_id, classification.asset_id, classification.asset_version
            )
            finalize_claims(claims, evidence)
            conflicts = detect_conflicts(claims, verified=verified, blocked=blocked)
            apply_conflict_severity(claims, conflicts)
            if conflicts:
                unit.persist_conflict_reports(
                    run.tenant_id,
                    run.id,
                    tuple(
                        item.as_record(tenant_id=run.tenant_id, run_id=run.id) for item in conflicts
                    ),
                )
            unit.persist_semantic_claims(run.tenant_id, run.id, claims)
            unit.persist_evidence_links(run.tenant_id, evidence)
            proposal_id = uuid5(_PROPOSAL_NAMESPACE, str(run.id))
            routed = recommend_route(
                blocked=blocked,
                blocked_reason=safety[0].reason_code if blocked else None,
                claims=claims,
                conflicts=conflicts,
                evidence=evidence,
                already_expanded=running.expanded_retrieval_id is not None,
            )
            if blocked:
                stage = ClassificationStage.BLOCKED
                proposal_state = "BLOCKED"
                unit.persist_safety_decision(
                    {
                        "run_id": run.id,
                        "tenant_id": run.tenant_id,
                        "decision": "BLOCKED",
                        "detector": safety[0].detector,
                        "reason_code": safety[0].reason_code,
                        "cloud_llm_called": False,
                    }
                )
            else:
                stage = ClassificationStage.SUCCEEDED
                if running.degraded_execution and running.mode is ClassificationMode.FULL:
                    stage = ClassificationStage.PARTIAL_SUCCESS
                proposal_state = "PROPOSED"
            unit.persist_annotation_proposal(
                {
                    "proposal_id": proposal_id,
                    "tenant_id": run.tenant_id,
                    "run_id": run.id,
                    "asset_id": classification.asset_id,
                    "asset_version": classification.asset_version,
                    "state": proposal_state,
                    "summary_confidence": summary_confidence(claims),
                    "llm_stage_status": llm_stage.value,
                    "route_recommendation": routed.recommendation,
                    "route_reason_code": routed.reason_code,
                    "created_at": now,
                }
            )
            self._raise_if_cancelled(unit, run, now)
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
                    "mode": terminal.effective_mode.value,
                    "proposal_id": str(proposal_id),
                    "signal_count": len(signals),
                },
                now=now,
            )
        del message

    def _raise_if_cancelled(
        self, unit: CatalogUnitOfWork, run: OperationRun, now: datetime
    ) -> None:
        operation = unit.get_operation(run.tenant_id, run.id)
        if operation is None:
            return
        if operation.state not in {OperationState.CANCEL_REQUESTED, OperationState.CANCELLED}:
            return
        classification = unit.load_classification_run(run.tenant_id, run.id)
        if classification is not None and classification.stage not in {
            ClassificationStage.CANCELLED,
            ClassificationStage.CANCEL_REQUESTED,
        }:
            try:
                requested = classification.with_stage(ClassificationStage.CANCEL_REQUESTED, now=now)
                cancelled = requested.with_stage(ClassificationStage.CANCELLED, now=now)
                unit.persist_classification_run(cancelled)
            except ValueError:
                pass
        raise ClassificationContractError(
            Layer1V5ErrorCode.CANCELLED,
            "Classification was cancelled",
        )

    def _apply_llm(
        self,
        running: ClassificationRun,
        fields: tuple[FieldObservation, ...],
        claims: list[dict[str, object]],
        evidence: list[dict[str, object]],
        candidates: list[dict[str, object]],
        *,
        now: datetime,
    ) -> tuple[list[dict[str, object]], list[dict[str, object]], LlmStageStatus]:
        extra_claims: list[dict[str, object]] = []
        extra_evidence: list[dict[str, object]] = []
        if self._llm is None or not self._llm.is_enabled():
            return extra_claims, extra_evidence, LlmStageStatus.SKIPPED_POLICY
        allowed, _reason = llm_gate_allows(fields)
        if not allowed:
            return extra_claims, extra_evidence, LlmStageStatus.SKIPPED_POLICY
        known_term_ids: list[str] = []
        if self._glossary is not None:
            try:
                known_term_ids = [term.term_id for term in self._glossary.load().terms]
            except (OSError, ValueError, KeyError, TypeError):
                known_term_ids = []
        known_fields = [field.name for field in fields]
        excerpts = [
            {
                "evidence_id": str(item.get("evidence_id") or ""),
                "excerpt": str(item.get("support_note") or ""),
            }
            for item in evidence
        ]
        prompt = assemble_classify_prompt(
            fields=fields,
            glossary_candidates=candidates,
            evidence_excerpts=excerpts,
            known_term_ids=known_term_ids,
            known_field_paths=known_fields,
        )
        try:
            parsed, _calls = complete_with_repair(
                self._llm,
                prompt,
                known_term_ids=known_term_ids,
                known_field_paths=known_fields,
            )
        except ClassificationContractError as error:
            if error.code in {
                Layer1V5ErrorCode.LLM_UNAVAILABLE,
                Layer1V5ErrorCode.LLM_TIMEOUT,
                Layer1V5ErrorCode.LLM_BLOCKED_BY_POLICY,
                Layer1V5ErrorCode.LLM_RATE_LIMITED,
            }:
                if error.code == Layer1V5ErrorCode.LLM_TIMEOUT:
                    return extra_claims, extra_evidence, LlmStageStatus.TIMEOUT
                return extra_claims, extra_evidence, LlmStageStatus.UNAVAILABLE
            raise
        if not parsed.ok:
            return extra_claims, extra_evidence, LlmStageStatus.INVALID
        for item in parsed.accepted:
            claim_id = uuid5(
                _LLM_NAMESPACE,
                f"{running.id}:{item.claim_type}:{item.target_field_path or 'asset'}",
            )
            record = llm_claim_record(
                item, claim_id=claim_id, running=running, now=now, blocked=False
            )
            existing = _existing_llm_target(
                claims,
                extra_claims,
                item.claim_type,
                item.target_field_path,
            )
            if existing is not None:
                existing["method"] = "LLM"
                existing["proposed_value"] = item.proposed_value
                if item.term_id:
                    existing["term_id"] = item.term_id
                breakdown = dict(existing["confidence_breakdown"])  # type: ignore[arg-type]
                llm_score = float(record["confidence"])
                breakdown["llm_self"] = llm_score
                existing["confidence_breakdown"] = breakdown
                existing["confidence"] = round(float(existing["confidence"]) + llm_score, 4)
                existing["explanation"] = item.explanation
                extra_evidence.append(
                    {
                        "claim_id": existing["claim_id"],
                        "evidence_id": item.evidence_ids[0] if item.evidence_ids else "llm",
                        "evidence_kind": "LLM_PROPOSAL",
                        "support_note": item.explanation,
                    }
                )
                continue
            extra_claims.append(record)
            extra_evidence.append(
                {
                    "claim_id": claim_id,
                    "evidence_id": item.evidence_ids[0] if item.evidence_ids else "llm",
                    "evidence_kind": "LLM_PROPOSAL",
                    "support_note": item.explanation,
                }
            )
        return extra_claims, extra_evidence, LlmStageStatus.SUCCEEDED

    def _apply_context(
        self,
        running: ClassificationRun,
        claims: list[dict[str, object]],
        unit: CatalogUnitOfWork,
        message: Layer1OperationTaskV3,
        *,
        now: datetime,
    ) -> tuple[ClassificationRun, list[dict[str, object]]]:
        extra_evidence: list[dict[str, object]] = []
        payload = None
        package_id = running.versions.context_package_id
        if package_id is not None:
            payload = unit.get_context_package_payload(running.tenant_id, package_id)
        validated = validate_context_package(
            payload,
            tenant_id=running.tenant_id,
            asset_id=running.asset_id,
            asset_version=running.asset_version,
        )
        already = running.expanded_retrieval_id is not None
        if (
            needs_expanded_retrieval(
                already_expanded=already,
                context_usable=validated.outcome == "OK",
                claims=claims,
            )
            and self._retriever is not None
        ):
            access = AccessContext(
                environment_id=message.environment_id,
                tenant_id=running.tenant_id,
                actor_id=running.initiated_by,
                correlation_id=message.correlation_id,
            )
            query = " ".join(str(claim.get("proposed_value") or "") for claim in claims[:8])
            package = self._retriever.execute(
                RetrieveContextRequest(
                    target_asset_id=running.asset_id,
                    target_asset_version=running.asset_version,
                    query=query or None,
                ),
                context=access,
            )
            running = running.with_expanded_retrieval(package.retrieval_id, now=now)
            validated = validate_context_package(
                package.model_dump(mode="json"),
                tenant_id=running.tenant_id,
                asset_id=running.asset_id,
                asset_version=running.asset_version,
            )
        if validated.outcome != "OK":
            return (
                running.mark_degraded(
                    now=now,
                    effective_mode=ClassificationMode.RULE_GLOSSARY,
                    error_code=validated.error_code,
                ),
                extra_evidence,
            )
        links = link_evidence_to_claims(claims, validated.evidence)
        apply_document_scores(claims, links)
        for claim_id, evidence_id, _score in links:
            extra_evidence.append(
                {
                    "claim_id": claim_id,
                    "evidence_id": evidence_id,
                    "evidence_kind": "CONTEXT_CHUNK",
                    "support_note": "F004 context evidence",
                }
            )
        if validated.injection_as_data:
            for claim in claims:
                if str(claim.get("verification_status")) == "VERIFIED":
                    claim["verification_status"] = ClaimVerificationStatus.PROPOSED.value
        return running, extra_evidence

    def _apply_glossary(
        self,
        running: ClassificationRun,
        metadata: CanonicalMetadataLike,
        claims: list[dict[str, object]],
        *,
        now: datetime,
    ) -> tuple[
        ClassificationRun,
        list[dict[str, object]],
        list[dict[str, object]],
        list[dict[str, object]],
    ]:
        extra_claims: list[dict[str, object]] = []
        extra_evidence: list[dict[str, object]] = []
        records: list[dict[str, object]] = []
        try:
            if self._glossary is None:
                raise OSError("glossary snapshot is not configured")
            snapshot = self._glossary.load()
        except (OSError, ValueError, KeyError, TypeError):
            degraded = running.mark_degraded(
                now=now,
                effective_mode=ClassificationMode.RULE_ONLY,
                error_code=Layer1V5ErrorCode.GLOSSARY_UNAVAILABLE.value,
            )
            return degraded, extra_claims, extra_evidence, records
        asset_type = _asset_type_name(metadata)
        typed_queries: list[tuple[str, tuple[str, ...] | None]] = [
            (str(claim["proposed_value"]), None) for claim in claims
        ]
        typed_queries.extend(
            (field.name, ("PII_CATEGORY",)) for field in fields_from_metadata(metadata)
        )
        identity_values = _identity_texts(metadata)
        if identity_values:
            typed_queries.append((identity_values[0], ("DOMAIN",)))
            if len(identity_values) >= 3:
                typed_queries.append((identity_values[2], ("ENTITY", "CONCEPT")))
        accepted_domains: list[str] = []
        seen_terms: set[str] = set()
        for query, kinds in typed_queries:
            candidate = match_query(query, snapshot, asset_type=asset_type, kinds=kinds)
            records.append(_candidate_record(running.id, candidate, index=len(records)))
            if not candidate.mapped or candidate.term_id is None:
                continue
            if candidate.kind == "DOMAIN":
                accepted_domains.append(candidate.term_id)
            self._attach_or_add(
                claims,
                extra_claims,
                extra_evidence,
                candidate,
                running=running,
                blocked=False,
                now=now,
                seen_terms=seen_terms,
            )
        for query, kinds in _inferred_queries(accepted_domains, claims):
            candidate = match_query(query, snapshot, asset_type=asset_type, kinds=kinds)
            records.append(_candidate_record(running.id, candidate, index=len(records)))
            if candidate.mapped:
                self._attach_or_add(
                    claims,
                    extra_claims,
                    extra_evidence,
                    candidate,
                    running=running,
                    blocked=False,
                    now=now,
                    seen_terms=seen_terms,
                )
        return running, extra_claims, extra_evidence, records

    def _attach_or_add(
        self,
        claims: list[dict[str, object]],
        extra_claims: list[dict[str, object]],
        extra_evidence: list[dict[str, object]],
        candidate: GlossaryCandidate,
        *,
        running: ClassificationRun,
        blocked: bool,
        now: datetime,
        seen_terms: set[str],
    ) -> None:
        if candidate.term_id is None or candidate.term_id in seen_terms:
            return
        glossary_score = round(0.25 * candidate.match_score, 4)
        existing = _existing_claim(claims, extra_claims, candidate)
        if existing is not None:
            existing["term_id"] = candidate.term_id
            existing["term_version"] = candidate.term_version
            existing["method"] = "GLOSSARY"
            existing["proposed_value"] = candidate.term_name
            breakdown = dict(existing["confidence_breakdown"])  # type: ignore[arg-type]
            breakdown["glossary"] = glossary_score
            existing["confidence_breakdown"] = breakdown
            existing["confidence"] = round(float(existing["confidence"]) + glossary_score, 4)
            extra_evidence.append(
                {
                    "claim_id": existing["claim_id"],
                    "evidence_id": candidate.term_id,
                    "evidence_kind": "GLOSSARY_TERM",
                    "support_note": candidate.explanation,
                }
            )
            seen_terms.add(candidate.term_id)
            return
        if candidate.claim_type in {"DOMAIN", "BUSINESS_CONCEPT", "BUSINESS_ENTITY", "SENSITIVITY"}:
            claim_id = uuid5(_GLOSSARY_NAMESPACE, f"{running.id}:{candidate.term_id}")
            extra_claims.append(
                {
                    "claim_id": claim_id,
                    "asset_id": running.asset_id,
                    "asset_version": running.asset_version,
                    "target_level": "ASSET",
                    "target_field_path": None,
                    "claim_type": candidate.claim_type,
                    "proposed_value": candidate.term_name,
                    "term_id": candidate.term_id,
                    "term_version": candidate.term_version,
                    "method": "GLOSSARY",
                    "confidence": glossary_score,
                    "confidence_breakdown": {
                        "rule": 0.0,
                        "glossary": glossary_score,
                        "document": 0.0,
                        "llm_self": 0.0,
                        "cap_applied": None,
                    },
                    "conflict_severity": "NONE",
                    "verification_status": (
                        ClaimVerificationStatus.BLOCKED.value
                        if blocked
                        else ClaimVerificationStatus.PROPOSED.value
                    ),
                    "explanation": candidate.explanation,
                    "input_fingerprint": running.input_fingerprint,
                    "created_at": now,
                }
            )
            extra_evidence.append(
                {
                    "claim_id": claim_id,
                    "evidence_id": candidate.term_id,
                    "evidence_kind": "GLOSSARY_TERM",
                    "support_note": candidate.explanation,
                }
            )
            seen_terms.add(candidate.term_id)


def _existing_llm_target(
    claims: list[dict[str, object]],
    extra_claims: list[dict[str, object]],
    claim_type: str,
    field_path: str | None,
) -> dict[str, object] | None:
    for claim in (*claims, *extra_claims):
        if claim["claim_type"] != claim_type:
            continue
        if str(claim.get("target_field_path") or "") == str(field_path or ""):
            return claim
    return None


def _existing_claim(
    claims: list[dict[str, object]],
    extra_claims: list[dict[str, object]],
    candidate: GlossaryCandidate,
) -> dict[str, object] | None:
    pool = (*claims, *extra_claims)
    if candidate.claim_type == "PII":
        for claim in pool:
            if claim["claim_type"] != "PII":
                continue
            proposed = str(claim.get("proposed_value")).casefold()
            if proposed == str(candidate.term_name or "").casefold():
                return claim
            if str(claim.get("target_field_path")) == candidate.query_text:
                return claim
        return None
    for claim in pool:
        if claim["claim_type"] == candidate.claim_type and claim["target_level"] == "ASSET":
            return claim
    return None


def _candidate_record(
    run_id: UUID, candidate: GlossaryCandidate, *, index: int
) -> dict[str, object]:
    return {
        "id": uuid5(_GLOSSARY_NAMESPACE, f"{run_id}:{index}:{candidate.query_text}"),
        "term_id": candidate.term_id,
        "term_name": candidate.term_name,
        "term_version": candidate.term_version,
        "match_method": candidate.match_method,
        "match_score": candidate.match_score,
        "constraint_status": candidate.constraint_status,
        "snapshot_version": candidate.snapshot_version,
        "unmapped_text": candidate.unmapped_text,
    }


def _inferred_queries(
    accepted_domains: list[str], claims: list[dict[str, object]]
) -> tuple[tuple[str, tuple[str, ...]], ...]:
    queries: list[tuple[str, tuple[str, ...]]] = []
    if "term.domain.hr" in accepted_domains or any(
        str(claim.get("proposed_value")) in {"employee identifier", "payroll salary scale"}
        or str(claim.get("target_field_path")) in {"ma_nv", "hsl", "bhxh"}
        for claim in claims
    ):
        queries.extend(
            (
                ("HR", ("DOMAIN",)),
                ("Payroll", ("CONCEPT",)),
                ("Employee Compensation Record", ("ENTITY",)),
            )
        )
    if "term.domain.customer" in accepted_domains or any(
        str(claim.get("proposed_value")) in {"customer identifier", "personal name"}
        for claim in claims
    ):
        queries.extend(
            (
                ("Customer", ("DOMAIN",)),
                ("Customer Profile", ("CONCEPT",)),
            )
        )
    return tuple(queries)
