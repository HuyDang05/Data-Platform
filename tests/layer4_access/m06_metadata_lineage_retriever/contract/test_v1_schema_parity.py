from __future__ import annotations

import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from data_platform.layer4_access.m06_metadata_lineage_retriever.public.v1 import (
    MetadataLineageExecutionV1,
    MetadataLineageResultV1,
    SnapshotAuthorityRequestV1,
    SnapshotAuthorityResultV1,
)

ROOT = Path("specs/l4-m06-metadata-lineage-retriever/contracts")
MODELS = {
    "data-platform.l4.m06.snapshot-authority-request.v1": SnapshotAuthorityRequestV1,
    "data-platform.l4.m06.snapshot-authority-result.v1": SnapshotAuthorityResultV1,
    "data-platform.l4.m06.metadata-lineage-execution.v1": MetadataLineageExecutionV1,
    "data-platform.l4.m06.metadata-lineage-result.v1": MetadataLineageResultV1,
}


@pytest.mark.contract
def test_all_schemas_and_examples_validate() -> None:
    schemas = {}
    for path in ROOT.glob("*.schema.json"):
        schema = json.loads(path.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        schemas[schema["properties"]["contract"]["const"]] = schema
    examples = list((ROOT / "examples").glob("*.json"))
    assert len(schemas) == 4
    assert len(examples) == 6
    for path in examples:
        value = json.loads(path.read_text(encoding="utf-8"))
        Draft202012Validator(schemas[value["contract"]]).validate(value)
        public = MODELS[value["contract"]].model_validate(value)
        assert public.model_dump(mode="json", exclude_unset=True) == value
