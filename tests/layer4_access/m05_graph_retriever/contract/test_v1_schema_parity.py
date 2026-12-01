"""Machine-verifiable parity between checked-in schemas, examples and Pydantic DTOs."""

import json
from pathlib import Path

import jsonschema
import pytest
from pydantic import ValidationError

from data_platform.layer4_access.m05_graph_retriever.public.v1 import (
    GraphExecutionRequestV1,
    GraphRetrievalResultV1,
)
from tests.layer4_access.support.graph_retriever_support import EXAMPLES, public_request_data

CONTRACTS = Path("specs/l4-m05-graph-retriever/contracts")


@pytest.mark.contract
def test_every_example_validates_against_schema_and_runtime_model() -> None:
    schemas = {
        "data-platform.l4.m05.graph-execution.v1": json.loads(
            (CONTRACTS / "graph-execution-v1.schema.json").read_text()
        ),
        "data-platform.l4.m05.graph-result.v1": json.loads(
            (CONTRACTS / "graph-result-v1.schema.json").read_text()
        ),
    }
    models = {
        "data-platform.l4.m05.graph-execution.v1": GraphExecutionRequestV1,
        "data-platform.l4.m05.graph-result.v1": GraphRetrievalResultV1,
    }
    for example in EXAMPLES.glob("*.json"):
        payload = json.loads(example.read_text())
        jsonschema.Draft202012Validator(schemas[payload["contract"]]).validate(payload)
        models[payload["contract"]].model_validate(payload)


@pytest.mark.contract
def test_runtime_and_schema_share_top_level_required_fields() -> None:
    pairs = (
        (GraphExecutionRequestV1, "graph-execution-v1.schema.json"),
        (GraphRetrievalResultV1, "graph-result-v1.schema.json"),
    )
    for model, filename in pairs:
        checked_in = json.loads((CONTRACTS / filename).read_text())
        runtime = model.model_json_schema()
        assert set(checked_in["required"]) == set(runtime["required"])
        assert set(checked_in["properties"]) == set(runtime["properties"])


@pytest.mark.contract
def test_unknown_field_and_major_are_rejected() -> None:
    payload = public_request_data()
    payload["unknown"] = True
    with pytest.raises(ValidationError):
        GraphExecutionRequestV1.model_validate(payload)
    payload.pop("unknown")
    payload["schema_version"] = "2.0"
    with pytest.raises(ValidationError):
        GraphExecutionRequestV1.model_validate(payload)
