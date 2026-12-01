from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from data_platform.layer3_storage.m01_curated_store.public.v1 import (
    CuratedReadRequestV1,
    CuratedReadResponseV1,
)


def _examples() -> dict[str, Any]:
    path = Path("specs/l3-m01-curated-store/contracts/examples/curated-read-v1.json")
    return json.loads(path.read_text(encoding="utf-8"))


def test_current_pinned_cursor_and_denied_shapes_are_typed() -> None:
    examples = _examples()
    assert CuratedReadRequestV1.model_validate(examples["current"]).visibility.mode == "CURRENT"
    pinned = CuratedReadRequestV1.model_validate(examples["pinned"])
    assert pinned.visibility.mode == "PINNED_MANIFEST"
    assert CuratedReadRequestV1.model_validate(examples["cursor"]).cursor == "opaque.cursor.v1"
    denied = CuratedReadResponseV1.model_validate(examples["denied"])
    assert denied.status == "DENIED" and denied.error is not None


@pytest.mark.parametrize("limit", [0, 501])
def test_read_rejects_unbounded_pages(limit: int) -> None:
    invalid = copy.deepcopy(_examples()["current"])
    invalid["limit"] = limit
    with pytest.raises(ValidationError):
        CuratedReadRequestV1.model_validate(invalid)


def test_authorization_and_query_discriminators_are_required() -> None:
    invalid = copy.deepcopy(_examples()["current"])
    invalid["authorization"]["roles"] = []
    invalid["query"]["query_kind"] = "UNTYPED"
    with pytest.raises(ValidationError):
        CuratedReadRequestV1.model_validate(invalid)
