"""Pointer-only M04 adapter; this module never calculates RRF."""

from ..application.ports import AdaptedBatch
from ..domain import Assertion, CanonicalEvidence, EvidenceIdentity, RedactionAddress, SupportLink
from ..domain.errors import CompositionError, ReasonCode
from ..public.v1.request import ComposeEvidenceRequestV1, PlannedBranchOutcomeV1
from .m02_plan import binding_values


def adapt_m04(request: ComposeEvidenceRequestV1, outcome: PlannedBranchOutcomeV1) -> AdaptedBatch:
    result = outcome.result or {}
    fusion = result.get("fusion")
    if outcome.modality == "HYBRID" and (
        not fusion
        or fusion.get("owner") != "L4_M04_RRF_V1"
        or fusion.get("k") != 60
        or fusion.get("applied_once") is not True
    ):
        raise CompositionError(ReasonCode.INTEGRITY_REJECTED)
    org, scope, manifest_id, manifest_version, manifest_checksum = binding_values(request, outcome)
    evidence: list[CanonicalEvidence] = []
    assertions: list[Assertion] = []
    links: list[SupportLink] = []
    redactions: list[RedactionAddress] = []
    for candidate in result.get("candidates", []):
        citation = candidate.get("citation", {})
        identity = EvidenceIdentity(
            organization_id=org,
            scope_key=scope,
            manifest_id=manifest_id,
            manifest_version=manifest_version,
            manifest_checksum=manifest_checksum,
            artifact_id=candidate["artifact_id"],
            artifact_version=candidate["artifact_version"],
            artifact_checksum=candidate["artifact_checksum"],
            evidence_kind="SEMANTIC_CHUNK",
            public_id=candidate["chunk_id"],
            public_version=candidate["chunk_version"],
            public_checksum=citation["citation_checksum"],
            discriminator=(("profile_root", candidate["profile_root"]),),
        )
        payload = {
            key: candidate.get(key)
            for key in (
                "profile_root",
                "lexical_rank",
                "lexical_score",
                "dense_rank",
                "dense_score",
                "fused_rank",
                "fused_score",
                "fusion_owner",
                "hydration_status",
                "citation",
            )
        }
        item = CanonicalEvidence(
            identity,
            outcome.step_id,
            outcome.ordinal,
            outcome.binding_ref,
            candidate.get("classification", "INTERNAL"),
            payload,
        )
        assertion = Assertion(
            step_id=outcome.step_id,
            binding_ref=outcome.binding_ref,
            claim_kind="SEMANTIC_RELEVANCE",
            subject_id=candidate["chunk_id"],
            predicate="is_relevant_context",
            statement="Pointer-only semantic candidate is relevant context.",
            wording_strength="RELEVANCE_ONLY",
            support_ids=(),
            lineage_completeness="NOT_APPLICABLE",
        )
        evidence.append(item)
        redactions.append(
            RedactionAddress(
                "EVIDENCE",
                item.evidence_id,
                "/payload",
                candidate.get("classification", "INTERNAL"),
                request.authorization.obligation_codes[0]
                if request.authorization.obligation_codes
                else None,
            )
        )
        assertions.append(assertion)
        links.append(SupportLink(assertion.assertion_id, item.evidence_id, "CONTEXT_ONLY"))
    return AdaptedBatch(
        outcome.step_id, tuple(evidence), tuple(assertions), tuple(links), tuple(redactions),
        warning_codes=tuple(result.get("warning_codes", ())),
        successful=outcome.status in {"SUCCEEDED", "NO_MATCH"},
        completed_empty=outcome.status == "NO_MATCH",
    )


__all__ = ["adapt_m04"]
