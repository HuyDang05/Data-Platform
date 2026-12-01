"""Machine-check L1-M02 Draft 2020-12 schemas and examples."""

import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker, ValidationError
from referencing import Registry, Resource

ROOT = Path("specs/002-l1-m02-connector-adapters/contracts")


def _documents() -> tuple[tuple[Path, dict[str, object]], ...]:
    return tuple(
        (path, json.loads(path.read_text(encoding="utf-8"))) for path in ROOT.glob("*.schema.json")
    )


def test_all_schemas_and_matching_examples_validate() -> None:
    documents = _documents()
    registry: Registry[object] = Registry()
    for _, schema in documents:
        Draft202012Validator.check_schema(schema)
        registry = registry.with_resource(str(schema["$id"]), Resource.from_contents(schema))
    for path, schema in documents:
        example_name = path.name.replace(".schema.json", ".json")
        example = json.loads((ROOT / "examples" / example_name).read_text(encoding="utf-8"))
        Draft202012Validator(schema, registry=registry, format_checker=FormatChecker()).validate(
            example
        )


@pytest.mark.parametrize("field", ["payload", "records", "business_response"])
def test_discovery_rejects_payload_fields(field: str) -> None:
    schema = json.loads((ROOT / "technical-discovery-v1.schema.json").read_text(encoding="utf-8"))
    example = json.loads(
        (ROOT / "examples/technical-discovery-v1.json").read_text(encoding="utf-8")
    )
    example["items"][0][field] = []
    with pytest.raises(ValidationError):
        Draft202012Validator(schema).validate(example)


@pytest.mark.parametrize(
    ("field", "value"),
    [("status", "UNKNOWN"), ("checksum", "not-a-checksum"), ("adapter_key", "oracle")],
)
def test_descriptor_rejects_wrong_enums_and_checksum(field: str, value: str) -> None:
    schema = json.loads((ROOT / "adapter-descriptor-v1.schema.json").read_text(encoding="utf-8"))
    example = json.loads((ROOT / "examples/adapter-descriptor-v1.json").read_text(encoding="utf-8"))
    example[field] = value
    with pytest.raises(ValidationError):
        Draft202012Validator(schema).validate(example)
