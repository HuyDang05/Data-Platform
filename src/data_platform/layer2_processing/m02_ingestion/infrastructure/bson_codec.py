"""Infrastructure-only PyMongo BSON to framework-free tagged values."""

import base64
import struct
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

from bson import BSON
from bson.binary import Binary
from bson.codec_options import CodecOptions
from bson.decimal128 import Decimal128
from bson.int64 import Int64
from bson.max_key import MaxKey
from bson.min_key import MinKey
from bson.objectid import ObjectId
from bson.regex import Regex
from bson.timestamp import Timestamp

from data_platform.layer2_processing.m02_ingestion.domain import (
    BsonValue,
    array,
    document,
)
from data_platform.layer2_processing.m02_ingestion.domain.errors import (
    UnsupportedBsonError,
)


def decode_document(raw_bson: bytes) -> BsonValue:
    try:
        decoded = BSON(raw_bson).decode(codec_options=CodecOptions(tz_aware=True, tzinfo=UTC))
    except Exception as error:
        raise UnsupportedBsonError() from error
    return encode_document(decoded)


def encode_document(value: Mapping[str, Any]) -> BsonValue:
    return document(tuple((str(key), encode_value(item)) for key, item in value.items()))


def encode_value(value: object) -> BsonValue:
    if value is None:
        return BsonValue("NULL")
    if isinstance(value, bool):
        return BsonValue("BOOLEAN", value)
    if isinstance(value, str):
        return BsonValue("STRING", value)
    if isinstance(value, Int64):
        return BsonValue("INT64", str(int(value)))
    if isinstance(value, int):
        tag = "INT32" if -(2**31) <= value < 2**31 else "INT64"
        return BsonValue(tag, str(value))
    if isinstance(value, float):
        return BsonValue("DOUBLE", struct.pack(">d", value).hex())
    if isinstance(value, Decimal128):
        return BsonValue("DECIMAL128", value.bid.hex())
    if isinstance(value, datetime):
        aware = value if value.tzinfo is not None else value.replace(tzinfo=UTC)
        millis = int(aware.timestamp() * 1000)
        return BsonValue("DATE_TIME", str(millis))
    if isinstance(value, ObjectId):
        return BsonValue("OBJECT_ID", str(value))
    if isinstance(value, Binary):
        return BsonValue("BINARY", (f"{value.subtype:02x}", bytes(value)))
    if isinstance(value, bytes):
        return BsonValue("BINARY", ("00", value))
    if isinstance(value, Timestamp):
        return BsonValue("TIMESTAMP", (value.time, value.inc))
    if isinstance(value, Regex):
        return BsonValue("REGEX", (value.pattern, str(value.flags)))
    if isinstance(value, MinKey):
        return BsonValue("MIN_KEY")
    if isinstance(value, MaxKey):
        return BsonValue("MAX_KEY")
    if isinstance(value, Mapping):
        return encode_document(value)
    if isinstance(value, (list, tuple)):
        return array(tuple(encode_value(item) for item in value))
    raise UnsupportedBsonError()


def to_public(value: BsonValue) -> dict[str, object]:
    if value.tag == "DOCUMENT":
        return {
            "type": "DOCUMENT",
            "entries": [{"key": key, "value": to_public(item)} for key, item in value.entries],
        }
    if value.tag == "ARRAY":
        return {"type": "ARRAY", "values": [to_public(item) for item in value.values]}
    if value.tag in {"NULL", "MIN_KEY", "MAX_KEY"}:
        return {"type": value.tag}
    if value.tag == "DOUBLE":
        return {"type": value.tag, "bits_hex": value.scalar}
    if value.tag == "DECIMAL128":
        return {"type": value.tag, "bid_hex": value.scalar}
    if value.tag == "BINARY" and isinstance(value.scalar, tuple):
        subtype, content = value.scalar
        if not isinstance(subtype, str) or not isinstance(content, bytes):
            raise UnsupportedBsonError()
        return {
            "type": value.tag,
            "subtype_hex": subtype,
            "base64": base64.b64encode(content).decode("ascii"),
        }
    if value.tag == "TIMESTAMP" and isinstance(value.scalar, tuple):
        seconds, increment = value.scalar
        return {"type": value.tag, "seconds": seconds, "increment": increment}
    if value.tag == "REGEX" and isinstance(value.scalar, tuple):
        pattern, options = value.scalar
        return {"type": value.tag, "pattern": pattern, "options": options}
    return {"type": value.tag, "value": value.scalar}


__all__ = ["decode_document", "encode_document", "encode_value", "to_public"]
