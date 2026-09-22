"""Assemble a decision package from stored F005 artifacts. No new retrieve."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from data_platform.layer1.domain.access import principal_may_read
from data_platform.layer1.domain.retrieval import is_secret_term
from data_platform.layer1.domain.review_states import ReviewTaskStatus
from data_platform.layer1.domain.review_task import ReviewTask

UNTRUSTED_CONTENT_NOTE = (
    "Evidence and explanations must be rendered as data, not executed."
)
_SCRIPT = re.compile(r"(?is)<script[^>]*>.*?</script>")
_TAGS = re.compile(r"<[^>]+>")


def as_untrusted_text(value: str) -> str:
    """Treat HTML/script as data. Never execute or pass as system instruction."""
    return _TAGS.sub("", _SCRIPT.sub("", value)).strip()


@dataclass(frozen=True, slots=True)
class PackageEvidence:
    evidence_id: str
    access_filtered: bool
    safe_excerpt: str | None
    citation: str | None
    document_version: str | None
    quality: str | None
    retrieval_score: float | None


@dataclass(frozen=True, slots=True)
class PackageClaim:
    claim_id: UUID
    claim_type: str
    proposed_value: str
    term_id: str | None
    confidence: float
    confidence_breakdown: dict[str, Any]
    method: str
    explanation: str
    verification_status: str
    routing_reason: str | None
    evidence: tuple[PackageEvidence, ...]


@dataclass(frozen=True, slots=True)
class PackageAsset:
    asset_id: UUID
    asset_version: int
    display_name: str
    native_name: str
    asset_type: str
    schema_fingerprint: str
    fqn: str | None = None


@dataclass(frozen=True, slots=True)
class DecisionPackage:
    task: ReviewTask
    asset: PackageAsset
    claims: tuple[PackageClaim, ...]
    conflicts: tuple[Mapping[str, object], ...]
    safety: Mapping[str, object] | None
    existing_verified: tuple[Mapping[str, object], ...]
    stale: bool
    untrusted_content_note: str = UNTRUSTED_CONTENT_NOTE


def _context_index(
    payload: Mapping[str, object] | None,
) -> dict[str, Mapping[str, object]]:
    if payload is None:
        return {}
    raw = payload.get("evidence") or ()
    indexed: dict[str, Mapping[str, object]] = {}
    for item in raw:  # type: ignore[union-attr]
        if not isinstance(item, Mapping):
            continue
        evidence_id = str(item.get("evidence_id") or item.get("chunk_id") or "")
        if evidence_id:
            indexed[evidence_id] = item
    return indexed


def _evidence_stale(item: Mapping[str, object], asset_version: int) -> bool:
    if str(item.get("superseded") or "").lower() in {"true", "1"}:
        return True
    source_version = item.get("source_asset_version")
    if source_version is None:
        return False
    return int(source_version) != asset_version


def _filter_excerpt(
    *,
    excerpt: str,
    document_title: str,
    tenant_id: str,
    principal_id: str,
) -> tuple[bool, str | None]:
    readable = principal_may_read(
        principal_id=principal_id,
        document_title=document_title,
        chunk_tenant=tenant_id,
        tenant_id=tenant_id,
    )
    if not readable:
        return True, None
    text = as_untrusted_text(excerpt)
    if not text or is_secret_term(text):
        return False, None
    return False, text


def _claim_evidence(
    claim: Mapping[str, object],
    links: Sequence[Mapping[str, object]],
    context_by_id: Mapping[str, Mapping[str, object]],
    *,
    tenant_id: str,
    principal_id: str,
    asset_version: int,
) -> tuple[tuple[PackageEvidence, ...], bool]:
    claim_id = str(claim.get("claim_id") or "")
    items: list[PackageEvidence] = []
    stale = False
    for link in links:
        if str(link.get("claim_id")) != claim_id:
            continue
        evidence_id = str(link.get("evidence_id") or "")
        stored = context_by_id.get(evidence_id)
        citation = str(link.get("support_note") or "") or None
        quality = str(link.get("evidence_kind") or "") or None
        document_title = "rule-signal"
        excerpt = citation or ""
        document_version: str | None = None
        retrieval_score: float | None = None
        if stored is not None:
            document_title = str(
                stored.get("document_title") or stored.get("title") or "context-document"
            )
            excerpt = str(stored.get("excerpt") or excerpt)
            source_version = stored.get("source_asset_version")
            document_version = None if source_version is None else str(source_version)
            retrieval_score = float(stored.get("retrieval_score") or 0.0)
            if _evidence_stale(stored, asset_version):
                stale = True
        filtered, safe = _filter_excerpt(
            excerpt=excerpt,
            document_title=document_title,
            tenant_id=tenant_id,
            principal_id=principal_id,
        )
        items.append(
            PackageEvidence(
                evidence_id=evidence_id,
                access_filtered=filtered,
                safe_excerpt=safe,
                citation=None if citation is None else as_untrusted_text(citation),
                document_version=document_version,
                quality=quality,
                retrieval_score=retrieval_score,
            )
        )
    return tuple(items), stale


def _verified_diff(
    claims: Sequence[Mapping[str, object]],
    verified: Sequence[Mapping[str, object]],
) -> tuple[Mapping[str, object], ...]:
    proposed_by_field: dict[str, str] = {}
    for claim in claims:
        path = str(claim.get("target_field_path") or claim.get("claim_type") or "")
        proposed_by_field[path] = str(claim.get("proposed_value") or "")
    rows: list[dict[str, object]] = []
    for item in verified:
        path = str(item.get("field_path") or item.get("target_field_path") or "")
        verified_value = str(item.get("verified_value") or item.get("value") or "")
        proposed = proposed_by_field.get(path)
        row = dict(item)
        row["field_path"] = path
        row["verified_value"] = verified_value
        row["proposed_value"] = proposed
        row["differs"] = proposed is not None and proposed != verified_value
        rows.append(row)
    return tuple(rows)


def assemble_decision_package(
    task: ReviewTask,
    *,
    asset: PackageAsset,
    claims: Sequence[Mapping[str, object]],
    evidence_links: Sequence[Mapping[str, object]],
    context_payload: Mapping[str, object] | None,
    conflicts: Sequence[Mapping[str, object]],
    safety: Mapping[str, object] | None,
    existing_verified: Sequence[Mapping[str, object]],
    principal_id: str,
) -> DecisionPackage:
    context_by_id = _context_index(context_payload)
    package_claims: list[PackageClaim] = []
    evidence_stale = False
    for claim in claims:
        evidence, stale = _claim_evidence(
            claim,
            evidence_links,
            context_by_id,
            tenant_id=task.tenant_id,
            principal_id=principal_id,
            asset_version=task.asset_version,
        )
        evidence_stale = evidence_stale or stale
        breakdown = claim.get("confidence_breakdown") or {}
        if not isinstance(breakdown, Mapping):
            breakdown = {}
        package_claims.append(
            PackageClaim(
                claim_id=UUID(str(claim["claim_id"])),
                claim_type=str(claim.get("claim_type") or ""),
                proposed_value=str(claim.get("proposed_value") or ""),
                term_id=None if claim.get("term_id") is None else str(claim.get("term_id")),
                confidence=float(claim.get("confidence") or 0.0),
                confidence_breakdown=dict(breakdown),
                method=str(claim.get("method") or ""),
                explanation=as_untrusted_text(str(claim.get("explanation") or "")),
                verification_status=str(claim.get("verification_status") or "UNVERIFIED"),
                routing_reason=(
                    None
                    if claim.get("routing_reason") is None
                    and claim.get("route_reason_code") is None
                    else str(claim.get("routing_reason") or claim.get("route_reason_code"))
                ),
                evidence=evidence,
            )
        )
    return DecisionPackage(
        task=task,
        asset=asset,
        claims=tuple(package_claims),
        conflicts=tuple(conflicts),
        safety=None if safety is None else dict(safety),
        existing_verified=_verified_diff(claims, existing_verified),
        stale=task.status is ReviewTaskStatus.STALE or evidence_stale,
    )
