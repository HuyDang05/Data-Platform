"""Closed-taxonomy matcher against a versioned glossary snapshot."""

from __future__ import annotations

import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from difflib import SequenceMatcher
from enum import StrEnum

from data_platform.layer1.application.ports.glossary_snapshot import (
    GlossarySnapshotRecord,
    GlossaryTermRecord,
)

FUZZY_THRESHOLD = 0.88
UNMAPPED_METHOD = "FUZZY"

_METHOD_RANK = {
    "EXACT": 6,
    "NORMALIZED": 5,
    "SYNONYM": 4,
    "ABBREVIATION": 3,
    "ALIAS": 2,
    "FUZZY": 1,
}

_KIND_CLAIM = {
    "DOMAIN": "DOMAIN",
    "CONCEPT": "BUSINESS_CONCEPT",
    "ENTITY": "BUSINESS_ENTITY",
    "SENSITIVITY": "SENSITIVITY",
    "PII_CATEGORY": "PII",
}


class MatchMethod(StrEnum):
    EXACT = "EXACT"
    NORMALIZED = "NORMALIZED"
    SYNONYM = "SYNONYM"
    ABBREVIATION = "ABBREVIATION"
    ALIAS = "ALIAS"
    FUZZY = "FUZZY"


class ConstraintStatus(StrEnum):
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    CONFLICT = "CONFLICT"


@dataclass(frozen=True, slots=True)
class GlossaryCandidate:
    query_text: str
    term_id: str | None
    term_name: str | None
    term_version: str | None
    kind: str | None
    claim_type: str | None
    match_method: str
    match_score: float
    constraint_status: str
    snapshot_version: str
    unmapped_text: str | None
    explanation: str

    @property
    def mapped(self) -> bool:
        return (
            self.constraint_status == ConstraintStatus.ACCEPTED.value and self.term_id is not None
        )


def claim_type_for_kind(kind: str) -> str:
    return _KIND_CLAIM.get(kind, kind)


def _fold(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value.strip())
    plain = "".join(character for character in decomposed if not unicodedata.combining(character))
    lowered = "".join(character.lower() if character.isalnum() else " " for character in plain)
    return " ".join(lowered.split())


def _compact(value: str) -> str:
    return "".join(character for character in _fold(value) if character.isalnum())


def _labels(term: GlossaryTermRecord) -> tuple[tuple[str, str], ...]:
    labels: list[tuple[str, str]] = [
        (term.term_id, MatchMethod.EXACT.value),
        (term.term_name, MatchMethod.EXACT.value),
    ]
    labels.extend((item, MatchMethod.SYNONYM.value) for item in term.synonyms)
    labels.extend((item, MatchMethod.ABBREVIATION.value) for item in term.abbreviations)
    labels.extend((item, MatchMethod.ALIAS.value) for item in term.aliases)
    return tuple(labels)


def _best_label_match(query: str, term: GlossaryTermRecord) -> tuple[str, float] | None:
    folded_query = _fold(query)
    compact_query = _compact(query)
    if not compact_query:
        return None
    ranked: list[tuple[int, float, str]] = []
    for label, family in _labels(term):
        if query.casefold().strip() == label.casefold().strip():
            method = MatchMethod.EXACT.value if family == MatchMethod.EXACT.value else family
            ranked.append((_METHOD_RANK[method], 1.0, method))
            continue
        if _fold(label) == folded_query:
            method = (
                MatchMethod.NORMALIZED.value if family == MatchMethod.EXACT.value else family
            )
            ranked.append((_METHOD_RANK[method], 0.98, method))
            continue
        if _compact(label) == compact_query:
            method = (
                MatchMethod.NORMALIZED.value if family == MatchMethod.EXACT.value else family
            )
            ranked.append((_METHOD_RANK[method], 0.96, method))
            continue
        ratio = SequenceMatcher(None, compact_query, _compact(label)).ratio()
        if ratio >= FUZZY_THRESHOLD:
            ranked.append(
                (_METHOD_RANK[MatchMethod.FUZZY.value], round(ratio, 4), MatchMethod.FUZZY.value)
            )
    if not ranked:
        return None
    ranked.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return ranked[0][2], ranked[0][1]


