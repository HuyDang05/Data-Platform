import math
import struct
from datetime import UTC, datetime

import pytest
from bson.binary import Binary
from bson.decimal128 import Decimal128
from bson.int64 import Int64
from bson.objectid import ObjectId
from bson.timestamp import Timestamp

from data_platform.layer2_processing.m02_ingestion.domain.canonicalization import (
    canonical_bytes,
)
from data_platform.layer2_processing.m02_ingestion.domain.errors import (
    UnsupportedBsonError,
)
from data_platform.layer2_processing.m02_ingestion.infrastructure.bson_codec import (
    encode_document,
    encode_value,
)


@pytest.mark.unit
def test_supported_bson_types_keep_width_bits_and_bytes() -> None:
    value = encode_document(
        {
            "i32": 7,
            "i64": Int64(7),
            "negative_zero": -0.0,
            "nan": struct.unpack(">d", bytes.fromhex("7ff8000000000001"))[0],
            "decimal": Decimal128("1.20"),
            "oid": ObjectId("0123456789abcdef01234567"),
            "binary": Binary(b"abc", subtype=4),
            "timestamp": Timestamp(2, 3),
            "date": datetime(2026, 10, 27, tzinfo=UTC),
            "array": [1, "x"],
        }
    )
    assert value.field("i32").tag == "INT32"
    assert value.field("i64").tag == "INT64"
    assert value.field("negative_zero").scalar == "8000000000000000"
    assert math.isnan(struct.unpack(">d", bytes.fromhex(str(value.field("nan").scalar)))[0])
    assert value.field("binary").scalar == ("04", b"abc")


@pytest.mark.unit
def test_document_key_order_does_not_change_checksum_view_but_array_order_does() -> None:
    left = encode_document({"a": 1, "b": [1, 2]})
    reordered = encode_document({"b": [1, 2], "a": 1})
    changed_array = encode_document({"a": 1, "b": [2, 1]})
    assert canonical_bytes(left) == canonical_bytes(reordered)
    assert canonical_bytes(left) != canonical_bytes(changed_array)


@pytest.mark.unit
def test_executable_or_unknown_bson_is_rejected() -> None:
    with pytest.raises(UnsupportedBsonError):
        encode_value(object())
