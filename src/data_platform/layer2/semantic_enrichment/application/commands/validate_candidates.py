"""Apply schema, taxonomy, evidence and confidence gates."""

from data_platform.layer2.semantic_enrichment.domain.confidence import decide
from data_platform.layer2.semantic_enrichment.domain.subjects import ValueState

from ..models import CandidateDecision, CandidateProposal


class ValidateCandidates:
    def __call__(
        self,
        candidates: tuple[CandidateProposal, ...],
        *,
        allowed_schemas: frozenset[str],
        allowed_taxonomy: frozenset[str],
        promotion_valid: bool,
    ) -> tuple[CandidateDecision, ...]:
        if len(candidates) > 100:
            raise ValueError("candidate work unit exceeds 100")
        decisions: list[CandidateDecision] = []
        for candidate in candidates:
            reasons: list[str] = []
            if candidate.schema_code not in allowed_schemas:
                reasons.append("UNSUPPORTED_SEMANTIC_SCHEMA")
            if candidate.taxonomy_code not in allowed_taxonomy:
                reasons.append("INVALID_TAXONOMY")
            evidence_ids = [item.evidence_id for item in candidate.evidence]
            if not evidence_ids or len(evidence_ids) != len(set(evidence_ids)):
                reasons.append("INVALID_EVIDENCE")
            if any(
                item.organization_id != candidate.subject.organization_id
                for item in candidate.evidence
            ):
                reasons.append("ORGANIZATION_MISMATCH")
            coverage = 10000 if evidence_ids else 0
            if candidate.value.state == ValueState.VALID and coverage != 10000:
                reasons.append("INSUFFICIENT_SUPPORT")
            disposition = decide(
                candidate.confidence,
                support_coverage_bp=coverage,
                hard_failure=bool(reasons),
                promotion_valid=promotion_valid,
            )
            decisions.append(
                CandidateDecision(
                    candidate,
                    disposition,
                    tuple(sorted(set(reasons))),
                    coverage,
                )
            )
        return tuple(decisions)


__all__ = ["ValidateCandidates"]
