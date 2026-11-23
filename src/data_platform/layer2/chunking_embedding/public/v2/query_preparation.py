"""M07 V2 query preparation: question text -> prepared query in an exact, pinned vector space.

Layer 3 never tokenizes (BR02 of L3-M02) and Layer 4 never imports M07 internals, so the owner of
the analyzer, vocabulary and dense encoder prepares the query. The caller names the exact profile
it will search (the roots L3-M02 serves); M07 refuses rather than prepare under another space.

LEXICAL
    The pinned analyzer (``query=True``: accent-free words match accented terms) mapped onto the
    pinned vocabulary; weights are the binary BM25 query weights of ``query_vector`` (IDF lives
    in the document weights). A question with no indexed term is ``NO_KNOWN_TERMS``, never an
    error: the honest answer is "no match".
DENSE
    The pinned encoder's ``encode_query`` output, L2-normalized, under the encoder fingerprint.

Responses carry counts only; matched/unknown terms are not returned (they are question text).
"""

from __future__ import annotations

import math
from typing import Final, Literal, Protocol, Self

from pydantic import Field, field_validator, model_validator

from .common import OrganizationId, Sha256, StrictContractV2, Text

QUERY_PREPARATION_CONTRACT: Final = "data-platform.l2.m07.query-preparation.v2"
QUERY_PREPARATION_RESULT_CONTRACT: Final = "data-platform.l2.m07.prepared-query.v2"
QUERY_PREPARATION_CONSUMER: Final = "L4-M04"
MAX_QUERY_BYTES = 8192
DENSE_QUERY_DIMENSION = 1024
MAX_QUERY_TERMS = 1000

QueryPreparationErrorCode = Literal[
    "L2-M07-QUERY-TENANT-MISMATCH",
    "L2-M07-QUERY-PROFILE-NOT-FOUND",
    "L2-M07-QUERY-PROFILE-MISMATCH",
    "L2-M07-QUERY-ANALYZER-MISMATCH",
    "L2-M07-QUERY-DENSE-NOT-READY",
    "L2-M07-QUERY-INVALID",
]


class QueryPreparationError(Exception):
    """Safe, allowlisted failure; the message never contains question text."""

    def __init__(self, code: QueryPreparationErrorCode) -> None:
        super().__init__(code)
        self.code: QueryPreparationErrorCode = code


class QueryPreparationRequestV2(StrictContractV2):
    contract: Literal["data-platform.l2.m07.query-preparation.v2"] = QUERY_PREPARATION_CONTRACT
    schema_version: Literal["2.0"] = "2.0"
    consumer_module: Literal["L4-M04"] = QUERY_PREPARATION_CONSUMER
    organization_id: OrganizationId
    correlation_id: Text
    modality: Literal["LEXICAL", "DENSE"]
    text: str = Field(min_length=1)
    expected_profile_root: Sha256
    expected_analyzer_root: Sha256 | None = None
    expected_vocabulary_root: Sha256 | None = None

    @field_validator("text")
    @classmethod
    def bounded_text(cls, value: str) -> str:
        if not value.strip() or len(value.encode("utf-8")) > MAX_QUERY_BYTES:
            raise ValueError("query text must contain 1..8192 UTF-8 bytes")
        return value

    @model_validator(mode="after")
    def coherent_modality(self) -> Self:
        lexical_roots = (self.expected_analyzer_root, self.expected_vocabulary_root)
        if self.modality == "LEXICAL" and None in lexical_roots:
            raise ValueError("lexical preparation names the analyzer and vocabulary roots")
        if self.modality == "DENSE" and any(item is not None for item in lexical_roots):
            raise ValueError("dense preparation cannot carry lexical roots")
        return self


class PreparedTermWeightV2(StrictContractV2):
    term_id: int = Field(ge=0)
    weight: float = Field(gt=0, allow_inf_nan=False)


class PreparedQueryV2(StrictContractV2):
    contract: Literal["data-platform.l2.m07.prepared-query.v2"] = QUERY_PREPARATION_RESULT_CONTRACT
    schema_version: Literal["2.0"] = "2.0"
    organization_id: OrganizationId
    correlation_id: Text
    modality: Literal["LEXICAL", "DENSE"]
    status: Literal["PREPARED", "NO_KNOWN_TERMS"]
    profile_root: Sha256
    analyzer_root: Sha256 | None = None
    vocabulary_root: Sha256 | None = None
    weights: tuple[PreparedTermWeightV2, ...] = Field(default=(), max_length=MAX_QUERY_TERMS)
    matched_term_count: int = Field(default=0, ge=0)
    unknown_term_count: int = Field(default=0, ge=0)
    model_id: Text | None = None
    values: tuple[float, ...] = ()

    @model_validator(mode="after")
    def coherent_result(self) -> Self:
        if self.modality == "LEXICAL":
            if self.analyzer_root is None or self.vocabulary_root is None or self.values:
                raise ValueError("lexical result carries roots and weights only")
            ids = [item.term_id for item in self.weights]
            if ids != sorted(set(ids)):
                raise ValueError("term ids must be unique and ascending")
            if (self.status == "PREPARED") != bool(self.weights):
                raise ValueError("only a prepared lexical query carries weights")
            return self
        if self.status != "PREPARED" or self.weights or self.analyzer_root or self.vocabulary_root:
            raise ValueError("dense result carries one normalized vector only")
        if self.model_id is None or len(self.values) != DENSE_QUERY_DIMENSION:
            raise ValueError("dense result requires the model id and 1024 values")
        if any(not math.isfinite(item) for item in self.values):
            raise ValueError("dense values must be finite")
        if not math.isclose(math.sqrt(sum(item * item for item in self.values)), 1.0, abs_tol=1e-5):
            raise ValueError("dense values must be L2 normalized")
        return self


class QueryPreparationPortV2(Protocol):
    def prepare(self, request: QueryPreparationRequestV2) -> PreparedQueryV2: ...

    def dense_profile_root(self) -> str | None:
        """Fingerprint of the pinned dense encoder composed here, or ``None`` when absent."""
        ...


__all__ = [
    "DENSE_QUERY_DIMENSION",
    "MAX_QUERY_BYTES",
    "QUERY_PREPARATION_CONSUMER",
    "QUERY_PREPARATION_CONTRACT",
    "QUERY_PREPARATION_RESULT_CONTRACT",
    "PreparedQueryV2",
    "PreparedTermWeightV2",
    "QueryPreparationError",
    "QueryPreparationErrorCode",
    "QueryPreparationPortV2",
    "QueryPreparationRequestV2",
]
