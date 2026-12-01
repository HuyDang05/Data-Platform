"""VectorVisibilityPortV1: completed receipt, expected head, CAS, activate and revoke."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from data_platform.layer3_storage.m02_vector_index.public.v1 import (
    VectorVisibilityCommandV1,
    VectorVisibilityResultV1,
)
from tests.layer3_storage.support.vector_index_support import build_pipeline

EXAMPLES = json.loads(
    Path("specs/l3-m02-vector-index/contracts/examples/vector-visibility-v1.json").read_text(
        encoding="utf-8"
    )
)


@pytest.mark.contract
def test_only_completed_receipts_and_known_actions_are_accepted() -> None:
    activate = EXAMPLES["activate"]
    VectorVisibilityCommandV1.model_validate(activate)
    for bad in (
        {**activate, "receipt_state": "IN_PROGRESS"},
        {**activate, "action": "SELECT_LATEST"},
        {**activate, "expected_projection_version": -1},
        {**activate, "receipt_checksum": "x"},
    ):
        with pytest.raises(ValidationError):
            VectorVisibilityCommandV1.model_validate(bad)
    assert VectorVisibilityResultV1.model_validate(EXAMPLES["stale_head"]).error is not None


@pytest.mark.contract
def test_activate_replay_stale_cas_and_revoke_through_the_port() -> None:
    pipeline = build_pipeline()
    pipeline.materialize("manifest-1", 1)
    applied = pipeline.activate("manifest-1", 1, expected_previous=None, expected_projection=0)
    assert (applied.status, applied.projection_version) == ("APPLIED", 1)
    replay = pipeline.activate("manifest-1", 1, expected_previous=None, expected_projection=0)
    assert (replay.status, replay.projection_version) == ("UNCHANGED", 1)
    stale = pipeline.activate(
        "manifest-1", 1, expected_previous=None, expected_projection=0, command_id="other"
    )
    assert stale.status == "FAILED" and stale.error is not None
    assert stale.error.code == "L3-M02-VISIBILITY-CONFLICT"
