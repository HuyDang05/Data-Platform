"""M06 verified-lineage adapter; missing locators remain explicit gaps."""

from ..application.ports import AdaptedBatch
from ..domain import CanonicalEvidence, EvidenceIdentity, RedactionAddress
from ..public.v1.request import ComposeEvidenceRequestV1, PlannedBranchOutcomeV1
from .m02_plan import binding_values


def adapt_m06(request: ComposeEvidenceRequestV1, outcome: PlannedBranchOutcomeV1) -> AdaptedBatch:
    result = outcome.result or {}
    org, scope, manifest_id, manifest_version, manifest_checksum = binding_values(request, outcome)
    evidence: list[CanonicalEvidence] = []
    redactions: list[RedactionAddress] = []
    warnings: set[str] = set()
    for chain in result.get("chains", []):
        anchor = chain.get("anchor", {})
        checksum = anchor.get("checksum", outcome.producer_contract_checksum)
        identity = EvidenceIdentity(
            org,
            scope,
            manifest_id,
            manifest_version,
            manifest_checksum,
            anchor.get("public_id", "lineage-anchor"),
            anchor.get("version", 1),
            checksum,
            "LINEAGE_CHAIN",
            chain["chain_id"],
            1,
            checksum,
            (("claim_kind", chain.get("claim_kind", "UNKNOWN")),),
        )
        item = CanonicalEvidence(
                identity,
                outcome.step_id,
                outcome.ordinal,
                outcome.binding_ref,
                "INTERNAL",
                dict(chain),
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
        if chain.get("completeness") != "COMPLETE":
            warnings.add("L4-M07-LINEAGE-INCOMPLETE")
    return AdaptedBatch(
        outcome.step_id,
        tuple(evidence),
        redaction_addresses=tuple(redactions),
        warning_codes=tuple(sorted(warnings)),
        successful=outcome.status in {"SUCCEEDED_COMPLETE", "SUCCEEDED_PARTIAL", "NOT_FOUND"},
        completed_empty=outcome.status == "NOT_FOUND",
    )


__all__ = ["adapt_m06"]
