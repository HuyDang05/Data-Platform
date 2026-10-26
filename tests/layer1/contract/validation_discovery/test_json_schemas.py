"""Validate every L1-M03 JSON Schema and canonical example."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

CONTRACT_ROOT = (
    Path(__file__).resolve().parents[4] / "specs" / "003-l1-m03-validation-discovery" / "contracts"
)

EXAMPLES: dict[str, tuple[str, str | None]] = {
    "asset-read-boundary-v1.schema.json": ("asset-read-boundary-v1.json", None),
    "asset-eligibility-v1.schema.json": ("asset-eligibility-v1.json", None),
    "validation-result-v1.schema.json": ("run-results-v1.json", "validation"),
    "discovery-result-v1.schema.json": ("run-results-v1.json", "discovery"),
    "technical-discovery-page-v1.schema.json": ("technical-discovery-page-v1.json", None),
    "observed-health-v1.schema.json": ("observed-health-v1.json", None),
    "source-manifest-v1.schema.json": ("source-manifest-v1.json", None),
    "connector-read-reference-v1.schema.json": ("connector-read-reference-v1.json", None),
    "m03-publication-fact-v1.schema.json": ("publication-coordination-v1.json", "publication_fact"),
    "reference-revoke-outcome-v2.schema.json": (
        "publication-coordination-v1.json",
        "revoke_outcome_v2",
    ),
    "problem-details-v2.schema.json": ("problem-details-v2.json", None),
}


def _load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(value, dict)
    return value


def _registry() -> Registry[Any]:
    registry: Registry[Any] = Registry()
    for path in sorted(CONTRACT_ROOT.glob("*.schema.json")):
        schema = _load(path)
        Draft202012Validator.check_schema(schema)
        registry = registry.with_resource(str(schema["$id"]), Resource.from_contents(schema))
    return registry


@pytest.mark.contract
@pytest.mark.parametrize(("schema_name", "fixture"), EXAMPLES.items())
def test_canonical_example_matches_schema(
    schema_name: str, fixture: tuple[str, str | None]
) -> None:
    example_name, key = fixture
    schema = _load(CONTRACT_ROOT / schema_name)
    example = _load(CONTRACT_ROOT / "examples" / example_name)
    instance: object = example if key is None else example[key]
    Draft202012Validator(
        schema,
        registry=_registry(),
        format_checker=FormatChecker(),
    ).validate(instance)


@pytest.mark.contract
def test_all_event_examples_match_schema() -> None:
    schema = _load(CONTRACT_ROOT / "event-envelope-v1.schema.json")
    events = _load(CONTRACT_ROOT / "examples" / "event-envelope-v1.json")["events"]
    validator = Draft202012Validator(
        schema, registry=_registry(), format_checker=FormatChecker()
    )
    assert isinstance(events, list) and len(events) == 6
    for event in events:
        validator.validate(event)


@pytest.mark.contract
def test_contracts_forbid_unknown_fields_and_sensitive_examples() -> None:
    for path in sorted(CONTRACT_ROOT.glob("*.schema.json")):
        serialized = path.read_text(encoding="utf-8").lower()
        assert '"additionalproperties": false' in serialized
    examples = "\n".join(
        path.read_text(encoding="utf-8").lower()
        for path in sorted((CONTRACT_ROOT / "examples").glob("*.json"))
    )
    for forbidden in ('"password"', '"secret"', '"access_token"', '"private_key"'):
        assert forbidden not in examples
