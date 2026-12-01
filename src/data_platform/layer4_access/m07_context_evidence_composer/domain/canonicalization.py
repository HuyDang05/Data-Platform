"""Exact dedupe, deterministic ordering, and referential checks."""

from collections.abc import Iterable

from .assertions import Assertion, SupportLink
from .errors import CompositionError, ReasonCode
from .evidence import CanonicalEvidence


def deduplicate(items: Iterable[CanonicalEvidence]) -> tuple[CanonicalEvidence, ...]:
    by_id: dict[str, CanonicalEvidence] = {}
    for item in items:
        previous = by_id.get(item.evidence_id)
        if previous is not None and previous != item:
            raise CompositionError(ReasonCode.INTEGRITY_REJECTED)
        by_id[item.evidence_id] = item
    return tuple(
        sorted(
            by_id.values(),
            key=lambda item: (item.step_ordinal, item.identity.evidence_kind, item.evidence_id),
        )
    )


def validate_support(
    evidence: Iterable[CanonicalEvidence],
    assertions: Iterable[Assertion],
    links: Iterable[SupportLink],
) -> None:
    evidence_ids = {item.evidence_id for item in evidence}
    assertion_ids = {item.assertion_id for item in assertions}
    for link in links:
        if link.evidence_id not in evidence_ids or link.assertion_id not in assertion_ids:
            raise CompositionError(ReasonCode.INTEGRITY_REJECTED)


__all__ = ["deduplicate", "validate_support"]
