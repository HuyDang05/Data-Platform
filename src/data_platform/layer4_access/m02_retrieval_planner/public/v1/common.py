"""Strict shared values for the DRAFT L4-M02 V1 public contracts."""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints


class StrictContract(BaseModel):
    """Immutable public DTO base that rejects undeclared fields."""

    model_config = ConfigDict(extra="forbid", frozen=True)


Text = Annotated[str, StringConstraints(min_length=1, max_length=512)]
OrganizationId = Annotated[str, StringConstraints(min_length=1, max_length=64)]
Sha256 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]


class QueryKind(StrEnum):
    EXACT_ENTITY = "EXACT_ENTITY"
    STRUCTURED_FILTER = "STRUCTURED_FILTER"
    RELEVANT_TEXT = "RELEVANT_TEXT"
    TYPED_RELATIONSHIP = "TYPED_RELATIONSHIP"
    PROVENANCE = "PROVENANCE"
    AMBIGUOUS_IDENTITY = "AMBIGUOUS_IDENTITY"


class QueryMode(StrEnum):
    AUTO = "AUTO"
    STRUCTURED = "STRUCTURED"
    LEXICAL = "LEXICAL"
    DENSE = "DENSE"
    HYBRID = "HYBRID"
    GRAPH = "GRAPH"
    LINEAGE = "LINEAGE"


class Modality(StrEnum):
    CURATED = "CURATED"
    STRUCTURED = "STRUCTURED"
    LEXICAL = "LEXICAL"
    DENSE = "DENSE"
    GRAPH = "GRAPH"
    LINEAGE = "LINEAGE"


class DecisionStatus(StrEnum):
    PLANNED = "PLANNED"
    NEEDS_DISAMBIGUATION = "NEEDS_DISAMBIGUATION"
    UNSUPPORTED_CAPABILITY = "UNSUPPORTED_CAPABILITY"
    UNSUPPORTED_RELATION_PATH = "UNSUPPORTED_RELATION_PATH"
    PROFILE_MISMATCH = "PROFILE_MISMATCH"
    POLICY_CONTEXT_UNUSABLE = "POLICY_CONTEXT_UNUSABLE"
    SNAPSHOT_UNUSABLE = "SNAPSHOT_UNUSABLE"
    BUDGET_UNSATISFIABLE = "BUDGET_UNSATISFIABLE"


class VersionedRefV1(StrictContract):
    id: Text
    version: int
    checksum: Sha256


__all__ = [
    "DecisionStatus",
    "Modality",
    "OrganizationId",
    "QueryKind",
    "QueryMode",
    "Sha256",
    "StrictContract",
    "Text",
    "VersionedRefV1",
]
