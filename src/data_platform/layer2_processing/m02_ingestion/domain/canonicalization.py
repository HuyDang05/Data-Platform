"""Deterministic typed-BSON and batch canonicalization."""

import base64
import json
from collections.abc import Iterable

from .bson_values import BsonValue


def canonical_value(value: BsonValue) -> object:
    if value.tag == "DOCUMENT":
        ordered = sorted(value.entries, key=lambda item: item[0].encode("utf-8"))
        return {
            "type": "DOCUMENT",
            "entries": [{"key": key, "value": canonical_value(item)} for key, item in ordered],
        }
    if value.tag == "ARRAY":
        return {"type": "ARRAY", "values": [canonical_value(item) for item in value.values]}
    scalar = value.scalar
    if (
        value.tag == "BINARY"
        and isinstance(scalar, tuple)
        and len(scalar) == 2
        and isinstance(scalar[0], str)
        and isinstance(scalar[1], bytes)
    ):
        subtype, content = scalar
        return {
            "type": "BINARY",
            "subtype_hex": str(subtype),
            "base64": base64.b64encode(content).decode("ascii"),
        }
    if value.tag == "DOUBLE":
        return {"type": "DOUBLE", "bits_hex": scalar}
    if value.tag == "DECIMAL128":
        return {"type": "DECIMAL128", "bid_hex": scalar}
    if value.tag == "TIMESTAMP" and isinstance(scalar, tuple):
        return {"type": "TIMESTAMP", "seconds": scalar[0], "increment": scalar[1]}
    if value.tag == "REGEX" and isinstance(scalar, tuple):
        return {"type": "REGEX", "pattern": scalar[0], "options": scalar[1]}
    result: dict[str, object] = {"type": value.tag}
    if scalar is not None:
        result["value"] = scalar
    return result


def canonical_bytes(value: BsonValue) -> bytes:
    return json.dumps(
        canonical_value(value),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")


def canonical_batch_bytes(values: Iterable[BsonValue]) -> bytes:
    return b"[" + b",".join(canonical_bytes(value) for value in values) + b"]"


__all__ = ["canonical_batch_bytes", "canonical_bytes", "canonical_value"]
