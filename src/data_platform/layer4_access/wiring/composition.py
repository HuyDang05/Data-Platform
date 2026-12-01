"""M01 ``ComposerPort`` over the real L4-M07 context and evidence composer.

M07 receives the plan, the M08 authorization and every step's public producer result, and
returns the composed context (deduplicated evidence, assertions with per-evidence lineage,
conflicts). The context is projected into the M01 governed-response shape:

* one ``FACT`` result per assertion, carrying its statement, typed value, wording strength,
  lineage completeness and gaps, and pointing at its own evidence plus the lineage chains traced
  for that evidence;
* one ``FACT`` result per admitted structured item that produced no assertion (e.g. an entity
  whose curated attributes are empty), so a found record is never silently dropped;
* the content status of M07 verbatim (``PARTIAL`` when only optional-gap lineage supports it).

Locators are never invented: curated items publish none, so they carry no citations. A document
quotation (hydrated chunk) carries one ``SPAN`` citation per quoted source span: code points of
the masked chunk rendering, exactly as L3-M02 published them.
"""

from __future__ import annotations

import hashlib
import re
from typing import Any

from data_platform.layer4_access.m01_unified_access.domain.errors import DependencyUnavailable
from data_platform.layer4_access.m01_unified_access.domain.snapshots import SnapshotSet
from data_platform.layer4_access.m01_unified_access.ports.composer import Composition
from data_platform.layer4_access.m01_unified_access.ports.planner import RetrievalPlan
from data_platform.layer4_access.m01_unified_access.ports.retrievers import RetrievalOutcome
from data_platform.layer4_access.m07_context_evidence_composer.composition import (
    ContextEvidenceComposerFacade,
)
from data_platform.layer4_access.m07_context_evidence_composer.public.v1 import (
    ComposeEvidenceRequestV1,
)
from data_platform.layer4_access.m07_context_evidence_composer.public.v1.context import (
    ComposedContextV1,
)

from .grant import PlannedStep, RequestGrant
from .graph import GRAPH_CONTRACT
from .labels import EntityLabeler, label_paths, path_endpoints
from .planning import plan_of
from .retrieval import LINEAGE_CONTRACT, STRUCTURED_CONTRACT
from .semantic import SEMANTIC_CONTRACT, TEXT_MODALITIES, TextState


def _sha(label: str) -> str:
    return hashlib.sha256(label.encode()).hexdigest()


_PRODUCER = {
    "STRUCTURED": STRUCTURED_CONTRACT,
    "LINEAGE": LINEAGE_CONTRACT,
    "LEXICAL": SEMANTIC_CONTRACT,
    "DENSE": SEMANTIC_CONTRACT,
    "HYBRID": SEMANTIC_CONTRACT,
    "GRAPH": GRAPH_CONTRACT,
}
RULE_PROFILE = {"id": "l4-m07-rules", "version": 1, "checksum": _sha("l4-m07-rules:1")}
TEMPLATE_PROFILE = {"id": "l4-m07-templates", "version": 1, "checksum": _sha("l4-m07-tpl:1")}
_EVIDENCE_KIND = {
    "STRUCTURED_ITEM": "CURATED",
    "SEMANTIC_FACT": "CURATED",
    "LINEAGE_CHAIN": "LINEAGE",
    "SEMANTIC_CHUNK": "VECTOR",
    "GRAPH_RELATION": "GRAPH",
}
_SAFE_CODE = re.compile(r"[^A-Z0-9_]")
_HEX64 = re.compile(r"^[0-9a-f]{64}$")


