"""Adapter for the public M03 structured-result V1 payload."""

from __future__ import annotations

from ..application.ports import AdaptedBatch
from ..domain import Assertion, CanonicalEvidence, EvidenceIdentity, RedactionAddress, SupportLink
from ..domain.assertions import render_statement
from ..public.v1.request import ComposeEvidenceRequestV1, PlannedBranchOutcomeV1
from .m02_plan import binding_values


def _display(value: object) -> object:
    """The plain value of a curated normalized value (``{kind, value, currency, ...}``).

    Only the statement text is simplified; the typed value stays exact for redaction/POST.
    """
    if not isinstance(value, dict) or "kind" not in value:
        return value
    if value.get("value") is not None:
        suffix = value.get("currency") or value.get("unit")
        return f"{value['value']} {suffix}" if suffix else value["value"]
    if value.get("entries"):
        return {key: _display(item) for key, item in value["entries"].items()}
    if value.get("items"):
        return [_display(item) for item in value["items"]]
    return None


def adapt_m03(request: ComposeEvidenceRequestV1, outcome: PlannedBranchOutcomeV1) -> AdaptedBatch:
    result = outcome.result or {}
    org, scope, manifest_id, manifest_version, manifest_checksum = binding_values(request, outcome)
    evidence: list[CanonicalEvidence] = []
    assertions: list[Assertion] = []
    links: list[SupportLink] = []
    redactions: list[RedactionAddress] = []
    for hit in result.get("hits", []):
        if hit.get("organization_id") != org or hit.get("scope_key") != scope:
            continue
        if (
            hit.get("manifest_id") != manifest_id
            or hit.get("manifest_version") != manifest_version
            or hit.get("manifest_checksum") != manifest_checksum
        ):
            continue
        payload = dict(hit.get("payload", {}))
        # The M03 result carries a classification object {level, binding_ref}.
        raw_classification = hit.get("classification", "INTERNAL")
        classification = (
            raw_classification.get("level", "INTERNAL")
            if isinstance(raw_classification, dict)
            else raw_classification
        )
        kind = "SEMANTIC_FACT" if hit.get("item_kind") == "SEMANTIC_FACT" else "STRUCTURED_ITEM"
        identity = EvidenceIdentity(
            organization_id=org,
            scope_key=scope,
            manifest_id=manifest_id,
            manifest_version=manifest_version,
            manifest_checksum=manifest_checksum,
            artifact_id=hit["artifact_id"],
            artifact_version=hit["artifact_version"],
            artifact_checksum=hit["artifact_checksum"],
            evidence_kind=kind,
            public_id=hit["item_identity"],
            public_version=hit["item_version"],
            public_checksum=hit["item_checksum"],
            discriminator=(("item_kind", hit["item_kind"]),),
        )
        item = CanonicalEvidence(
            identity=identity,
            step_id=outcome.step_id,
            step_ordinal=outcome.ordinal,
            binding_ref=outcome.binding_ref,
            classification=classification,
            payload=payload,
        )
        evidence.append(item)
        redactions.append(
            RedactionAddress(
                "EVIDENCE",
                item.evidence_id,
                "/payload",
                classification,
                request.authorization.obligation_codes[0]
                if request.authorization.obligation_codes
                else None,
            )
        )
        candidates: list[tuple[str, object, str]] = []
        if hit.get("item_kind") == "SEMANTIC_FACT" and payload.get("disposition") == "ACCEPTED":
            candidates.append(
                (payload["fact_key"], payload.get("value"), payload["subject_ids"][0])
            )
        for predicate, field in (payload.get("fields") or payload.get("attributes") or {}).items():
            if field.get("state") == "VALID":
                candidates.append((predicate, field.get("value"), hit["item_identity"]))
        for predicate, value, subject in candidates:
            try:
                statement, strength = render_statement(predicate, _display(value))
            except ValueError:
                continue
            assertion = Assertion(
                step_id=outcome.step_id,
                binding_ref=outcome.binding_ref,
                claim_kind="ACCEPTED_FACT" if kind == "SEMANTIC_FACT" else "STRUCTURED_FIELD",
                subject_id=subject,
                predicate=predicate,
                statement=statement,
                wording_strength=strength,
                typed_value=value,
                support_ids=(item.evidence_id,),
                lineage_completeness="MISSING",
                gap_codes=("LINEAGE_REQUIRED",),
            )
            assertions.append(assertion)
            links.append(SupportLink(assertion.assertion_id, item.evidence_id, "PROVES"))
            redactions.append(
                RedactionAddress(
                    "ASSERTION",
                    assertion.assertion_id,
                    "/typed_value",
                    classification,
                    request.authorization.obligation_codes[0]
                    if request.authorization.obligation_codes
                    else None,
                )
            )
    return AdaptedBatch(
        step_id=outcome.step_id,
        evidence=tuple(evidence),
        assertions=tuple(assertions),
        support_links=tuple(links),
        redaction_addresses=tuple(redactions),
        successful=outcome.status in {"SUCCEEDED", "NO_MATCH_IN_AUTHORIZED_SNAPSHOT"},
        completed_empty=outcome.status == "NO_MATCH_IN_AUTHORIZED_SNAPSHOT",
    )


__all__ = ["adapt_m03"]
