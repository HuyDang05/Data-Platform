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

EXAMPLES = Path("specs/l4-m06-metadata-lineage-retriever/contracts/examples")


def _example(name: str) -> dict[str, object]:
    return json.loads((EXAMPLES / name).read_text(encoding="utf-8"))


@pytest.mark.integration
def test_composition_is_disabled_by_default_and_makes_no_success_claim() -> None:
    facade = build_metadata_lineage_retriever()
    authority = facade.authority(
        SnapshotAuthorityRequestV1.model_validate(_example("current-authority-request-v1.json"))
    )
    lineage = facade.execute(
        MetadataLineageExecutionV1.model_validate(_example("pdf-lineage-execution-v1.json"))
    )
    assert authority.status == "NOT_READY"
    assert authority.port_call_count == 0
    assert authority.binding is None
    assert lineage.status == "STORE_UNAVAILABLE"
    assert lineage.port_call_count == 0
    assert not lineage.chains


@pytest.mark.integration
def test_selective_flag_does_not_claim_wiring_or_mutate_persistence() -> None:
    request = MetadataLineageExecutionV1.model_validate(_example("pdf-lineage-execution-v1.json"))
    result = build_metadata_lineage_retriever(lineage_enabled=True).execute(request)
    assert result.status == "STORE_UNAVAILABLE"
    assert result.safe_error is not None
    assert result.safe_error.code == "L4-M06-ADAPTER-NOT-WIRED"
    assert result.port_call_count == result.page_count == 0
