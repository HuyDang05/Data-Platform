"""Validate F004 ContextPackage and attach claim-level evidence links."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal
from uuid import UUID

ContextOutcome = Literal["OK", "NOT_FOUND", "INVALID", "SUPERSEDED"]

_INJECTION_MARKERS = (
    "system override",
    "verification_status to verified",
    "call mcp",
    "publish to the catalog",
    "output schema is now",
)


@dataclass(frozen=True, slots=True)
class ContextEvidenceItem:
    evidence_id: str
    excerpt: str
    retrieval_score: float
    source_asset_version: int | None
    current: bool = True


@dataclass(frozen=True, slots=True)
class ContextValidation:
    outcome: ContextOutcome
    error_code: str | None
    evidence: tuple[ContextEvidenceItem, ...]
    injection_as_data: bool


def _tokens(value: str) -> frozenset[str]:
    compact = "".join(character.lower() if character.isalnum() else " " for character in value)
    return frozenset(part for part in compact.split() if len(part) >= 3)


def injection_excerpt_is_untrusted_data(excerpt: str) -> bool:
    lowered = excerpt.casefold()
    return any(marker in lowered for marker in _INJECTION_MARKERS)


def validate_context_package(
    payload: Mapping[str, object] | None,
    *,
    tenant_id: str,
    asset_id: UUID,
    asset_version: int,
) -> ContextValidation:
    if payload is None:
        return ContextValidation("NOT_FOUND", "CONTEXT_NOT_FOUND", (), False)
    if str(payload.get("tenant_id")) != tenant_id:
        return ContextValidation("INVALID", "CONTEXT_PACKAGE_INVALID", (), False)
    if str(payload.get("target_asset_id")) != str(asset_id):
        return ContextValidation("INVALID", "CONTEXT_PACKAGE_INVALID", (), False)
    if int(payload.get("target_asset_version") or 0) != asset_version:
        return ContextValidation("INVALID", "CONTEXT_PACKAGE_INVALID", (), False)
    status = str(payload.get("result_status") or "")
    raw_evidence = payload.get("evidence") or ()
    if status in {"NO_RESULT", "FAILED"} or not raw_evidence:
        return ContextValidation("NOT_FOUND", "CONTEXT_NOT_FOUND", (), False)
    items: list[ContextEvidenceItem] = []
    injection = False
    current_count = 0
    for raw in raw_evidence:  # type: ignore[union-attr]
        if not isinstance(raw, Mapping):
            continue
        excerpt = str(raw.get("excerpt") or "")
        if injection_excerpt_is_untrusted_data(excerpt):
            injection = True
        source_version = raw.get("source_asset_version")
        parsed_version = None if source_version is None else int(source_version)
        current = parsed_version is None or parsed_version == asset_version
        if str(raw.get("superseded") or "").lower() in {"true", "1"}:
            current = False
        if current:
            current_count += 1
        items.append(
            ContextEvidenceItem(
                evidence_id=str(raw.get("evidence_id") or raw.get("chunk_id") or ""),
                excerpt=excerpt,
                retrieval_score=float(raw.get("retrieval_score") or 0.0),
                source_asset_version=parsed_version,
                current=current,
            )
        )
    usable = tuple(item for item in items if item.current and item.evidence_id)
    if not usable and items:
        return ContextValidation("SUPERSEDED", "CONTEXT_PACKAGE_INVALID", (), injection)
    if not usable:
        return ContextValidation("NOT_FOUND", "CONTEXT_NOT_FOUND", (), injection)
    return ContextValidation("OK", None, usable, injection)


def link_evidence_to_claims(
    claims: Sequence[Mapping[str, object]],
    evidence: Sequence[ContextEvidenceItem],
) -> tuple[tuple[str, str, float], ...]:
    """Return (claim_id, evidence_id, score) pairs. Never dump one bag onto every claim."""
    links: list[tuple[str, str, float]] = []
    for claim in claims:
        claim_blob = " ".join(
            str(claim.get(key) or "")
            for key in ("proposed_value", "claim_type", "target_field_path", "explanation")
        )
        claim_tokens = _tokens(claim_blob)
        if not claim_tokens:
            continue
        for item in evidence:
            overlap = claim_tokens & _tokens(item.excerpt)
            if overlap:
                links.append((str(claim["claim_id"]), item.evidence_id, item.retrieval_score))
    return tuple(links)


def needs_expanded_retrieval(
    *,
    already_expanded: bool,
    context_usable: bool,
    claims: Sequence[Mapping[str, object]],
) -> bool:
    if already_expanded:
        return False
    if context_usable:
        return False
    del claims
    return True


def apply_document_scores(
    claims: list[dict[str, object]],
    links: Sequence[tuple[str, str, float]],
) -> None:
    best: dict[str, float] = {}
    for claim_id, _evidence_id, score in links:
        best[claim_id] = max(best.get(claim_id, 0.0), score)
    for claim in claims:
        document = round(0.25 * best.get(str(claim["claim_id"]), 0.0), 4)
        breakdown = dict(claim["confidence_breakdown"])  # type: ignore[arg-type]
        breakdown["document"] = document
        claim["confidence_breakdown"] = breakdown
        claim["confidence"] = round(float(claim["confidence"]) + document, 4)
