"""Deterministic, stateless M07 composition use case."""

from __future__ import annotations

import re
from dataclasses import asdict, replace
from typing import Any, cast

from ..domain import (
    ConflictGroup,
    DecisionInputs,
    decide,
    deduplicate,
    namespaced_sha256,
    validate_support,
)
from ..domain.assertions import Assertion
from ..public.v1.common import Classification, SafeErrorV1
from ..public.v1.context import (
    AssertionV1,
    ComposedContextV1,
    ConflictV1,
    ContentStatus,
    EvidenceKind,
    EvidenceV1,
    ExecutionDisposition,
    RedactionAddressV1,
    SupportLinkV1,
)
from ..public.v1.request import ComposeEvidenceRequestV1
from .ports import AdaptedBatch

_SUCCESS = {
    "SUCCEEDED",
    "SUCCEEDED_COMPLETE",
    "SUCCEEDED_PARTIAL",
    "NO_MATCH_IN_AUTHORIZED_SNAPSHOT",
    "NO_MATCH",
    "NOT_FOUND",
}


class ComposeEvidence:
    """Compose already-authorized public results without fetching or persisting."""

    def compose(
        self,
        request: ComposeEvidenceRequestV1,
        batches: tuple[AdaptedBatch, ...],
    ) -> ComposedContextV1:
        outcomes = {item.step_id: item for item in request.branch_outcomes}
        required_blocked = any(
            item.necessity == "REQUIRED" and item.status not in _SUCCESS
            for item in request.branch_outcomes
        ) or bool(set(request.plan.step_ids) - set(outcomes))
        optional_degraded = any(
            item.necessity == "OPTIONAL" and item.status not in _SUCCESS
            for item in request.branch_outcomes
        )
        evidence = deduplicate(item for batch in batches for item in batch.evidence)
        original_assertions = tuple(item for batch in batches for item in batch.assertions)
        assertions_without_conflicts: tuple[Assertion, ...] = tuple(
            _with_lineage(item, evidence, lineage_planned=_lineage_planned(request))
            for item in original_assertions
        )
        grouped: dict[tuple[str, str, str], list[Assertion]] = {}
        for item in assertions_without_conflicts:
            grouped.setdefault((item.binding_ref, item.subject_id, item.predicate), []).append(item)
        conflicts: list[ConflictGroup] = []
        conflict_by_assertion: dict[str, list[str]] = {}
        for (binding_ref, subject_id, predicate), group in grouped.items():
            values = {
                namespaced_sha256("data-platform.l4.m07.typed-value.v1", item.typed_value)
                for item in group
            }
            evidence_ids = tuple(
                sorted({evidence_id for item in group for evidence_id in item.support_ids})
            )
            if len(group) < 2 or len(values) < 2 or len(evidence_ids) < 2:
                continue
            conflict = ConflictGroup(
                binding_ref=binding_ref,
                subject_id=subject_id,
                predicate=predicate,
                reason="VALUE_MISMATCH",
                material=True,
                assertion_ids=tuple(sorted(item.assertion_id for item in group)),
                evidence_ids=evidence_ids,
            )
            conflicts.append(conflict)
            for item in group:
                conflict_by_assertion.setdefault(item.assertion_id, []).append(conflict.conflict_id)
        assertions = tuple(
            replace(
                item,
                conflict_group_ids=tuple(sorted(conflict_by_assertion.get(item.assertion_id, ()))),
            )
            for item in assertions_without_conflicts
        )
        assertion_ids = {
            old.assertion_id: new.assertion_id
            for old, new in zip(original_assertions, assertions, strict=True)
        }
        links = tuple(
            replace(item, assertion_id=assertion_ids.get(item.assertion_id, item.assertion_id))
            for batch in batches
            for item in batch.support_links
        )
        validate_support(evidence, assertions, links)
        supported_ids = {link.assertion_id for link in links if link.role == "PROVES"}
        fully_supported = any(
            item.assertion_id in supported_ids
            and item.lineage_completeness in {"COMPLETE", "NOT_APPLICABLE"}
            for item in assertions
        )
        # AC08: a PARTIAL chain (only optional links missing, per the M06 claim rule) supports a
        # narrower claim; the content is then PARTIAL, never ANSWERED.
        partially_supported = any(
            item.assertion_id in supported_ids and item.lineage_completeness == "PARTIAL"
            for item in assertions
        )
        content_status, disposition = decide(
            DecisionInputs(
                required_blocked=required_blocked,
                ambiguous=request.plan.planner_status == "NEEDS_DISAMBIGUATION",
                any_admissible=bool(evidence),
                any_supported=fully_supported or partially_supported,
                optional_degraded=optional_degraded
                or (partially_supported and not fully_supported),
            )
        )
        warnings = tuple(
            sorted({_own_warning(code) for batch in batches for code in batch.warning_codes})
        )
        error: SafeErrorV1 | None = None
        if disposition != "COMPOSED":
            evidence = ()
            assertions = ()
            links = ()
            warnings = ()
            error = SafeErrorV1(
                code="L4-M07-REQUIRED-DEPENDENCY-BLOCKED",
                retryable=True,
                owner_category="L4_M07",
            )
        public_evidence = tuple(
            EvidenceV1(
                evidence_id=item.evidence_id,
                kind=cast(EvidenceKind, item.identity.evidence_kind),
                step_id=item.step_id,
                step_ordinal=item.step_ordinal,
                binding_ref=item.binding_ref,
                public_id=item.identity.public_id,
                public_version=item.identity.public_version,
                public_checksum=item.identity.public_checksum,
                artifact_id=item.identity.artifact_id,
                artifact_version=item.identity.artifact_version,
                artifact_checksum=item.identity.artifact_checksum,
                classification=cast(Classification, item.classification),
                payload=item.payload,
            )
            for item in evidence
        )
        public_assertions = tuple(
            AssertionV1(assertion_id=item.assertion_id, **asdict(item)) for item in assertions
        )
        public_links = tuple(SupportLinkV1(**asdict(item)) for item in links)
        public_conflicts = tuple(
            ConflictV1(conflict_id=item.conflict_id, **asdict(item)) for item in conflicts
        )
        redactions = (
            tuple(
                RedactionAddressV1(
                    address_id=replace(
                        item,
                        target_id=assertion_ids.get(item.target_id, item.target_id),
                    ).address_id,
                    **asdict(
                        replace(
                            item,
                            target_id=assertion_ids.get(item.target_id, item.target_id),
                        )
                    ),
                )
                for batch in batches
                for item in batch.redaction_addresses
            )
            if disposition == "COMPOSED"
            else ()
        )
        fingerprint_payload = {
            "request_id": request.request_id,
            "plan_id": request.plan.plan_id,
            "policy": request.authorization.policy.model_dump(mode="json"),
            "bindings": [item.model_dump(mode="json") for item in request.bindings],
            "content_status": content_status,
            "execution_disposition": disposition,
            "evidence": [item.model_dump(mode="json") for item in public_evidence],
            "assertions": [item.model_dump(mode="json") for item in public_assertions],
            "support_links": [item.model_dump(mode="json") for item in public_links],
            "conflicts": [item.model_dump(mode="json") for item in public_conflicts],
            "warnings": warnings,
        }
        return ComposedContextV1(
            request_id=request.request_id,
            correlation_id=request.correlation_id,
            plan_id=request.plan.plan_id,
            policy=request.authorization.policy,
            bindings=request.bindings,
            rule_profile=request.rule_profile,
            template_profile=request.template_profile,
            content_status=cast(ContentStatus, content_status),
            execution_disposition=cast(ExecutionDisposition, disposition),
            evidence=public_evidence,
            assertions=public_assertions,
            support_links=public_links,
            conflicts=public_conflicts,
            redaction_addresses=redactions,
            warning_codes=warnings,
            safe_error=error,
            output_fingerprint=namespaced_sha256(
                "data-platform.l4.m07.composed-context.v1", fingerprint_payload
            ),
        )


