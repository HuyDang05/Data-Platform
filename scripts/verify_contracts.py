"""Verify the executable foundation contract registry against runtime OpenAPI."""

from __future__ import annotations

import argparse
import json
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from data_platform.foundation.api.app import create_app
from data_platform.foundation.contracts.health import HealthObservation
from data_platform.foundation.contracts.smoke import (
    SmokeRunRequest,
    SmokeRunResponse,
    SmokeTaskMessageV1,
)
from data_platform.shared.contracts.errors import ErrorEnvelope

PROJECT_ROOT = Path(__file__).resolve().parents[1]
EXPECTED_PATHS = frozenset(
    {
        "/health",
        "/api/v1/smoke-runs",
        "/api/v1/smoke-runs/{task_id}",
    }
)
CONTRACT_REGISTRY: Mapping[str, type[BaseModel]] = {
    "foundation.health.v1": HealthObservation,
    "foundation.smoke.request.v1": SmokeRunRequest,
    "foundation.smoke.response.v1": SmokeRunResponse,
    "foundation.smoke.task.v1": SmokeTaskMessageV1,
    "shared.error.v1": ErrorEnvelope,
}


class ContractViolation(ValueError):
    """Raised when the executable registry and public API diverge."""


@dataclass(frozen=True, slots=True)
class ContractReport:
    """Stable summary of the verified foundation contract surface."""

    status: str
    registry_entries: tuple[str, ...]
    paths: tuple[str, ...]
    schema_count: int


def _mapping(value: object, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ContractViolation(f"{label} must be an object")
    return value


def _validate_local_references(document: Mapping[str, object]) -> None:
    serialized = json.dumps(document, sort_keys=True)
    for token in serialized.split('"$ref": "')[1:]:
        reference = token.split('"', 1)[0]
        if not reference.startswith("#/components/schemas/"):
            raise ContractViolation(f"external OpenAPI reference is forbidden: {reference}")
        schema_name = reference.rsplit("/", 1)[-1]
        components = _mapping(document.get("components"), "OpenAPI components")
        schemas = _mapping(components.get("schemas"), "OpenAPI schemas")
        if schema_name not in schemas:
            raise ContractViolation(f"unresolved OpenAPI schema reference: {schema_name}")


def verify_contracts() -> ContractReport:
    """Validate every registered schema and its foundation runtime surface."""
    for name, model in CONTRACT_REGISTRY.items():
        schema = model.model_json_schema()
        if schema.get("type") != "object":
            raise ContractViolation(f"{name} must be an object schema")
        json.dumps(schema, sort_keys=True)

    document = create_app().openapi()
    paths = _mapping(document.get("paths"), "OpenAPI paths")
    if frozenset(paths) != EXPECTED_PATHS:
        raise ContractViolation(
            f"foundation paths changed: expected {sorted(EXPECTED_PATHS)}, got {sorted(paths)}"
        )
    info = _mapping(document.get("info"), "OpenAPI info")
    if info.get("title") != "Data Platform Foundation API":
        raise ContractViolation("unexpected OpenAPI title")
    components = _mapping(document.get("components"), "OpenAPI components")
    schemas = _mapping(components.get("schemas"), "OpenAPI schemas")
    for required in (
        "HealthObservation",
        "SmokeRunRequest",
        "SmokeRunResponse",
        "ErrorEnvelope",
    ):
        if required not in schemas:
            raise ContractViolation(f"runtime OpenAPI is missing {required}")
    _validate_local_references(document)
    return ContractReport(
        status="passed",
        registry_entries=tuple(sorted(CONTRACT_REGISTRY)),
        paths=tuple(sorted(paths)),
        schema_count=len(schemas),
    )


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    arguments = _parser().parse_args(argv)
    try:
        report = verify_contracts()
    except ContractViolation as error:
        payload = {"status": "failed", "error": str(error)}
        print(json.dumps(payload) if arguments.json else f"Contract verification failed: {error}")
        return 1
    payload = asdict(report)
    print(json.dumps(payload, sort_keys=True) if arguments.json else "Contract verification passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
