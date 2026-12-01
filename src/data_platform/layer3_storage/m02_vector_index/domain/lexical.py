"""Lexical fidelity (BR02): M07 term ids/weights and corpus constants are kept, never rebuilt.

M02 only verifies owner checksums and bindings; it never tokenizes text, builds a vocabulary or
recomputes IDF/BM25 from a tenant/manifest/filter-restricted corpus.
"""

from __future__ import annotations

import math
import struct
from dataclasses import dataclass
from hashlib import sha256

from .errors import IntegrityConflict, ProfileMismatch
from .identities import ChunkKey, is_sha256

SPARSEVEC_MAX_NNZ = 1000


def sparse_vector_checksum(pairs: tuple[tuple[int, float], ...]) -> str:
    """Owner sparse checksum: ``<I f`` little-endian pairs in ascending term id order."""
    return sha256(
        b"".join(struct.pack("<If", term, float(weight)) for term, weight in pairs)
    ).hexdigest()


def term_checksum(term_id: int, token: str, document_frequency: int) -> str:
    return sha256(f"{term_id}\t{token}\t{document_frequency}".encode()).hexdigest()


@dataclass(frozen=True, slots=True)
class LexicalProfile:
    profile_root: str
    analyzer_root: str
    vocabulary_root: str
    corpus_constants_root: str
    k1: float
    b: float
    document_count: int
    average_length: float
    dimension: int

    def __post_init__(self) -> None:
        if not all(
            is_sha256(value)
            for value in (
                self.profile_root,
                self.analyzer_root,
                self.vocabulary_root,
                self.corpus_constants_root,
            )
        ):
            raise ProfileMismatch("lexical profile roots must be sha256")
        if not all(math.isfinite(value) for value in (self.k1, self.b, self.average_length)):
            raise ProfileMismatch("lexical corpus constants must be finite")
        if not (0 < self.k1 <= 3 and 0 <= self.b <= 1 and self.average_length > 0):
            raise ProfileMismatch("lexical corpus constants are out of range")
        if self.document_count < 1 or self.dimension < 1:
            raise ProfileMismatch("lexical corpus is empty")


@dataclass(frozen=True, slots=True)
class VocabularyTerm:
    profile_root: str
    vocabulary_root: str
    term_id: int
    token: str
    document_frequency: int
    term_checksum: str

    def validate(self, profile: LexicalProfile) -> None:
        if (self.profile_root, self.vocabulary_root) != (
            profile.profile_root,
            profile.vocabulary_root,
        ):
            raise ProfileMismatch()
        if not 0 <= self.term_id < profile.dimension:
            raise IntegrityConflict("vocabulary term id is out of range")
        if not 0 <= self.document_frequency <= profile.document_count:
            raise IntegrityConflict("document frequency exceeds the pinned corpus")
        if term_checksum(self.term_id, self.token, self.document_frequency) != self.term_checksum:
            raise IntegrityConflict("vocabulary term checksum mismatch")


@dataclass(frozen=True, slots=True)
class LexicalVector:
    chunk: ChunkKey
    profile_root: str
    vocabulary_root: str
    ordinal: int
    vector_checksum: str
    pairs: tuple[tuple[int, float], ...]

    def validate(self, profile: LexicalProfile) -> None:
        if (self.profile_root, self.vocabulary_root) != (
            profile.profile_root,
            profile.vocabulary_root,
        ):
            raise ProfileMismatch()
        if self.ordinal < 0:
            raise IntegrityConflict("lexical row ordinal is invalid")
        ids = [term for term, _ in self.pairs]
        if ids != sorted(set(ids)):
            raise IntegrityConflict("lexical term ids must be unique and ascending")
        for term, weight in self.pairs:
            if not 0 <= term < profile.dimension:
                raise IntegrityConflict("lexical term id is outside the pinned vocabulary")
            if not math.isfinite(weight) or weight <= 0:
                raise IntegrityConflict("lexical weight must be finite and positive")
        if sparse_vector_checksum(self.pairs) != self.vector_checksum:
            raise IntegrityConflict("lexical weights differ from the owner checksum")

    @property
    def nonzero_count(self) -> int:
        return len(self.pairs)

    @property
    def sparsevec_eligible(self) -> bool:
        return self.nonzero_count <= SPARSEVEC_MAX_NNZ


def lexical_score(query: dict[int, float], pairs: tuple[tuple[int, float], ...]) -> float:
    """Exact dot product of prepared query weights and preserved M07 document weights."""
    return sum(query[term] * weight for term, weight in pairs if term in query)


__all__ = [
    "SPARSEVEC_MAX_NNZ",
    "LexicalProfile",
    "LexicalVector",
    "VocabularyTerm",
    "lexical_score",
    "sparse_vector_checksum",
    "term_checksum",
]
