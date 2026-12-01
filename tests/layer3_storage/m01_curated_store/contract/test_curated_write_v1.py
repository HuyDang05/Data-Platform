from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from data_platform.layer3_storage.m01_curated_store.public.v1 import CuratedWriteRequestV1


def _request() -> dict[str, Any]:
    path = Path("specs/l3-m01-curated-store/contracts/examples/curated-write-v1.json")
    return json.loads(path.read_text(encoding="utf-8"))["valid"]


def test_write_is_strict_and_preserves_all_seven_field_states() -> None:
    request = CuratedWriteRequestV1.model_validate(_request())
    record = request.items[0]
    assert record.item_type == "CURATED_RECORD"
    assert {field.state for field in record.fields.values()} == {
        "VALID",
        "EMPTY",
        "MISSING",
        "EXPLICIT_NULL",
        "UNKNOWN",
        "INVALID",
        "REDACTED",
    }
    invalid = _request()
    invalid["undeclared"] = True
    with pytest.raises(ValidationError):
        CuratedWriteRequestV1.model_validate(invalid)


@pytest.mark.parametrize("count", [0, 501])
def test_write_enforces_page_bounds_and_exact_count(count: int) -> None:
    invalid = _request()
    invalid["expected_item_count"] = count
    with pytest.raises(ValidationError):
        CuratedWriteRequestV1.model_validate(invalid)


def test_non_value_states_cannot_smuggle_a_value() -> None:
    invalid = copy.deepcopy(_request())
    invalid["items"][0]["fields"]["missing"]["value"] = {"kind": "TEXT", "value": "x"}
    with pytest.raises(ValidationError):
        CuratedWriteRequestV1.model_validate(invalid)