def _apply_constraints(
    term: GlossaryTermRecord,
    *,
    asset_type: str | None,
    required_domain: str | None,
) -> tuple[str, str]:
    if not term.active:
        return ConstraintStatus.REJECTED.value, "Term is inactive"
    if asset_type and term.compatible_asset_types and asset_type not in term.compatible_asset_types:
        return ConstraintStatus.REJECTED.value, "Asset type is not compatible with the term"
    if required_domain and term.domain_term_id and term.domain_term_id != required_domain:
        return ConstraintStatus.REJECTED.value, "Term domain constraint failed"
    return ConstraintStatus.ACCEPTED.value, "Closed-taxonomy match"


def match_query(
    query: str,
    snapshot: GlossarySnapshotRecord,
    *,
    asset_type: str | None = None,
    required_domain: str | None = None,
    kinds: Sequence[str] | None = None,
) -> GlossaryCandidate:
    """Return the best closed-taxonomy candidate; never create a term."""
    hits: list[tuple[int, float, GlossaryTermRecord, str]] = []
    rejected: list[GlossaryCandidate] = []
    terms = snapshot.terms
    if kinds is not None:
        allowed = frozenset(kinds)
        terms = tuple(term for term in terms if term.kind in allowed)
    for term in snapshot.terms:
        matched = _best_label_match(query, term)
        if matched is None:
            continue
        method, score = matched
        status, explanation = _apply_constraints(
            term, asset_type=asset_type, required_domain=required_domain
        )
        if status != ConstraintStatus.ACCEPTED.value:
            rejected.append(
                GlossaryCandidate(
                    query_text=query,
                    term_id=term.term_id,
                    term_name=term.term_name,
                    term_version=term.term_version,
                    kind=term.kind,
                    claim_type=claim_type_for_kind(term.kind),
                    match_method=method,
                    match_score=score,
                    constraint_status=status,
                    snapshot_version=snapshot.snapshot_version,
                    unmapped_text=None,
                    explanation=explanation,
                )
            )
            continue
        hits.append((_METHOD_RANK[method], score, term, method))
    if hits:
        hits.sort(key=lambda item: (item[0], item[1], item[2].term_id), reverse=True)
        best_rank, best_score, best_term, best_method = hits[0]
        tied = [
            item
            for item in hits
            if item[0] == best_rank
            and abs(item[1] - best_score) < 1e-9
            and item[2].term_id != best_term.term_id
        ]
        status = ConstraintStatus.CONFLICT.value if tied else ConstraintStatus.ACCEPTED.value
        explanation = (
            "Exact match wins over weaker methods"
            if best_method == MatchMethod.EXACT.value
            else "Closed-taxonomy match"
        )
        if status == ConstraintStatus.CONFLICT.value:
            explanation = "Multiple terms tied at the same match rank"
        return GlossaryCandidate(
            query_text=query,
            term_id=best_term.term_id,
            term_name=best_term.term_name,
            term_version=best_term.term_version,
            kind=best_term.kind,
            claim_type=claim_type_for_kind(best_term.kind),
            match_method=best_method,
            match_score=best_score,
            constraint_status=status,
            snapshot_version=snapshot.snapshot_version,
            unmapped_text=None,
            explanation=explanation,
        )
    if rejected:
        return rejected[0]
    return GlossaryCandidate(
        query_text=query,
        term_id=None,
        term_name=None,
        term_version=None,
        kind=None,
        claim_type=None,
        match_method=UNMAPPED_METHOD,
        match_score=0.0,
        constraint_status=ConstraintStatus.REJECTED.value,
        snapshot_version=snapshot.snapshot_version,
        unmapped_text=query,
        explanation="UNMAPPED_TERM",
    )


def match_queries(
    queries: Sequence[str],
    snapshot: GlossarySnapshotRecord,
    *,
    asset_type: str | None = None,
    required_domain: str | None = None,
    kinds: Sequence[str] | None = None,
) -> tuple[GlossaryCandidate, ...]:
    seen: set[str] = set()
    results: list[GlossaryCandidate] = []
    for query in queries:
        key = query.strip()
        if not key or key in seen:
            continue
        seen.add(key)
        results.append(
            match_query(
                query,
                snapshot,
                asset_type=asset_type,
                required_domain=required_domain,
                kinds=kinds,
            )
        )
    return tuple(results)
