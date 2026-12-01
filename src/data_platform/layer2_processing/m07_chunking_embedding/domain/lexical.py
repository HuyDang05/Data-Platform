"""Deterministic, model-free lexical representation (the LEXICAL profile kind).

Text is analysed into *terms*:

* ``w:<token>``   - Unicode word tokens (NFC, case-folded; Vietnamese syllables);
* ``b:<a>_<b>``   - adjacent word bigrams inside one clause (multi-syllable words);
* ``id:<code>``   - business identifiers kept whole (``qh-ord-2026-000097``) plus
                     their pinned aliases (``qh-ord-0000097``);
* ``syn:<code>``  - business synonym concepts from the versioned dictionary
                     (``đổi size`` = ``đổi cỡ``).

A :class:`LexicalProfile` pins the corpus statistics (vocabulary, document
frequencies, document count and mean length) under one fingerprint, so the
same chunk corpus always yields byte-identical BM25 vectors.  Vectors are
sparse ``(term index, weight)`` rows validated by :func:`canonicalize_sparse`.
"""

from __future__ import annotations

import math
import re
import struct
import unicodedata
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from hashlib import sha256
from itertools import pairwise

from .canonicalization import domain_hash
from .errors import M07DomainError, M07ErrorCode

ANALYZER_VERSION = "m07-lexical-analyzer-v1"
_TOKEN = re.compile(r"(?P<id>[^\W_]{2,}(?:-[^\W_]+){1,6})|(?P<w>[^\W_]+)", re.UNICODE)
_CLAUSE = re.compile(r"[\n\r.;:!?,()\[\]{}\"“”'‘’/|•–—]+")  # noqa: RUF001 - Unicode punctuation


def fold(text: str) -> str:
    """Remove Vietnamese diacritics (``đổi`` -> ``doi``) for accent-free queries."""
    decomposed = unicodedata.normalize("NFD", text.replace("đ", "d").replace("Đ", "D"))
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def _normalize(text: str) -> str:
    return unicodedata.normalize("NFC", text).casefold()


@dataclass(frozen=True, slots=True)
class IdentifierAliasRule:
    """``prefix-YYYY-NNNNNN`` style identifiers re-keyed to a fixed-width number."""

    pattern: str
    width: int

    def __post_init__(self) -> None:
        compiled = re.compile(self.pattern)
        if {"prefix", "number"} - set(compiled.groupindex):
            raise ValueError("alias pattern requires 'prefix' and 'number' groups")
        if not 1 <= self.width <= 16:
            raise ValueError("alias width must be 1..16")

    def alias(self, identifier: str) -> str | None:
        match = re.fullmatch(self.pattern, identifier)
        if match is None:
            return None
        return f"{match.group('prefix')}-{int(match.group('number')):0{self.width}d}"


@dataclass(frozen=True, slots=True)
class SynonymGroup:
    concept: str
    phrases: tuple[str, ...]

    def __post_init__(self) -> None:
        if not re.fullmatch(r"[a-z0-9_]{2,64}", self.concept) or not self.phrases:
            raise ValueError("synonym group requires a code and at least one phrase")


@dataclass(frozen=True, slots=True)
class AnalyzedText:
    terms: Counter[str]
    length: int


