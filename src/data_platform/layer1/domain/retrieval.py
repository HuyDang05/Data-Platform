"""Controlled query expansion, lexical fusion, min_score, and diversity."""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from hashlib import sha256
from uuid import UUID

from data_platform.layer1.domain.document_index import DocumentChunk, DocumentRole
from data_platform.layer1.domain.metadata import (
    CanonicalCapabilityMetadata,
    CanonicalFileMetadata,
    CanonicalMetadata,
    CanonicalMetadataLike,
    DataAsset,
)

FUSION_PROFILE = "retrieval.fusion-f004.v1"
RETRIEVAL_POLICY_VERSION = "retrieval-policy-f004-v1"
DEFAULT_TOP_K = 8
MAX_TOP_K = 20
MIN_SCORE = 0.45
MAX_CHUNKS_PER_DOCUMENT = 3
MAX_EXPANSION_TERMS = 20
EXACT_MATCH_FLOOR = 0.85
ROLE_BOOST = 0.05

_SECRET = re.compile(r"(password|secret|token|api[_-]?key|credential|checksum)", re.I)
_TOKEN_SPLIT = re.compile(r"[.\s/:-]+")
_IDENT = re.compile(r"[\w.]+", re.UNICODE)


class TermOrigin(StrEnum):
    USER = "USER"
    ASSET_NAME = "ASSET_NAME"
    FQN = "FQN"
    FIELD = "FIELD"
    PATH = "PATH"
    OPERATION_ID = "OPERATION_ID"
    ALIAS = "ALIAS"
    GLOSSARY = "GLOSSARY"
    NORMALIZED = "NORMALIZED"
    PARENT_ASSET = "PARENT_ASSET"


class RetrievalMethod(StrEnum):
    HYBRID = "HYBRID"
    LEXICAL_ONLY = "LEXICAL_ONLY"


class RetrievalStatus(StrEnum):
    SUCCEEDED = "SUCCEEDED"
    NO_RESULT = "NO_RESULT"
    PARTIAL = "PARTIAL"
    ACCESS_FILTERED = "ACCESS_FILTERED"
    FAILED = "FAILED"


@dataclass(frozen=True, slots=True)
class ExpandedTerm:
    term: str
    origin: TermOrigin


@dataclass(frozen=True, slots=True)
class RetrievalQuery:
    target_asset_id: UUID
    target_asset_version: int
    user_query: str | None
    original_terms: tuple[str, ...]
    derived_terms: tuple[str, ...]
    expanded_terms: tuple[ExpandedTerm, ...]
    fingerprint: str
    retrieval_policy_version: str = RETRIEVAL_POLICY_VERSION


@dataclass(frozen=True, slots=True)
class LexicalHit:
    chunk: DocumentChunk
    lexical_score: float
    exact_match: bool
    document_role: DocumentRole
    document_title: str
    fused_score: float = 0.0


def fold_text(value: str) -> str:
    normalized = unicodedata.normalize("NFD", value)
    stripped = "".join(char for char in normalized if unicodedata.category(char) != "Mn")
    return stripped.casefold()


def is_secret_term(term: str) -> bool:
    stripped = term.strip()
    if not stripped:
        return True
    if _SECRET.search(stripped):
        return True
    return bool(len(stripped) >= 32 and re.fullmatch(r"[a-f0-9]+", stripped.casefold()))


def is_exact_identifier(term: str) -> bool:
    return any(marker in term for marker in ("_", ".", "/"))


def query_fingerprint(
    *,
    target_asset_id: UUID,
    target_asset_version: int,
    expanded_terms: Sequence[ExpandedTerm],
    policy_version: str,
    snapshot_ids: Sequence[UUID],
) -> str:
    canonical = json.dumps(
        {
            "target_asset_id": str(target_asset_id),
            "target_asset_version": target_asset_version,
            "terms": [[item.term, item.origin.value] for item in expanded_terms],
            "policy": policy_version,
            "fusion": FUSION_PROFILE,
            "snapshots": [str(item) for item in snapshot_ids],
        },
        separators=(",", ":"),
        ensure_ascii=True,
    )
    return sha256(canonical.encode()).hexdigest()


