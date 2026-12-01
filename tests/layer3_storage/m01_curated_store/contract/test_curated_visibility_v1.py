from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from data_platform.layer3_storage.m01_curated_store.public.v1 import (
    CuratedVisibilityCommandV1,
    CuratedVisibilityResultV1,
)


def _examples() -> dict[str, Any]:
    path = Path("specs/l3-m01-curated-store/contracts/examples/curated-visibility-v1.json")
    return json.loads(path.read_text(encoding="utf-8"))


def test_completed_receipt_commands_and_replay_results_are_typed() -> None:
    examples = _examples()
    assert CuratedVisibilityCommandV1.model_validate(examples["activate"]).action == "ACTIVATE_HEAD"
    assert CuratedVisibilityCommandV1.model_validate(examples["revoke"]).action == "REVOKE_HEAD"
    assert CuratedVisibilityResultV1.model_validate(examples["replay"]).status == "UNCHANGED"
    assert CuratedVisibilityResultV1.model_validate(examples["stale_head"]).error is not None


def test_only_completed_receipts_are_accepted() -> None:
    invalid = copy.deepcopy(_examples()["activate"])
    invalid["receipt_state"] = "PENDING"
    with pytest.raises(ValidationError):
        CuratedVisibilityCommandV1.model_validate(invalid)


def test_projection_cas_cannot_be_negative() -> None:
    invalid = copy.deepcopy(_examples()["activate"])
    invalid["expected_projection_version"] = -1
    with pytest.raises(ValidationError):
        CuratedVisibilityCommandV1.model_validate(invalid)
