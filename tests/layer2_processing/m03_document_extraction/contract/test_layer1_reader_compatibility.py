"""Layer 1 file-reader v2 producer/consumer compatibility checks."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from data_platform.layer1_integration.contracts.v1 import AssetReadRequestV1
from data_platform.layer1_integration.contracts.v2 import (
    FileAssetReadRequestV2,
    FileByteChunkV2,
    FileReadHandleV2,
)

ROOT = Path("specs/l1-m03-validation-discovery/contracts/examples")


def _fixture() -> dict[str, object]:
    value = json.loads((ROOT / "file-asset-read-boundary-v2.json").read_text(encoding="utf-8"))
    assert isinstance(value, dict)
    return value


@pytest.mark.contract
def test_authoritative_v2_open_and_chunk_fixture() -> None:
    fixture = _fixture()
    FileAssetReadRequestV2.model_validate(fixture["request"])
    FileReadHandleV2.model_validate(fixture["handle"])
    FileByteChunkV2.model_validate(fixture["chunk"])


@pytest.mark.contract
@pytest.mark.parametrize(
    ("path", "value"),
    [
        (("handle", "descriptor", "snapshot", "provider_version"), "3"),
        (("handle", "descriptor", "snapshot", "provider_checksum"), "0" * 32),
        (("chunk", "checksum_sha256"), "0" * 64),
    ],
)
def test_mutated_or_cross_binding_v2_evidence_is_rejected(
    path: tuple[str, ...], value: str
) -> None:
    fixture = copy.deepcopy(_fixture())
    target: object = fixture
    for key in path[:-1]:
        assert isinstance(target, dict)
        target = target[key]
    assert isinstance(target, dict)
    target[path[-1]] = value
    model = FileByteChunkV2 if path[0] == "chunk" else FileReadHandleV2
    with pytest.raises(ValidationError):
        model.model_validate(fixture[path[0]])


@pytest.mark.contract
def test_v1_request_remains_unchanged() -> None:
    fixture = json.loads((ROOT / "asset-read-boundary-v1.json").read_text(encoding="utf-8"))
    AssetReadRequestV1.model_validate(fixture["request"])
