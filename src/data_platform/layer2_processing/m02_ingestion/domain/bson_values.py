"""Framework/provider-free lossless tagged BSON values."""

from __future__ import annotations

from dataclasses import dataclass

from .errors import UnsupportedBsonError

SCALAR_TAGS = frozenset(
    {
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
    }
)
ALL_TAGS = SCALAR_TAGS | {"DOCUMENT", "ARRAY"}
type BinaryScalar = tuple[str, bytes]
type TimestampScalar = tuple[int, int]
type RegexScalar = tuple[str, str]
type Scalar = str | bool | BinaryScalar | TimestampScalar | RegexScalar | None


@dataclass(frozen=True, slots=True)
class BsonValue:
    tag: str
    scalar: Scalar = None
    entries: tuple[tuple[str, BsonValue], ...] = ()
    values: tuple[BsonValue, ...] = ()

    def __post_init__(self) -> None:
        if self.tag not in ALL_TAGS:
            raise UnsupportedBsonError()
        if self.tag == "DOCUMENT":
            keys = [key for key, _ in self.entries]
            if self.scalar is not None or self.values or len(keys) != len(set(keys)):
                raise UnsupportedBsonError()
        elif self.tag == "ARRAY":
            if self.scalar is not None or self.entries:
                raise UnsupportedBsonError()
        elif self.entries or self.values:
            raise UnsupportedBsonError()

    def field(self, name: str) -> BsonValue:
        if self.tag != "DOCUMENT":
            raise UnsupportedBsonError()
        for key, value in self.entries:
            if key == name:
                return value
        raise UnsupportedBsonError()


def document(entries: tuple[tuple[str, BsonValue], ...]) -> BsonValue:
    return BsonValue("DOCUMENT", entries=entries)


def array(values: tuple[BsonValue, ...]) -> BsonValue:
    return BsonValue("ARRAY", values=values)


__all__ = ["ALL_TAGS", "SCALAR_TAGS", "BsonValue", "array", "document"]
