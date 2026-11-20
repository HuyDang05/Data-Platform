"""Strict shared values of the M07 V2 Layer 3 materialization boundary.

V2 exists beside V1: V1 exposes protected handles only, V2 opens the exact post-mask text,
dense float32 rows and lexical term rows that Layer 3 (L3-M02) must materialize.
"""

from __future__ import annotations

import base64
import json
from hashlib import sha256
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

MATERIALIZATION_READER_CONTRACT = "data-platform.l2.m07.materialization-reader.v2"
MATERIALIZATION_SCHEMA_VERSION = "2.0"
MATERIALIZATION_CONSUMER = "L3-M02"
MATERIALIZATION_PURPOSE = "MATERIALIZE_PUBLISHED_VECTOR_INDEX"
MAX_PAGE_ITEMS = 500


class StrictContractV2(BaseModel):
    """Immutable V2 contract base that rejects undeclared fields."""

    model_config = ConfigDict(extra="forbid", frozen=True)


Sha256 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
OrganizationId = Annotated[str, StringConstraints(min_length=1, max_length=64)]
Text = Annotated[str, StringConstraints(min_length=1, max_length=1024)]
Classification = Literal["PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"]
Operation = Literal[
    "READ_CHUNK_PAGE",
    "OPEN_MASKED_TEXT",
    "RESOLVE_EMBEDDING_SET",
    "READ_EMBEDDING_PAGE",
    "OPEN_DENSE_PAYLOAD",
    "READ_LEXICAL_PROFILE",
]


class MaterializationAuthorizationV2(StrictContractV2):
    """Trusted consumer identity; only L3-M02 may open post-mask materialization payloads."""

    consumer_module: Literal["L3-M02"] = "L3-M02"
    principal_id: Text
    organization_id: OrganizationId
    purpose: Literal["MATERIALIZE_PUBLISHED_VECTOR_INDEX"] = "MATERIALIZE_PUBLISHED_VECTOR_INDEX"
    policy_revision: Text


_OPERATION_FIELDS: dict[str, tuple[str, ...]] = {
    "READ_CHUNK_PAGE": ("expected_collection_root",),
    "OPEN_MASKED_TEXT": ("chunk_id", "payload_ref"),
    "RESOLVE_EMBEDDING_SET": ("expected_collection_root",),
    "READ_EMBEDDING_PAGE": ("expected_collection_root", "expected_profile_root"),
    "OPEN_DENSE_PAYLOAD": ("expected_profile_root", "chunk_id", "payload_ref"),
    "READ_LEXICAL_PROFILE": ("expected_profile_root",),
}


class MaterializationRequestV2(StrictContractV2):
    """One exact, tenant-bound read; every operation pins artifact identity/version/checksum."""

    contract: Literal["data-platform.l2.m07.materialization-reader.v2"] = (
        "data-platform.l2.m07.materialization-reader.v2"
    )
    schema_version: Literal["2.0"] = "2.0"
    operation: Operation
    organization_id: OrganizationId
    artifact_id: Text
    artifact_version: int = Field(ge=1)
    expected_artifact_checksum: Sha256
    expected_collection_root: Sha256 | None = None
    expected_profile_root: Sha256 | None = None
    chunk_id: Text | None = None
    payload_ref: Text | None = None
    cursor: str | None = Field(default=None, max_length=4096)
    limit: int = Field(default=MAX_PAGE_ITEMS, ge=1, le=MAX_PAGE_ITEMS)
    authorization: MaterializationAuthorizationV2

    @model_validator(mode="after")
    def operation_binding(self) -> MaterializationRequestV2:
        if self.authorization.organization_id != self.organization_id:
            raise ValueError("authorization organization differs from request organization")
        missing = [
            name for name in _OPERATION_FIELDS[self.operation] if getattr(self, name) is None
        ]
        if missing:
            raise ValueError(f"{self.operation} requires {', '.join(missing)}")
        if self.cursor is not None and self.operation not in {
            "READ_CHUNK_PAGE",
            "READ_EMBEDDING_PAGE",
        }:
            raise ValueError("cursor is only valid for page reads")
        return self


MaterializationErrorCode = Literal[
    "L2-M07-MATERIALIZATION-FORBIDDEN",
    "L2-M07-MATERIALIZATION-NOT-FOUND",
    "L2-M07-MATERIALIZATION-TENANT-MISMATCH",
    "L2-M07-MATERIALIZATION-BINDING-MISMATCH",
    "L2-M07-MATERIALIZATION-ROOT-MISMATCH",
    "L2-M07-MATERIALIZATION-CURSOR-INVALID",
    "L2-M07-MATERIALIZATION-UNAVAILABLE",
]


class MaterializationReadError(Exception):
    """Payload-free failure of the V2 reader; the message never carries text or vectors."""

    def __init__(self, code: MaterializationErrorCode, safe_message: str | None = None) -> None:
        self.code: MaterializationErrorCode = code
        self.safe_message = safe_message or code
        super().__init__(f"{code}: {self.safe_message}")


def canonical_json_bytes(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )


def page_checksum(items: object) -> str:
    """Root of one V2 page: SHA-256 over canonical JSON of the ordered item list."""
    return sha256(b"L2-M07-MATERIALIZATION-PAGE-2\x00" + canonical_json_bytes(items)).hexdigest()


def _cursor_binding(binding: tuple[str, ...]) -> str:
    return sha256("\x1f".join(binding).encode("utf-8")).hexdigest()[:32]


def encode_cursor(binding: tuple[str, ...], offset: int) -> str:
    raw = canonical_json_bytes({"b": _cursor_binding(binding), "o": offset})
    return base64.urlsafe_b64encode(raw).decode("ascii")


def decode_cursor(cursor: str | None, binding: tuple[str, ...]) -> int:
    """Offset of an opaque cursor; a cursor minted for another binding fails closed."""
    if cursor is None:
        return 0
    try:
        value = json.loads(base64.urlsafe_b64decode(cursor.encode("ascii")))
        offset = int(value["o"])
        bound = str(value["b"])
    except Exception as error:
        raise MaterializationReadError("L2-M07-MATERIALIZATION-CURSOR-INVALID") from error
    if bound != _cursor_binding(binding) or offset < 0:
        raise MaterializationReadError("L2-M07-MATERIALIZATION-CURSOR-INVALID")
    return offset


__all__ = [
    "MATERIALIZATION_CONSUMER",
    "MATERIALIZATION_PURPOSE",
    "MATERIALIZATION_READER_CONTRACT",
    "MATERIALIZATION_SCHEMA_VERSION",
    "MAX_PAGE_ITEMS",
    "Classification",
    "MaterializationAuthorizationV2",
    "MaterializationErrorCode",
    "MaterializationReadError",
    "MaterializationRequestV2",
    "Operation",
    "OrganizationId",
    "Sha256",
    "StrictContractV2",
    "Text",
    "canonical_json_bytes",
    "decode_cursor",
    "encode_cursor",
    "page_checksum",
]
