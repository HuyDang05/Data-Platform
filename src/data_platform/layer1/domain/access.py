"""Document-asset ACL inherited by chunks; filter before ContextPackage assembly."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from data_platform.layer1.domain.retrieval import MIN_SCORE, LexicalHit, RetrievalStatus

RESTRICTED_PRINCIPAL = "authorized-reader"
ACCESS_FILTERED_CODE = "ACCESS_FILTERED"


@dataclass(frozen=True, slots=True)
class AccessDecision:
    allowed: tuple[LexicalHit, ...]
    filtered_count: int
    all_relevant_denied: bool

    @property
    def status_if_empty(self) -> RetrievalStatus:
        if self.all_relevant_denied:
            return RetrievalStatus.ACCESS_FILTERED
        return RetrievalStatus.NO_RESULT


def document_is_restricted(title: str) -> bool:
    return "restricted" in title.casefold()


def principal_may_read(
    *,
    principal_id: str,
    document_title: str,
    chunk_tenant: str,
    tenant_id: str,
) -> bool:
    if chunk_tenant != tenant_id:
        return False
    if document_is_restricted(document_title):
        return principal_id == RESTRICTED_PRINCIPAL
    return True


def apply_access_filter(
    hits: Sequence[LexicalHit],
    *,
    tenant_id: str,
    principal_id: str,
    min_score: float = MIN_SCORE,
) -> AccessDecision:
    allowed: list[LexicalHit] = []
    filtered = 0
    for hit in hits:
        readable = principal_may_read(
            principal_id=principal_id,
            document_title=hit.document_title,
            chunk_tenant=hit.chunk.tenant_id,
            tenant_id=tenant_id,
        )
        if readable:
            allowed.append(hit)
            continue
        if hit.fused_score >= min_score:
            filtered += 1
    allowed_hits = tuple(allowed)
    allowed_relevant = any(hit.fused_score >= min_score for hit in allowed_hits)
    return AccessDecision(
        allowed=allowed_hits,
        filtered_count=filtered,
        all_relevant_denied=filtered > 0 and not allowed_relevant,
    )