@dataclass(frozen=True, slots=True)
class LexicalAnalyzer:
    synonyms: tuple[SynonymGroup, ...] = ()
    aliases: tuple[IdentifierAliasRule, ...] = ()
    bigrams: bool = True
    version: str = ANALYZER_VERSION
    _phrases: tuple[tuple[tuple[str, ...], tuple[str, ...], str], ...] = field(
        init=False, repr=False, compare=False, default=()
    )

    def __post_init__(self) -> None:
        phrases: list[tuple[tuple[str, ...], tuple[str, ...], str]] = []
        for group in self.synonyms:
            for phrase in group.phrases:
                words = tuple(
                    match.group(0) for match in re.finditer(r"[^\W_]+", _normalize(phrase))
                )
                if words:
                    phrases.append((words, tuple(fold(word) for word in words), group.concept))
        phrases.sort(key=lambda item: (-len(item[0]), item[0], item[2]))
        object.__setattr__(self, "_phrases", tuple(phrases))

    @property
    def root(self) -> str:
        return domain_hash(
            "lexical-analyzer:v1",
            {
                "version": self.version,
                "bigrams": self.bigrams,
                "synonyms": [(item.concept, item.phrases) for item in self.synonyms],
                "aliases": [(item.pattern, item.width) for item in self.aliases],
            },
        )

    def _identifier_terms(self, token: str) -> list[str]:
        terms = [f"id:{token}"]
        for rule in self.aliases:
            alias = rule.alias(token)
            if alias is not None and alias != token:
                terms.append(f"id:{alias}")
        terms.extend(f"w:{part}" for part in token.split("-") if part.isdigit())
        return terms

    def analyze(self, text: str, *, query: bool = False) -> AnalyzedText:
        """Terms and length (word + identifier tokens) of one text."""
        terms: Counter[str] = Counter()
        length = 0
        for clause in _CLAUSE.split(_normalize(text)):
            words: list[str] = []
            for match in _TOKEN.finditer(clause):
                token = match.group(0)
                if match.group("id") is not None and any(char.isdigit() for char in token):
                    terms.update(self._identifier_terms(token))
                    length += 1
                    continue
                for part in re.findall(r"[^\W_]+", token):
                    words.append(part)
            length += len(words)
            terms.update(f"w:{word}" for word in words)
            if self.bigrams:
                terms.update(f"b:{left}_{right}" for left, right in pairwise(words))
            terms.update(self._synonyms(words, query=query))
        return AnalyzedText(terms, length)

    def _synonyms(self, words: Sequence[str], *, query: bool) -> list[str]:
        found: list[str] = []
        folded = tuple(fold(word) for word in words) if query else ()
        for index in range(len(words)):
            for phrase, folded_phrase, concept in self._phrases:
                end = index + len(phrase)
                if end > len(words):
                    continue
                window = tuple(words[index:end])
                if window == phrase or (
                    query
                    and all(word.isascii() for word in window)
                    and folded[index:end] == folded_phrase
                ):
                    found.append(f"syn:{concept}")
        return found


@dataclass(frozen=True, slots=True)
class SparseVector:
    indices: tuple[int, ...]
    weights: tuple[float, ...]
    checksum: str

    def as_pairs(self) -> list[list[float]]:
        return [[index, weight] for index, weight in zip(self.indices, self.weights, strict=True)]


def canonicalize_sparse(
    pairs: Iterable[tuple[int, float]] | Mapping[int, float], *, vocabulary_size: int
) -> SparseVector:
    """Validate and serialize a sparse vector (valid ids, finite weights, no duplicates)."""
    items = list(pairs.items()) if isinstance(pairs, Mapping) else list(pairs)
    seen: set[int] = set()
    for index, weight in items:
        if not isinstance(index, int) or isinstance(index, bool):
            raise M07DomainError(M07ErrorCode.VECTOR_INVALID)
        if not 0 <= index < vocabulary_size or index in seen:
            raise M07DomainError(M07ErrorCode.VECTOR_INVALID)
        if not isinstance(weight, (int, float)) or not math.isfinite(weight) or weight <= 0:
            raise M07DomainError(M07ErrorCode.VECTOR_INVALID)
        seen.add(index)
    items.sort(key=lambda item: item[0])
    payload = b"".join(struct.pack("<If", index, float(weight)) for index, weight in items)
    stored = tuple(
        struct.unpack_from("<f", payload, offset * 8 + 4)[0] for offset in range(len(items))
    )
    if any(not math.isfinite(value) or value <= 0 for value in stored):
        raise M07DomainError(M07ErrorCode.VECTOR_INVALID)
    return SparseVector(tuple(index for index, _ in items), stored, sha256(payload).hexdigest())


@dataclass(frozen=True, slots=True)
class LexicalProfile:
    """Pinned BM25 corpus statistics; the fingerprint names the exact vector space."""

    analyzer_root: str
    k1: float
    b: float
    document_count: int
    average_length: float
    terms: tuple[str, ...]
    document_frequency: tuple[int, ...]

    def __post_init__(self) -> None:
        if len(self.terms) != len(self.document_frequency):
            raise ValueError("vocabulary and document frequencies must align")
        if list(self.terms) != sorted(set(self.terms)):
            raise ValueError("vocabulary must be sorted and unique")
        if self.document_count < 0 or self.average_length < 0:
            raise ValueError("corpus statistics must be non-negative")
        if not (0 < self.k1 <= 3 and 0 <= self.b <= 1):
            raise ValueError("BM25 parameters out of range")

    @property
    def fingerprint(self) -> str:
        return domain_hash(
            "lexical-profile:v1",
            {
                "analyzer_root": self.analyzer_root,
                "k1": self.k1,
                "b": self.b,
                "document_count": self.document_count,
                "average_length": self.average_length,
                "vocabulary_root": sha256(
                    "\n".join(
                        f"{term}\t{df}"
                        for term, df in zip(self.terms, self.document_frequency, strict=True)
                    ).encode("utf-8")
                ).hexdigest(),
            },
        )

    def index(self) -> dict[str, int]:
        return {term: position for position, term in enumerate(self.terms)}

    def idf(self, position: int) -> float:
        df = self.document_frequency[position]
        return math.log(1 + (self.document_count - df + 0.5) / (df + 0.5))


