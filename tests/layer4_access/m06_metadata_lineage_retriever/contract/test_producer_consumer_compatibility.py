from __future__ import annotations

import json
from pathlib import Path

import pytest

from data_platform.layer4_access.m06_metadata_lineage_retriever.composition import (
    build_metadata_lineage_retriever,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.public.v1 import (
    MetadataLineageExecutionV1,
    SnapshotAuthorityRequestV1,
)

ROOT = Path("specs/l4-m06-metadata-lineage-retriever/contracts")


def _example(name: str) -> dict[str, object]:
    return json.loads((ROOT / "examples" / name).read_text(encoding="utf-8"))


def test_d01_d10_dependency_ledger_remains_explicit_and_owned() -> None:
    ledger = (ROOT / "producer-dependencies.md").read_text(encoding="utf-8")
    for number in range(1, 11):
        assert f"D-{number:02d}" in ledger
    assert "No internal table, ORM object or unversioned DTO" in ledger


@pytest.mark.parametrize("enabled", [False, True])
def test_unwired_draft_authority_never_becomes_success(enabled: bool) -> None:
    request = SnapshotAuthorityRequestV1.model_validate(
        _example("current-authority-request-v1.json")
    )
    result = build_metadata_lineage_retriever(authority_enabled=enabled).authority(request)
    assert result.status == "NOT_READY"
    assert result.binding is None
    assert result.port_call_count == 0


def test_unavailable_catalog_and_lineage_are_closed_without_fallback() -> None:
    lineage = MetadataLineageExecutionV1.model_validate(_example("pdf-lineage-execution-v1.json"))
    facade = build_metadata_lineage_retriever()
    result = facade.execute(lineage)
    assert result.status == "STORE_UNAVAILABLE"
    assert not result.chains and not result.catalog_items
    assert result.port_call_count == 0