def build_retrieval_query(
    *,
    target_asset: DataAsset,
    target_asset_version: int,
    metadata: CanonicalMetadataLike | None,
    user_query: str | None,
    snapshot_ids: Sequence[UUID],
    policy_version: str = RETRIEVAL_POLICY_VERSION,
) -> RetrievalQuery:
    original = _terms_from_text(user_query)
    derived = _derived_terms(target_asset, metadata)
    expanded = _expand(original, derived)
    fingerprint = query_fingerprint(
        target_asset_id=target_asset.id,
        target_asset_version=target_asset_version,
        expanded_terms=expanded,
        policy_version=policy_version,
        snapshot_ids=snapshot_ids,
    )
    return RetrievalQuery(
        target_asset_id=target_asset.id,
        target_asset_version=target_asset_version,
        user_query=user_query,
        original_terms=original,
        derived_terms=derived,
        expanded_terms=expanded,
        fingerprint=fingerprint,
        retrieval_policy_version=policy_version,
    )


def score_chunk(
    chunk: DocumentChunk,
    query: RetrievalQuery,
    *,
    document_role: DocumentRole,
    document_title: str,
) -> LexicalHit:
    primary = query.original_terms or query.derived_terms
    folded_text = fold_text(chunk.text)
    folded_terms = tuple(fold_text(term) for term in primary if term)
    hits = sum(1 for term in folded_terms if term and term in folded_text)
    lexical = hits / max(len(folded_terms), 1) if folded_terms else 0.0
    exact = _has_exact_match(chunk, query)
    if exact:
        lexical = max(lexical, EXACT_MATCH_FLOOR)
    fused = min(1.0, lexical + _role_boost(query, document_role))
    return LexicalHit(
        chunk=chunk,
        lexical_score=round(lexical, 6),
        exact_match=exact,
        document_role=document_role,
        document_title=document_title,
        fused_score=round(fused, 6),
    )


def rank_hits(
    hits: Sequence[LexicalHit],
    *,
    top_k: int = DEFAULT_TOP_K,
    min_score: float = MIN_SCORE,
) -> tuple[LexicalHit, ...]:
    bounded = min(max(top_k, 1), MAX_TOP_K)
    eligible = [hit for hit in hits if hit.fused_score >= min_score]
    ordered = sorted(
        eligible,
        key=lambda hit: (-hit.fused_score, str(hit.chunk.id)),
    )
    unique_docs = {hit.chunk.source_asset_id for hit in ordered}
    selected: list[LexicalHit] = []
    counts: dict[UUID, int] = {}
    for hit in ordered:
        document = hit.chunk.source_asset_id
        used = counts.get(document, 0)
        allow_extra = hit.exact_match
        diversity_cap = (
            MAX_CHUNKS_PER_DOCUMENT if len(unique_docs) > 1 else bounded
        )
        if used < diversity_cap or allow_extra:
            selected.append(hit)
            counts[document] = used + 1
        if len(selected) >= bounded:
            break
    return tuple(selected)


@dataclass(frozen=True, slots=True)
class RetrievalDecision:
    status: RetrievalStatus
    error_code: str | None
    hits: tuple[LexicalHit, ...]


NO_RESULT_CODE = "CONTEXT_NOT_FOUND"


def decide_retrieval(
    hits: Sequence[LexicalHit],
    *,
    top_k: int = DEFAULT_TOP_K,
    min_score: float = MIN_SCORE,
) -> RetrievalDecision:
    ranked = rank_hits(hits, top_k=top_k, min_score=min_score)
    if not ranked:
        return RetrievalDecision(RetrievalStatus.NO_RESULT, NO_RESULT_CODE, ())
    return RetrievalDecision(RetrievalStatus.SUCCEEDED, None, ranked)


def _has_exact_match(chunk: DocumentChunk, query: RetrievalQuery) -> bool:
    primary = query.original_terms or query.derived_terms
    identifiers = [term for term in primary if is_exact_identifier(term)]
    haystack = {term.casefold() for term in chunk.exact_terms}
    haystack.update(token.casefold() for token in chunk.text.split())
    return any(term.casefold() in haystack for term in identifiers)


