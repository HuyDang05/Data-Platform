"""M07 V2 lexical profile, vocabulary and corpus-constant contracts.

Layer 3 never tokenizes or recomputes IDF/BM25: it receives the pinned vocabulary, document
frequencies and corpus constants and can re-verify every root below without private M07 code.
"""

from __future__ import annotations

import math
from hashlib import sha256
from typing import Literal

from pydantic import Field, model_validator

from .chunks import m07_domain_hash
from .common import OrganizationId, Sha256, StrictContractV2, canonical_json_bytes


def _m07_number(value: float | int) -> object:
    """M07 canonical number: integral floats as ints, others as ``.17g`` strings."""
    if isinstance(value, float):
        return int(value) if value.is_integer() else format(value, ".17g")
    return value


def vocabulary_root(terms: list[str], document_frequency: list[int]) -> str:
    """Owner vocabulary root: SHA-256 over ``term\\tdf`` lines in term-id order."""
    if len(terms) != len(document_frequency):
        raise ValueError("vocabulary and document frequencies must align")
    return sha256(
        "\n".join(
            f"{term}\t{df}" for term, df in zip(terms, document_frequency, strict=True)
        ).encode("utf-8")
    ).hexdigest()


def lexical_profile_root(
    *,
    analyzer_root: str,
    k1: float,
    b: float,
    document_count: int,
    average_length: float,
    vocabulary_root_value: str,
) -> str:
    """Owner profile fingerprint (``lexical-profile:v1``); it names the exact vector space."""
    return m07_domain_hash(
        "lexical-profile:v1",
        {
            "analyzer_root": analyzer_root,
            "average_length": _m07_number(average_length),
            "b": _m07_number(b),
            "document_count": document_count,
            "k1": _m07_number(k1),
            "vocabulary_root": vocabulary_root_value,
        },
    )


def corpus_constants_root(
    *, k1: float, b: float, document_count: int, average_length: float
) -> str:
    return sha256(
        b"L2-M07-CORPUS-CONSTANTS-2\x00"
        + canonical_json_bytes(
            {
                "average_length": repr(float(average_length)),
                "b": repr(float(b)),
                "document_count": document_count,
                "k1": repr(float(k1)),
            }
        )
    ).hexdigest()


def term_checksum(term_id: int, token: str, document_frequency: int) -> str:
    return sha256(f"{term_id}\t{token}\t{document_frequency}".encode()).hexdigest()


class VocabularyTermV2(StrictContractV2):
    term_id: int = Field(ge=0)
    token: str = Field(min_length=1, max_length=512)
    document_frequency: int = Field(ge=0)
    term_checksum: Sha256

    @model_validator(mode="after")
    def bound_checksum(self) -> VocabularyTermV2:
        if term_checksum(self.term_id, self.token, self.document_frequency) != self.term_checksum:
            raise ValueError("vocabulary term checksum mismatch")
        return self


class LexicalProfileMaterializationV2(StrictContractV2):
    contract: Literal["data-platform.l2.m07.lexical-profile-materialization.v2"] = (
        "data-platform.l2.m07.lexical-profile-materialization.v2"
    )
    schema_version: Literal["2.0"] = "2.0"
    message_type: Literal["LEXICAL_PROFILE"] = "LEXICAL_PROFILE"
    organization_id: OrganizationId
    profile_root: Sha256
    vocabulary_root: Sha256
    corpus_constants_root: Sha256
    analyzer_root: Sha256
    k1: float = Field(gt=0, le=3, allow_inf_nan=False)
    b: float = Field(ge=0, le=1, allow_inf_nan=False)
    document_count: int = Field(ge=1)
    average_length: float = Field(gt=0, allow_inf_nan=False)
    terms: tuple[VocabularyTermV2, ...] = Field(max_length=200_000)
    profile_checksum: Sha256

    @model_validator(mode="after")
    def reproducible_roots(self) -> LexicalProfileMaterializationV2:
        if [item.term_id for item in self.terms] != list(range(len(self.terms))):
            raise ValueError("vocabulary term ids must be dense and zero-based")
        tokens = [item.token for item in self.terms]
        if tokens != sorted(set(tokens)):
            raise ValueError("vocabulary tokens must be sorted and unique")
        vocabulary = vocabulary_root(tokens, [item.document_frequency for item in self.terms])
        if vocabulary != self.vocabulary_root:
            raise ValueError("vocabulary root mismatch")
        constants = corpus_constants_root(
            k1=self.k1,
            b=self.b,
            document_count=self.document_count,
            average_length=self.average_length,
        )
        if constants != self.corpus_constants_root:
            raise ValueError("corpus constants root mismatch")
        profile = lexical_profile_root(
            analyzer_root=self.analyzer_root,
            k1=self.k1,
            b=self.b,
            document_count=self.document_count,
            average_length=self.average_length,
            vocabulary_root_value=vocabulary,
        )
        if profile != self.profile_root:
            raise ValueError("lexical profile root mismatch")
        if self.profile_checksum != lexical_profile_checksum(
            profile_root=self.profile_root,
            vocabulary_root_value=self.vocabulary_root,
            corpus_constants_root_value=self.corpus_constants_root,
            analyzer_root=self.analyzer_root,
            term_checksums=[item.term_checksum for item in self.terms],
        ):
            raise ValueError("lexical profile checksum mismatch")
        if any(not math.isfinite(value) for value in (self.k1, self.b, self.average_length)):
            raise ValueError("corpus constants must be finite")
        return self


def lexical_profile_checksum(
    *,
    profile_root: str,
    vocabulary_root_value: str,
    corpus_constants_root_value: str,
    analyzer_root: str,
    term_checksums: list[str],
) -> str:
    return sha256(
        b"L2-M07-LEXICAL-PROFILE-2\x00"
        + canonical_json_bytes(
            [
                profile_root,
                vocabulary_root_value,
                corpus_constants_root_value,
                analyzer_root,
                term_checksums,
            ]
        )
    ).hexdigest()


__all__ = [
    "LexicalProfileMaterializationV2",
    "VocabularyTermV2",
    "corpus_constants_root",
    "lexical_profile_checksum",
    "lexical_profile_root",
    "term_checksum",
    "vocabulary_root",
]
