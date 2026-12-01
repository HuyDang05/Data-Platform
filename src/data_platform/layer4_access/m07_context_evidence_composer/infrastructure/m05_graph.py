"""M05 typed graph adapter preserving original edge direction and evidence gaps."""

from ..application.ports import AdaptedBatch
from ..domain import Assertion, CanonicalEvidence, EvidenceIdentity, RedactionAddress, SupportLink
from ..public.v1.request import ComposeEvidenceRequestV1, PlannedBranchOutcomeV1
from .m02_plan import binding_values


def adapt_m05(request: ComposeEvidenceRequestV1, outcome: PlannedBranchOutcomeV1) -> AdaptedBatch:
    result = outcome.result or {}
    org, scope, manifest_id, manifest_version, manifest_checksum = binding_values(request, outcome)
    evidence: list[CanonicalEvidence] = []
    assertions: list[Assertion] = []
    links: list[SupportLink] = []
    redactions: list[RedactionAddress] = []
    warnings: set[str] = set(result.get("warning_codes", ()))
    for candidate in result.get("candidates", []):
        nodes = candidate.get("nodes", [])
        artifact = nodes[0] if nodes else {}
        for edge in candidate.get("edges", []):
            refs = tuple(edge.get("evidence_reference_ids", ()))
            identity = EvidenceIdentity(
                org,
                scope,
                manifest_id,
                manifest_version,
                manifest_checksum,
                artifact.get("artifact_id", "graph-artifact"),
                artifact.get("artifact_version") or 1,
                artifact.get("artifact_checksum", edge["relation_checksum"]),
                "GRAPH_RELATION",
                edge["relation_id"],
                edge["relation_version"],
                edge["relation_checksum"],
                (("source", edge["source_stable_id"]), ("target", edge["target_stable_id"])),
            )
            item = CanonicalEvidence(
                identity,
                outcome.step_id,
                outcome.ordinal,
                outcome.binding_ref,
                "INTERNAL",
                {**edge, "evidence_reference_ids": refs},
            )
            has_support = bool(refs)
            assertion = Assertion(
                step_id=outcome.step_id,
                binding_ref=outcome.binding_ref,
                claim_kind="GRAPH_RELATION",
                # The claim is about this one stored edge: two edges of the same type from the
                # same source (a customer with two orders) are two claims, never a conflict.
                subject_id=edge["relation_id"],
                predicate=edge["relation_type"],
                statement=(
                    f"{edge.get('source_type', 'ENTITY')} {edge['source_stable_id']} "
                    f"{edge['relation_type']} "
                    f"{edge.get('target_type', 'ENTITY')} {edge['target_stable_id']}"
                    + ("" if has_support else " (edge evidence not published)")
                ),
                wording_strength="FACTUAL" if has_support else "GAP_ONLY",
                support_ids=(item.evidence_id,) if has_support else (),
                lineage_completeness="COMPLETE" if has_support else "MISSING",
                gap_codes=() if has_support else ("EDGE_EVIDENCE_MISSING",),
            )
            evidence.append(item)
            redactions.append(
                RedactionAddress(
                    "EVIDENCE",
                    item.evidence_id,
                    "/payload",
                    "INTERNAL",
                    request.authorization.obligation_codes[0]
                    if request.authorization.obligation_codes
                    else None,
                )
            )
            assertions.append(assertion)
            links.append(
                SupportLink(
                    assertion.assertion_id,
                    item.evidence_id,
                    "PROVES" if has_support else "CONTEXT_ONLY",
                )
            )
            if not has_support:
                warnings.add("L4-M07-EDGE-EVIDENCE-MISSING")
    return AdaptedBatch(
        outcome.step_id,
        tuple(evidence),
        tuple(assertions),
        tuple(links),
        tuple(redactions),
        warning_codes=tuple(sorted(warnings)),
        successful=outcome.status in {"SUCCEEDED", "NO_MATCH"},
        completed_empty=outcome.status == "NO_MATCH",
    )


__all__ = ["adapt_m05"]
