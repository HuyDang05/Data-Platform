"""Strict public values for the L2-M02 v1 boundary."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from data_platform.layer2.contracts.v1.common import Sha256, StrictContract

BsonTag = Literal[
    "DOCUMENT",
    "ARRAY",
    "NULL",
    "BOOLEAN",
    "STRING",
    "INT32",
    "INT64",
    "DOUBLE",
    "DECIMAL128",
    "DATE_TIME",
    "OBJECT_ID",
    "BINARY",
    "TIMESTAMP",
    "REGEX",
    "MIN_KEY",
    "MAX_KEY",
]


class AdapterBindingV1(StrictContract):
    adapter_key: str = Field(min_length=1, max_length=128)
    adapter_version: str = Field(min_length=1, max_length=64)
    adapter_checksum: Sha256


class SourceBindingV1(StrictContract):
    source_id: UUID
    config_version_id: UUID
    manifest_id: UUID
    manifest_version: int = Field(ge=1)
    reference_id: UUID
    asset_id: str = Field(min_length=1, max_length=128)
    adapter_pin: AdapterBindingV1


class ProviderObservationV1(StrictContract):
    provider: Literal["MONGODB_ATLAS", "POSTGRESQL", "REST_OPENAPI", "MCP"] = "MONGODB_ATLAS"
    route: Literal["MONGODB", "POSTGRESQL", "REST_OPENAPI", "MCP_READ_ONLY"] = "MONGODB"
    provider_asset_id: str = Field(min_length=3, max_length=512)
    provider_version: str = Field(min_length=1, max_length=512)
    observation_mode: Literal["BATCH_OBSERVED", "PROVIDER_SNAPSHOT"]
    observation_boundary: str = Field(min_length=1, max_length=2048)


class BsonEntryV1(StrictContract):
    key: str
    value: BsonValueV1


class BsonValueV1(StrictContract):
    type: BsonTag
    entries: tuple[BsonEntryV1, ...] | None = None
    values: tuple[BsonValueV1, ...] | None = None
    value: bool | str | None = None
    bits_hex: str | None = Field(default=None, pattern=r"^[a-f0-9]{16}$")
    bid_hex: str | None = Field(default=None, pattern=r"^[a-f0-9]{32}$")
    subtype_hex: str | None = Field(default=None, pattern=r"^[a-f0-9]{2}$")
    base64: str | None = None
    seconds: int | None = Field(default=None, ge=0, le=4_294_967_295)
    increment: int | None = Field(default=None, ge=0, le=4_294_967_295)
    pattern: str | None = None
    options: str | None = Field(default=None, pattern=r"^[a-z]*$")

    @model_validator(mode="after")
    def exact_shape(self) -> BsonValueV1:
        names = (
            "entries",
            "values",
            "value",
            "bits_hex",
            "bid_hex",
            "subtype_hex",
            "base64",
            "seconds",
            "increment",
            "pattern",
            "options",
        )
        present = {name for name in names if getattr(self, name) is not None}
        expected = {
            "DOCUMENT": {"entries"},
            "ARRAY": {"values"},
            "NULL": set(),
            "MIN_KEY": set(),
            "MAX_KEY": set(),
            "BOOLEAN": {"value"},
            "STRING": {"value"},
            "INT32": {"value"},
            "INT64": {"value"},
            "DATE_TIME": {"value"},
            "OBJECT_ID": {"value"},
            "DOUBLE": {"bits_hex"},
            "DECIMAL128": {"bid_hex"},
            "BINARY": {"subtype_hex", "base64"},
            "TIMESTAMP": {"seconds", "increment"},
            "REGEX": {"pattern", "options"},
        }[self.type]
        if present != expected:
            raise ValueError(f"invalid fields for BSON tag {self.type}")
        if self.type == "BOOLEAN" and not isinstance(self.value, bool):
            raise ValueError("BOOLEAN requires a boolean value")
        string_tags = {"STRING", "INT32", "INT64", "DATE_TIME", "OBJECT_ID"}
        if self.type in string_tags and not isinstance(self.value, str):
            raise ValueError(f"{self.type} requires a string representation")
        if (
            self.type in {"INT32", "INT64", "DATE_TIME"}
            and not str(self.value).lstrip("-").isdigit()
        ):
            raise ValueError(f"{self.type} requires a signed decimal string")
        object_id = str(self.value)
        if self.type == "OBJECT_ID" and (
            len(object_id) != 24 or any(char not in "0123456789abcdef" for char in object_id)
        ):
            raise ValueError("OBJECT_ID requires 24 lowercase hex characters")
        if self.type == "DOCUMENT" and self.entries is not None:
            keys = [entry.key for entry in self.entries]
            if len(keys) != len(set(keys)):
                raise ValueError("duplicate BSON document key")
        return self


class DigestV1(StrictContract):
    algorithm: Literal["SHA-256"] = "SHA-256"
    value: Sha256


def utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("datetime must be timezone-aware")
    return value.astimezone(UTC)


BsonEntryV1.model_rebuild()
BsonValueV1.model_rebuild()

__all__ = [
    "AdapterBindingV1",
    "BsonEntryV1",
    "BsonTag",
    "BsonValueV1",
    "DigestV1",
    "ProviderObservationV1",
    "SourceBindingV1",
    "utc",
]