def _role_boost(query: RetrievalQuery, role: DocumentRole) -> float:
    blob = fold_text(" ".join(item.term for item in query.expanded_terms))
    structure = any("." in item.term or "_" in item.term for item in query.expanded_terms)
    process = any(token in blob for token in ("dieu kien", "doi tra", "quy trinh", "360"))
    if structure and role in {DocumentRole.DATA_DICTIONARY, DocumentRole.ERD}:
        return ROLE_BOOST
    if process and role in {DocumentRole.SOP, DocumentRole.SRS}:
        return ROLE_BOOST
    return 0.0


def _terms_from_text(value: str | None) -> tuple[str, ...]:
    if value is None or not value.strip():
        return ()
    found: list[str] = []
    for match in _IDENT.finditer(value.strip()):
        term = match.group(0).strip("`'\"")
        if term and term not in found:
            found.append(term)
    return tuple(found)


def _derived_terms(
    asset: DataAsset,
    metadata: CanonicalMetadataLike | None,
) -> tuple[str, ...]:
    found: list[str] = []

    def add(term: str) -> None:
        cleaned = term.strip()
        if not cleaned or is_secret_term(cleaned) or cleaned in found:
            return
        found.append(cleaned)

    add(asset.display_name)
    if isinstance(metadata, CanonicalMetadata):
        identity = metadata.identity
        add(f"{identity.database_name}.{identity.schema_name}.{identity.object_name}")
        add(f"{identity.schema_name}.{identity.object_name}")
        add(identity.object_name)
        for field in metadata.fields:
            add(field.name)
    elif isinstance(metadata, CanonicalFileMetadata):
        add(metadata.display_name)
        add(metadata.identity.relative_path)
    elif isinstance(metadata, CanonicalCapabilityMetadata):
        add(metadata.display_name)
        identity = metadata.identity
        path = getattr(identity, "path", None)
        method = getattr(identity, "method", None)
        if isinstance(path, str):
            add(path)
        if isinstance(method, str) and isinstance(path, str):
            add(f"{method} {path}")
        operation_id = metadata.metadata.get("operationId")
        if isinstance(operation_id, str):
            add(operation_id)
        tool_name = getattr(identity, "canonical_name", None)
        if isinstance(tool_name, str):
            add(tool_name)
    return tuple(found)


def _expand(
    original: Sequence[str],
    derived: Sequence[str],
) -> tuple[ExpandedTerm, ...]:
    selected: list[ExpandedTerm] = []
    seen: set[str] = set()

    def push(term: str, origin: TermOrigin) -> None:
        cleaned = term.strip()
        if not cleaned or cleaned in seen or is_secret_term(cleaned):
            return
        if len(selected) >= MAX_EXPANSION_TERMS:
            return
        selected.append(ExpandedTerm(cleaned, origin))
        seen.add(cleaned)

    for term in original:
        push(term, TermOrigin.USER)
    for term in derived:
        if "." in term:
            origin = TermOrigin.FQN
        elif "_" in term:
            origin = TermOrigin.FIELD
        else:
            origin = TermOrigin.ASSET_NAME
        if term.startswith("/"):
            origin = TermOrigin.PATH
        push(term, origin)
    extras: list[tuple[str, TermOrigin]] = []
    for term in (*original, *derived):
        extras.extend((part, TermOrigin.NORMALIZED) for part in _normalized_parts(term))
    for term, origin in extras:
        if any(existing.term == term for existing in selected):
            continue
        push(term, origin)
    for term in original:
        if term not in seen and is_exact_identifier(term):
            if len(selected) == MAX_EXPANSION_TERMS:
                selected[-1] = ExpandedTerm(term, TermOrigin.USER)
                seen.add(term)
            else:
                push(term, TermOrigin.USER)
    return tuple(selected)


def _normalized_parts(term: str) -> tuple[str, ...]:
    parts: list[str] = []
    folded = fold_text(term)
    if folded and folded != term:
        parts.append(folded)
    for piece in _TOKEN_SPLIT.split(term):
        if piece and piece not in parts:
            parts.append(piece)
        for sub in piece.split("_"):
            if sub and sub not in parts:
                parts.append(sub)
    return tuple(parts)
