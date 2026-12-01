import pytest

from data_platform.layer2_processing.m02_ingestion.domain import (
    BsonValue,
    detect_drift,
    document,
)


@pytest.mark.unit
def test_four_drift_classes_are_metadata_only() -> None:
    first = document((("_id", BsonValue("STRING", "1")), ("score", BsonValue("INT32", "1"))))
    second = document((("_id", BsonValue("STRING", "2")), ("name", BsonValue("STRING", "x"))))
    result = detect_drift((first, second), {"_id": "STRING", "score": "STRING"})
    classes = {item.drift_class for item in result}
    assert {"FIELD_ADDED", "FIELD_REMOVED", "TYPE_CHANGED", "MIXED_SHAPE"} <= classes
    assert all(not hasattr(item, "raw_value") for item in result)
