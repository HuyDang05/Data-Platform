from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from data_platform.layer4_access.m06_metadata_lineage_retriever.public.v1 import (
    MetadataLineageExecutionV1,
    MetadataLineageResultV1,
    SnapshotAuthorityRequestV1,
    SnapshotAuthorityResultV1,
)

EXAMPLES = Path("specs/l4-m06-metadata-lineage-retriever/contracts/examples")


def _value(name: str) -> dict[str, object]:
    return json.loads((EXAMPLES / name).read_text(encoding="utf-8"))


@pytest.mark.contract
@pytest.mark.parametrize(
    ("model", "name"),
    [
        (SnapshotAuthorityRequestV1, "current-authority-request-v1.json"),
        (SnapshotAuthorityResultV1, "current-authority-success-v1.json"),
        (MetadataLineageExecutionV1, "pdf-lineage-execution-v1.json"),
        (MetadataLineageResultV1, "pdf-lineage-complete-v1.json"),
    ],
)
def test_unknown_field_and_major_are_rejected(model: type, name: str) -> None:
    value = _value(name)
    value["unknown"] = True
    with pytest.raises(ValidationError):
        model.model_validate(value)
    value = _value(name)
    value["schema_version"] = "2.0"
    with pytest.raises(ValidationError):
        model.model_validate(value)


@pytest.mark.contract
def test_authority_result_requires_exclusive_success_or_error_payload() -> None:
    value = _value("current-authority-success-v1.json")
    value["safe_error"] = {
        "code": "L4-M06-INVALID",
        "retryability": "NOT_RETRYABLE",
        "owner_category": "L4_M06",
    }
    with pytest.raises(ValidationError):
        SnapshotAuthorityResultV1.model_validate(value)


@pytest.mark.contract
def test_execution_discriminator_and_cursor_profile_are_closed() -> None:
    value = _value("pdf-lineage-execution-v1.json")
    value["directive"]["directive_kind"] = "CATALOG"  # type: ignore[index]
    with pytest.raises(ValidationError):
        MetadataLineageExecutionV1.model_validate(value)
