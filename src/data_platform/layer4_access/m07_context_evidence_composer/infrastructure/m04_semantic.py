"""M04 adapter; this module never calculates RRF and never fetches content.

A ``POINTER_ONLY`` candidate is relevance context only. A ``HYDRATED`` candidate carries the
owner-published masked source spans of its exact citation map (L3-M02 chunk content): it becomes a
``DOCUMENT_STATEMENT`` that quotes those spans verbatim (generated labels are never quoted). The
locators are code-point spans of the masked chunk rendering plus the source element references;
the original page/line is not published, so the quotation's lineage is ``PARTIAL`` with
``SOURCE_PAGE_LOCATOR_UNAVAILABLE`` (a narrower, honestly labelled answer).
"""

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
                "document_id",
                "document_type",
                "content",
            )
            if candidate.get(key) is not None
        }
        item = CanonicalEvidence(
            identity,
            outcome.step_id,
            outcome.ordinal,
            outcome.binding_ref,
            candidate.get("classification", "INTERNAL"),
            payload,
        )
        quote = _quotation(candidate)
        if quote is not None:
            assertion = Assertion(
                step_id=outcome.step_id,
                binding_ref=outcome.binding_ref,
                claim_kind="DOCUMENT_STATEMENT",
                subject_id=candidate["chunk_id"],
                predicate="document_states",
                statement=quote,
                wording_strength="FACTUAL",
                support_ids=(item.evidence_id,),
                lineage_completeness="PARTIAL",
                gap_codes=("SOURCE_PAGE_LOCATOR_UNAVAILABLE",),
            )
            role = "PROVES"
        else:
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
            role = "CONTEXT_ONLY"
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
        links.append(SupportLink(assertion.assertion_id, item.evidence_id, role))
    return AdaptedBatch(
        outcome.step_id,
        tuple(evidence),
        tuple(assertions),
        tuple(links),
        tuple(redactions),
        warning_codes=tuple(result.get("warning_codes", ())),
        successful=outcome.status in {"SUCCEEDED", "NO_MATCH"},
        completed_empty=outcome.status == "NO_MATCH",
    )


_MAX_QUOTE = 1000
_ELLIPSIS = " … "
_SEPARATOR_GAP = 2


def _quotation(candidate: dict[str, object]) -> str | None:
    """Verbatim quote of the hydrated source spans, bound to the hit's citation checksum."""
    content = candidate.get("content")
    citation = candidate.get("citation")
    if (
        candidate.get("hydration_status") != "HYDRATED"
        or not isinstance(content, dict)
        or not isinstance(citation, dict)
        or content.get("citation_checksum") != citation.get("citation_checksum")
    ):
        return None
    parts: list[str] = []
    previous_end: int | None = None
    for segment in content.get("segments") or ():
        if segment.get("kind") not in {"SOURCE", "MASK_TOKEN"} or not segment.get("text"):
            return None  # only owner-published source spans may be quoted
        if previous_end is not None and segment["start_cp"] != previous_end:
            # A one/two code-point gap is a generated separator (line break): join with a space;
            # a wider gap skips rendered text, which the quote marks with an ellipsis.
            gap = segment["start_cp"] - previous_end
            parts.append(" " if gap <= _SEPARATOR_GAP else _ELLIPSIS)
        parts.append(str(segment["text"]))
        previous_end = segment["end_cp_exclusive"]
    quote = " ".join("".join(parts).split())
    if not quote:
        return None
    if len(quote) > _MAX_QUOTE or content.get("truncated"):
        quote = quote[: _MAX_QUOTE - 1].rstrip() + "…"
    return quote


__all__ = ["adapt_m04"]