_LINEAGE_RANK = {"COMPLETE": 3, "PARTIAL": 2, "MISSING": 1}


def _lineage_planned(request: ComposeEvidenceRequestV1) -> bool:
    return any(item.modality == "LINEAGE" for item in request.branch_outcomes)


def _own_warning(code: str) -> str:
    """M07 publishes only its own namespace; producer warnings are relayed, never dropped.

    ``L4-M05-EDGE-EVIDENCE-GAP`` becomes ``L4-M07-UPSTREAM-M05-EDGE-EVIDENCE-GAP``.
    """
    if code.startswith("L4-M07-"):
        return code
    relayed = re.sub(r"[^A-Z0-9-]", "-", code.upper().removeprefix("L4-"))
    return f"L4-M07-UPSTREAM-{relayed}"[:128]


def _with_lineage(
    assertion: Assertion, evidence: tuple[Any, ...], *, lineage_planned: bool
) -> Assertion:
    """Bind an assertion's lineage to the chains traced for its *own* support evidence.

    Factual assertions always owe claim-specific lineage (spec matrix): without a lineage step
    they stay MISSING. With one, the assertion takes the best completeness among the chains whose
    anchor is one of its supporting evidence items; a chain for another item never upgrades it.
    """
    if assertion.lineage_completeness != "MISSING" or not lineage_planned:
        return assertion
    gaps = tuple(code for code in assertion.gap_codes if code != "LINEAGE_REQUIRED")
    supporting = {
        item.identity.public_id
        for item in evidence
        if item.evidence_id in set(assertion.support_ids)
        and item.identity.evidence_kind != "LINEAGE_CHAIN"
    }
    best = "MISSING"
    for item in evidence:
        if item.identity.evidence_kind != "LINEAGE_CHAIN":
            continue
        anchor = item.payload.get("anchor") or {}
        state = str(item.payload.get("completeness", "MISSING"))
        if anchor.get("public_id") in supporting and _LINEAGE_RANK.get(
            state, 0
        ) > _LINEAGE_RANK.get(best, 0):
            best = state
    if best == "COMPLETE":
        return replace(assertion, lineage_completeness="COMPLETE", gap_codes=gaps)
    if best == "PARTIAL":
        return replace(
            assertion,
            lineage_completeness="PARTIAL",
            gap_codes=tuple(sorted({*gaps, "LINEAGE_PARTIAL"})),
        )
    return assertion


__all__ = ["ComposeEvidence"]
