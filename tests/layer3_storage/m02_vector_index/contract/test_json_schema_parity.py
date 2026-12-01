"""Schema ↔ Python DTO parity, unknown-field and unknown-major rejection for L3-M02 V1."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from pydantic import BaseModel, ValidationError

from data_platform.layer3_storage.m02_vector_index.public.v1 import (
    VectorSearchRequestV1,
    VectorSearchResponseV1,
    VectorVisibilityCommandV1,
    VectorVisibilityResultV1,
    VectorWriteRequestV1,
    VectorWriteResultV1,
)
from data_platform.layer3_storage.m02_vector_index.public.v1.search import (
    DenseQueryV1,
    LexicalQueryV1,
    VectorSearchHitV1,
)
from data_platform.layer3_storage.m02_vector_index.public.v1.write import (
    DenseVectorItemV1,
    EmbeddingProfileItemV1,
    LexicalVectorItemV1,
    VectorChunkItemV1,
    VocabularyTermItemV1,
)

CONTRACTS = Path("specs/l3-m02-vector-index/contracts")
PARITY: dict[str, dict[str, type[BaseModel]]] = {
    "vector-write-v1.schema.json": {
        "request": VectorWriteRequestV1,
        "result": VectorWriteResultV1,
        "chunk": VectorChunkItemV1,
        "profile": EmbeddingProfileItemV1,
        "dense": DenseVectorItemV1,
        "lexical": LexicalVectorItemV1,
        "vocabularyTerm": VocabularyTermItemV1,
    },
    "vector-search-v1.schema.json": {
        "request": VectorSearchRequestV1,
        "response": VectorSearchResponseV1,
        "denseQuery": DenseQueryV1,
        "lexicalQuery": LexicalQueryV1,
        "hit": VectorSearchHitV1,
    },
    "vector-visibility-v1.schema.json": {
        "command": VectorVisibilityCommandV1,
        "result": VectorVisibilityResultV1,
    },
}
EXAMPLES = {
    "vector-write-v1.schema.json": (
        "vector-write-v1.json",
        {
            "chunk_page": VectorWriteRequestV1,
            "dense_page": VectorWriteRequestV1,
            "replay": VectorWriteResultV1,
            "checksum_conflict": VectorWriteResultV1,
        },
    ),
    "vector-search-v1.schema.json": (
        "vector-search-v1.json",
        {
            "dense": VectorSearchRequestV1,
            "lexical_pinned": VectorSearchRequestV1,
            "ok": VectorSearchResponseV1,
            "denied": VectorSearchResponseV1,
        },
    ),
    "vector-visibility-v1.schema.json": (
        "vector-visibility-v1.json",
        {
            "activate": VectorVisibilityCommandV1,
            "applied": VectorVisibilityResultV1,
            "stale_head": VectorVisibilityResultV1,
            "revoke": VectorVisibilityCommandV1,
        },
    ),
}


def _load(name: str) -> dict[str, Any]:
    return json.loads((CONTRACTS / name).read_text(encoding="utf-8"))


@pytest.mark.contract
@pytest.mark.parametrize("schema_name", sorted(PARITY))
def test_schema_properties_equal_dto_fields(schema_name: str) -> None:
    schema = _load(schema_name)
    Draft202012Validator.check_schema(schema)
    for definition, model in PARITY[schema_name].items():
        properties = set(schema["$defs"][definition]["properties"])
        assert properties == set(model.model_fields), (schema_name, definition)
        assert schema["$defs"][definition]["additionalProperties"] is False


@pytest.mark.contract
@pytest.mark.parametrize("schema_name", sorted(EXAMPLES))
def test_examples_validate_against_schema_and_dto(schema_name: str) -> None:
    example_name, bindings = EXAMPLES[schema_name]
    validator = Draft202012Validator(_load(schema_name), format_checker=FormatChecker())
    examples = _load(f"examples/{example_name}")
    for key, model in bindings.items():
        validator.validate(examples[key])
        assert model.model_validate(examples[key]).model_dump(mode="json") == examples[key]


@pytest.mark.contract
@pytest.mark.parametrize(
    ("example_name", "key", "model"),
    [
        ("vector-write-v1.json", "chunk_page", VectorWriteRequestV1),
        ("vector-search-v1.json", "dense", VectorSearchRequestV1),
        ("vector-visibility-v1.json", "activate", VectorVisibilityCommandV1),
    ],
)
def test_unknown_fields_and_unknown_majors_fail_closed(
    example_name: str, key: str, model: type[BaseModel]
) -> None:
    example = _load(f"examples/{example_name}")[key]
    with pytest.raises(ValidationError):
        model.model_validate({**example, "unexpected": True})
    with pytest.raises(ValidationError):
        model.model_validate({**example, "schema_version": "2.0"})
    with pytest.raises(ValidationError):
        model.model_validate({**example, "contract": example["contract"].replace(".v1", ".v2")})