def to_m07(value: Any) -> Any:
    """M07 spells every checksum ``sha256:<hex>``; M02/M03/M06 publish bare hex."""
    if isinstance(value, dict):
        return {
            key: (
                f"sha256:{item}"
                if (key.endswith("checksum") or key == "fingerprint")
                and isinstance(item, str)
                and _HEX64.match(item)
                else to_m07(item)
            )
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [to_m07(item) for item in value]
    return value


def _bare(value: str) -> str:
    return value.removeprefix("sha256:")


def safe_code(value: str) -> str:
    """M01 warning codes are ``^[A-Z][A-Z0-9_]{1,63}$``."""
    return _SAFE_CODE.sub("_", value.upper().replace("-", "_"))[:64]


class M07ComposerPort:
    def __init__(
        self, composer: ContextEvidenceComposerFacade, labeler: EntityLabeler | None = None
    ) -> None:
        self._composer = composer
        self._labeler = labeler

    async def compose(
        self,
        plan: RetrievalPlan,
        outcomes: tuple[RetrievalOutcome, ...],
        snapshots: SnapshotSet,
        maximum_response_bytes: int,
    ) -> Composition:
        del snapshots, maximum_response_bytes  # M01 enforces the byte budget on the response
        if not plan.branches:
            return _identity_outcome(plan)
        grant = _grant_from(plan, outcomes)
        decision = plan_of(grant)
        public_plan = decision.plan
        if public_plan is None:  # an accepted decision always carries its plan
            raise DependencyUnavailable("accepted decision has no plan")
        bindings = {binding.binding_ref: binding for binding in grant.bindings.values()}
        branch_outcomes = []
        executed_ids: list[str] = []
        for step in public_plan.steps:
            result = grant.results.get(step.step_id)
            if result is None:
                if step.modality in TEXT_MODALITIES and isinstance(grant.text, TextState):
                    # Fused into the binding's M04 request executed by its sibling text step.
                    continue
                executed_ids.append(step.step_id)  # an unexecuted step keeps M07 fail-closed
                continue
            executed_ids.append(step.step_id)
            # One M04 request serves every text modality of a binding (M04 owns RRF).
            modality = result.get("executed_mode") or step.modality
            branch_outcomes.append(
                {
                    "step_id": step.step_id,
                    "ordinal": step.ordinal,
                    "modality": modality,
                    "necessity": step.necessity,
                    "on_failure": step.on_failure,
                    "binding_ref": step.binding_ref,
                    "producer_contract": _PRODUCER[modality],
                    "producer_schema_version": "1.0",
                    "producer_contract_checksum": _sha(_PRODUCER[modality]),
                    "status": result["status"],
                    "result": result,
                }
            )
        request = ComposeEvidenceRequestV1.model_validate(
            to_m07(
                {
                    "request_id": grant.context.request_id,
                    "correlation_id": grant.correlation_id,
                    "plan": {
                        "contract": public_plan.contract,
                        "schema_version": public_plan.schema_version,
                        "plan_id": public_plan.plan_id,
                        "fingerprint": public_plan.fingerprint,
                        "organization_id": public_plan.organization_id,
                        "policy": public_plan.policy.model_dump(mode="json"),
                        "step_ids": executed_ids,
                        "planner_status": "PLANNED",
                    },
                    "authorization": {
                        "principal_id": grant.context.principal_id,
                        "organization_id": grant.context.organization_id,
                        "purpose_code": grant.context.purpose,
                        "policy": public_plan.policy.model_dump(mode="json"),
                        "permitted_scope_keys": list(grant.context.scopes),
                        "obligation_codes": list(grant.context.obligation_ids),
                    },
                    "bindings": [
                        {
                            "binding_ref": binding.binding_ref,
                            "organization_id": binding.organization_id,
                            "scope_key": binding.scope_key,
                            "selector_mode": binding.selector_mode,
                            "manifest_id": binding.manifest_id,
                            "manifest_version": binding.manifest_version,
                            "manifest_checksum": binding.manifest_checksum,
                            "receipt_id": binding.receipt_id,
                            "receipt_checksum": binding.receipt_checksum,
                        }
                        for binding in bindings.values()
                    ],
                    "branch_outcomes": branch_outcomes,
                    "rule_profile": RULE_PROFILE,
                    "template_profile": TEMPLATE_PROFILE,
                    "remaining_deadline_ms": 1000,
                }
            )
        )
        composed = self._composer.compose(request)
        if composed.execution_disposition != "COMPOSED":
            code = composed.safe_error.code if composed.safe_error else "unknown"
            raise DependencyUnavailable(f"evidence composition was not possible ({code})")
        payload = project(composed, bindings)
        if self._labeler is not None and any(
            item["result_type"] == "PATH" for item in payload["results"]
        ):
            # Display codes for path endpoints (QH-ORD-…); never evidence, never fatal.
            labels = await self._labeler.labels(grant, path_endpoints(payload["results"]))
            label_paths(payload["results"], labels)
        if isinstance(grant.text, TextState) and grant.text.warnings:
            payload["warnings"] = sorted(
                {*payload["warnings"], *(safe_code(code) for code in grant.text.warnings)}
            )[:50]
        status = composed.content_status
        return Composition(
            status=status,
            payload=payload,
            result_count=len(payload["results"]),
            evidence_complete=status != "INSUFFICIENT_EVIDENCE",
            warnings=tuple(payload["warnings"]),
            evidence_partial=status == "PARTIAL",
        )


def _identity_outcome(plan: RetrievalPlan) -> Composition:
    """Nothing was retrieved: the named identity is unknown here, or names several entities."""
    status = "NEEDS_DISAMBIGUATION" if plan.needs_disambiguation else "NO_MATCH"
    warning = "L4_IDENTITY_AMBIGUOUS" if plan.needs_disambiguation else "L4_IDENTITY_NOT_FOUND"
    payload = {
        "status": status,
        "results": [],
        "evidence": [],
        "citations": [],
        "warnings": [warning],
    }
    return Composition(
        status=status, payload=payload, result_count=0, evidence_complete=True, warnings=(warning,)
    )


def _grant_from(plan: RetrievalPlan, outcomes: tuple[RetrievalOutcome, ...]) -> RequestGrant:
    del outcomes
    for branch in plan.branches:
        if isinstance(branch.opaque, PlannedStep):
            return branch.opaque.grant
    raise DependencyUnavailable("composition has no request authority")


def project(composed: ComposedContextV1, bindings: dict[str, Any]) -> dict[str, Any]:
    by_id = {item.evidence_id: item for item in composed.evidence}
    chains_for: dict[str, list[str]] = {}
    for item in composed.evidence:
        if item.kind == "LINEAGE_CHAIN":
            anchor = (item.payload.get("anchor") or {}).get("public_id")
            if anchor:
                chains_for.setdefault(anchor, []).append(item.evidence_id)
    used: set[str] = set()
    results: list[dict[str, Any]] = []
    citations: dict[str, dict[str, Any]] = {}

    def evidence_ids(support: tuple[str, ...]) -> list[str]:
        ids: list[str] = []
        for evidence_id in support:
            ids.append(evidence_id)
            item = by_id.get(evidence_id)
            if item is not None:
                ids.extend(chains_for.get(item.public_id, ()))
        return sorted(set(ids))

    for assertion in composed.assertions:
        binding = bindings[assertion.binding_ref]
        ids = evidence_ids(assertion.support_ids)
        if assertion.claim_kind in {"SEMANTIC_RELEVANCE", "DOCUMENT_STATEMENT"}:
            # The chunk evidence of this relevance claim or document quotation.
            chunks = [
                item
                for item in composed.evidence
                if item.kind == "SEMANTIC_CHUNK"
                and item.public_id == assertion.subject_id
                and item.binding_ref == assertion.binding_ref
            ]
            ids = sorted({*ids, *(item.evidence_id for item in chunks)})
            used.update(ids)
            ranking = dict(chunks[0].payload) if chunks else {}
            citation_ids: list[str] = []
            if assertion.claim_kind == "DOCUMENT_STATEMENT" and chunks:
                citation_ids = _span_citations(chunks[0], citations)
            results.append(
                {
                    "result_id": assertion.assertion_id,
                    "result_type": "CHUNK",
                    "scope_key": binding.scope_key,
                    "manifest_id": binding.manifest_id,
                    "payload": {
                        "chunk_id": assertion.subject_id,
                        "statement": assertion.statement,
                        "wording_strength": assertion.wording_strength,
                        "claim_kind": assertion.claim_kind,
                        "hydration_status": ranking.get("hydration_status", "POINTER_ONLY"),
                        "lineage_completeness": assertion.lineage_completeness,
                        "gap_codes": list(assertion.gap_codes),
                        "document_id": ranking.get("document_id"),
                        "document_type": ranking.get("document_type"),
                        "ranking": {
                            key: ranking.get(key)
                            for key in (
                                "fused_rank",
                                "fused_score",
                                "lexical_rank",
                                "lexical_score",
                                "dense_rank",
                                "dense_score",
                            )
                            if ranking.get(key) is not None
                        },
                        "citation": ranking.get("citation"),
                    },
                    "evidence_ids": ids,
                    "citation_ids": citation_ids,
                }
            )
            continue
        if assertion.claim_kind == "GRAPH_RELATION":
            edges = [
                item
                for item in composed.evidence
                if item.kind == "GRAPH_RELATION"
                and item.binding_ref == assertion.binding_ref
                and item.payload.get("relation_id") == assertion.subject_id
            ]
            ids = sorted({*ids, *(item.evidence_id for item in edges)})
            used.update(ids)
            for edge in edges:
                payload = edge.payload
                results.append(
                    {
                        "result_id": edge.evidence_id,
                        "result_type": "PATH",
                        "scope_key": binding.scope_key,
                        "manifest_id": binding.manifest_id,
                        "payload": {
                            "relation_id": payload.get("relation_id"),
                            "relation_type": payload.get("relation_type"),
                            "source": {
                                "stable_id": payload.get("source_stable_id"),
                                "entity_type": payload.get("source_type"),
                            },
                            "target": {
                                "stable_id": payload.get("target_stable_id"),
                                "entity_type": payload.get("target_type"),
                            },
                            "traversal_orientation": payload.get("traversal_orientation"),
                            "statement": assertion.statement,
                            "wording_strength": assertion.wording_strength,
                            "claim_kind": assertion.claim_kind,
                            "lineage_completeness": assertion.lineage_completeness,
                            "gap_codes": list(assertion.gap_codes),
                        },
                        "evidence_ids": [edge.evidence_id],
                    }
                )
            continue
        used.update(ids)
        results.append(
            {
                "result_id": assertion.assertion_id,
                "result_type": "FACT",
                "scope_key": binding.scope_key,
                "manifest_id": binding.manifest_id,
                "payload": {
                    "subject_id": assertion.subject_id,
                    "predicate": assertion.predicate,
                    "statement": assertion.statement,
                    "value": assertion.typed_value,
                    "wording_strength": assertion.wording_strength,
                    "claim_kind": assertion.claim_kind,
                    "lineage_completeness": assertion.lineage_completeness,
                    "gap_codes": list(assertion.gap_codes),
                    "conflict_group_ids": list(assertion.conflict_group_ids),
                },
                "evidence_ids": ids,
            }
        )
    for item in composed.evidence:
        if item.kind == "LINEAGE_CHAIN" or item.evidence_id in used:
            continue
        binding = bindings[item.binding_ref]
        ids = evidence_ids((item.evidence_id,))
        used.update(ids)
        results.append(
            {
                "result_id": item.evidence_id,
                "result_type": "FACT",
                "scope_key": binding.scope_key,
                "manifest_id": binding.manifest_id,
                "payload": {
                    "item_kind": item.kind,
                    "item_identity": item.public_id,
                    "classification": item.classification,
                    "record": item.payload,
                    # Context the answer was built on, not a claim: no assertion was admitted.
                    "statement": _context_statement(item),
                    "wording_strength": "CONTEXT_ONLY",
                    "lineage_completeness": "MISSING",
                    "gap_codes": ["NO_ASSERTION"],
                },
                "evidence_ids": ids,
            }
        )
    evidence = [
        {
            "evidence_id": item.evidence_id,
            "kind": _EVIDENCE_KIND.get(item.kind, "CURATED"),
            "artifact_id": item.artifact_id,
            "artifact_version": item.artifact_version,
            "artifact_checksum": _bare(item.artifact_checksum),
        }
        for item in composed.evidence
        if item.evidence_id in used
    ]
    return {
        "status": composed.content_status,
        "results": results[:100],
        "evidence": evidence[:500],
        "citations": list(citations.values())[:500],
        "warnings": sorted({safe_code(code) for code in composed.warning_codes})[:50],
    }


def _context_statement(item: Any) -> str:
    """A short, non-factual label for evidence returned without an admitted assertion."""
    payload = item.payload if isinstance(item.payload, dict) else {}
    entity_type = payload.get("entity_type")
    entity_id = payload.get("entity_id")
    if entity_type and entity_id:
        return f"{entity_type} {entity_id}"
    return f"{item.kind} {item.public_id}"


def _span_citations(chunk: Any, citations: dict[str, dict[str, Any]]) -> list[str]:
    """One SPAN citation per quoted source span of a hydrated chunk (owner offsets, verbatim)."""
    content = chunk.payload.get("content") or {}
    document = f"chunk:{chunk.public_id}@{chunk.public_version}"
    ids: list[str] = []
    for segment in content.get("segments") or ():
        citation_id = _sha(
            f"{chunk.evidence_id}:{segment['start_cp']}:{segment['end_cp_exclusive']}"
        )
        citations[citation_id] = {
            "citation_id": citation_id,
            "evidence_id": chunk.evidence_id,
            "locator_type": "SPAN",
            "locator": {
                "document_id": document,
                "start": segment["start_cp"],
                "end": segment["end_cp_exclusive"],
                "offset_unit": "UNICODE_CODE_POINT",
            },
        }
        ids.append(citation_id)
    return ids[:50]


__all__ = ["RULE_PROFILE", "TEMPLATE_PROFILE", "M07ComposerPort", "project", "safe_code"]
