from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from data_platform.layer4.structured_retriever.public.v1 import (
    SafeErrorV1,
    StructuredExecutionRequestV1,
    StructuredRetrievalResultV1,
)

ROOT = Path("specs/020-l4-m03-structured-data-retriever/contracts/examples")


@pytest.mark.contract
def test_result_examples_are_strict_and_status_consistent() -> None:
    success = StructuredRetrievalResultV1.model_validate_json(
        (ROOT / "exact-entity-success-v1.json").read_text()
    )
    blocked = StructuredRetrievalResultV1.model_validate_json(
        (ROOT / "filter-unsupported-v1.json").read_text()
    )
    assert len(success.hits) == 1 and success.error is None
    assert blocked.port_call_count == 0 and blocked.error is not None


@pytest.mark.contract
def test_contradictory_result_shapes_are_rejected() -> None:
    value = json.loads((ROOT / "filter-unsupported-v1.json").read_text())
    value["hits"] = json.loads((ROOT / "exact-entity-success-v1.json").read_text())["hits"]
    with pytest.raises(ValidationError):
        StructuredRetrievalResultV1.model_validate(value)


@pytest.mark.contract
def test_safe_error_grammar_is_owner_scoped() -> None:
    with pytest.raises(ValidationError):
        SafeErrorV1(code="L3-M01-FORBIDDEN", retryable=False, safe_message="denied")


@pytest.mark.contract
def test_execution_request_requires_tagged_query_and_projection() -> None:
    schema = json.loads(
        Path(
            "specs/020-l4-m03-structured-data-retriever/contracts/structured-execution-v1.schema.json"
        ).read_text()
    )
    assert "structured_query" in schema["required"]
    assert "projection_version" in schema["properties"]["binding"]["required"]
    assert StructuredExecutionRequestV1.model_fields["structured_query"].is_required()
