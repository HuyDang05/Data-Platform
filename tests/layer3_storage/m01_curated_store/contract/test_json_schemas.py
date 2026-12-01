from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

from data_platform.layer3_storage.m01_curated_store.public.v1 import (
    CuratedReadRequestV1,
    CuratedReadResponseV1,
    CuratedVisibilityCommandV1,
    CuratedVisibilityResultV1,
    CuratedWriteRequestV1,
    CuratedWriteResultV1,
)

ROOT = Path("specs/l3-m01-curated-store/contracts")


def _object(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(value, dict)
    return value


def test_schemas_examples_and_runtime_models_are_in_parity() -> None:
    schemas = {path.name: _object(path) for path in ROOT.glob("*.schema.json")}
    registry: Registry[Any] = Registry()
    for schema in schemas.values():
        Draft202012Validator.check_schema(schema)
        registry = registry.with_resource(str(schema["$id"]), Resource.from_contents(schema))

    cases = {
        "curated-write-v1.schema.json": (
            "curated-write-v1.json",
            {
                "valid": CuratedWriteRequestV1,
                "replay": CuratedWriteResultV1,
                "checksum_conflict": CuratedWriteResultV1,
            },
        ),
        "curated-read-v1.schema.json": (
            "curated-read-v1.json",
            {
                "current": CuratedReadRequestV1,
                "pinned": CuratedReadRequestV1,
                "cursor": CuratedReadRequestV1,
                "denied": CuratedReadResponseV1,
            },
        ),
        "curated-visibility-v1.schema.json": (
            "curated-visibility-v1.json",
            {
                "activate": CuratedVisibilityCommandV1,
                "replay": CuratedVisibilityResultV1,
                "revoke": CuratedVisibilityCommandV1,
                "stale_head": CuratedVisibilityResultV1,
            },
        ),
    }
    for schema_name, (example_name, models) in cases.items():
        examples = _object(ROOT / "examples" / example_name)
        validator = Draft202012Validator(
            schemas[schema_name], registry=registry, format_checker=FormatChecker()
        )
        for key, model in models.items():
            validator.validate(examples[key])
            model.model_validate(examples[key])
