"""Executable schema/runtime parity checks for the L2-M03 public boundary."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from pydantic import BaseModel, ValidationError
from referencing import Registry, Resource

from data_platform.layer2_processing.m03_document_extraction.public.v1 import (
    CitationLocatorV1,
    DocumentElementV1,
    DocumentExtractionBatchReadRequestV1,
    DocumentExtractionBatchReferenceV1,
    DocumentExtractionPageV1,
    DocumentVersionV1,
    ExtractionCheckpointV1,
)

ROOT = Path("specs/l2-m03-document-extraction/contracts")
MODELS: dict[str, type[BaseModel]] = {
    "citation-locator-v1": CitationLocatorV1,
    "document-element-v1": DocumentElementV1,
    "document-extraction-batch-read-request-v1": DocumentExtractionBatchReadRequestV1,
    "document-extraction-batch-reference-v1": DocumentExtractionBatchReferenceV1,
    "document-extraction-page-v1": DocumentExtractionPageV1,
    "document-version-v1": DocumentVersionV1,
    "extraction-checkpoint-v1": ExtractionCheckpointV1,
}


def _load(path: Path) -> dict[str, object]:
    value = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(value, dict)
    return value


@pytest.mark.contract
@pytest.mark.parametrize(("name", "model"), MODELS.items())
def test_examples_validate_against_schema_and_runtime(name: str, model: type[BaseModel]) -> None:
    schemas = [_load(path) for path in ROOT.glob("*.schema.json")]
    registry: Registry[object] = Registry()
    for schema in schemas:
        registry = registry.with_resource(str(schema["$id"]), Resource.from_contents(schema))
    schema = _load(ROOT / f"{name}.schema.json")
    example = _load(ROOT / "examples" / f"{name}.json")
    Draft202012Validator(schema, registry=registry, format_checker=FormatChecker()).validate(
        example
    )
    model.model_validate(example)


@pytest.mark.contract
@pytest.mark.parametrize(("name", "model"), MODELS.items())
def test_public_contracts_reject_unknown_fields(name: str, model: type[BaseModel]) -> None:
    example = _load(ROOT / "examples" / f"{name}.json")
    example["document_body"] = "must never cross this boundary"
    with pytest.raises(ValidationError):
        model.model_validate(example)


@pytest.mark.contract
def test_unknown_major_and_partial_document_are_rejected() -> None:
    document = _load(ROOT / "examples/document-version-v1.json")
    document["schema_version"] = "2.0"
    with pytest.raises(ValidationError):
        DocumentVersionV1.model_validate(document)
    document["schema_version"] = "1.0"
    document["completeness"] = "PARTIAL"
    with pytest.raises(ValidationError):
        DocumentVersionV1.model_validate(document)


@pytest.mark.contract
def test_locator_union_and_checksum_bindings_fail_closed() -> None:
    locator = _load(ROOT / "examples/citation-locator-v1.json")
    bad_locator = copy.deepcopy(locator)
    assert isinstance(bad_locator["location"], dict)
    bad_locator["location"]["format"] = "CSV"
    with pytest.raises(ValidationError):
        CitationLocatorV1.model_validate(bad_locator)

    page = _load(ROOT / "examples/document-extraction-page-v1.json")
    page["document_version_id"] = "0" * 64
    with pytest.raises(ValidationError):
        DocumentExtractionPageV1.model_validate(page)