def build_profile(
    analyzer_root: str,
    documents: Sequence[AnalyzedText],
    *,
    k1: float = 1.2,
    b: float = 0.75,
) -> LexicalProfile:
    frequency: Counter[str] = Counter()
    for document in documents:
        frequency.update(document.terms.keys())
    terms = tuple(sorted(frequency))
    total = sum(document.length for document in documents)
    average = round(total / len(documents), 6) if documents else 0.0
    return LexicalProfile(
        analyzer_root=analyzer_root,
        k1=k1,
        b=b,
        document_count=len(documents),
        average_length=average,
        terms=terms,
        document_frequency=tuple(frequency[term] for term in terms),
    )


def document_vector(
    profile: LexicalProfile, document: AnalyzedText, *, index: Mapping[str, int] | None = None
) -> SparseVector:
    """BM25 document-side weights (IDF folded in); query weights are then 0/1."""
    positions = index if index is not None else profile.index()
    average = profile.average_length or 1.0
    norm = profile.k1 * (1 - profile.b + profile.b * document.length / average)
    weights: dict[int, float] = {}
    for term, tf in document.terms.items():
        position = positions.get(term)
        if position is None:
            raise M07DomainError(M07ErrorCode.PROFILE_FINGERPRINT_MISMATCH)
        weight = profile.idf(position) * tf * (profile.k1 + 1) / (tf + norm)
        if weight > 0:
            weights[position] = round(weight, 6)
    return canonicalize_sparse(weights, vocabulary_size=len(profile.terms))


@dataclass(frozen=True, slots=True)
class QueryVector:
    weights: dict[int, float]
    matched_terms: tuple[str, ...]
    unknown_terms: tuple[str, ...]


def query_vector(
    profile: LexicalProfile,
    query: AnalyzedText,
    *,
    index: Mapping[str, int] | None = None,
    folded_index: Mapping[str, tuple[int, ...]] | None = None,
) -> QueryVector:
    """Binary query weights; accent-free words expand to every accented form."""
    positions = index if index is not None else profile.index()
    folded = folded_index if folded_index is not None else build_folded_index(profile)
    weights: dict[int, float] = {}
    matched: list[str] = []
    unknown: list[str] = []
    for term in sorted(query.terms):
        position = positions.get(term)
        if position is not None:
            weights[position] = max(weights.get(position, 0.0), 1.0)
            matched.append(term)
            continue
        expanded = folded.get(fold(term)) if term.isascii() else None
        if expanded:
            share = 1.0 / len(expanded)
            for item in expanded:
                weights[item] = max(weights.get(item, 0.0), share)
            matched.append(term)
        else:
            unknown.append(term)
    return QueryVector(weights, tuple(matched), tuple(unknown))


def build_folded_index(profile: LexicalProfile) -> dict[str, tuple[int, ...]]:
    grouped: dict[str, list[int]] = {}
    for position, term in enumerate(profile.terms):
        if term.startswith(("w:", "b:")):
            key = fold(term)
            if key != term:
                grouped.setdefault(key, []).append(position)
    return {key: tuple(value) for key, value in grouped.items()}


def score(query: Mapping[int, float], document: SparseVector) -> float:
    return sum(
        query[index] * weight
        for index, weight in zip(document.indices, document.weights, strict=True)
        if index in query
    )


__all__ = [
    "ANALYZER_VERSION",
    "AnalyzedText",
    "IdentifierAliasRule",
    "LexicalAnalyzer",
    "LexicalProfile",
    "QueryVector",
    "SparseVector",
    "SynonymGroup",
    "build_folded_index",
    "build_profile",
    "canonicalize_sparse",
    "document_vector",
    "fold",
    "query_vector",
    "score",
]
