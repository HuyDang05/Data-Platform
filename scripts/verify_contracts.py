"""Verify reviewed HTTP and queue contracts against executable producers."""

from __future__ import annotations

import argparse
import json
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, cast

import yaml
from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError, ValidationError

from data_platform.foundation.api.app import create_app
from data_platform.foundation.contracts.smoke import SmokeTaskMessageV1

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONTRACT_ROOT = PROJECT_ROOT / "specs" / "001-project-bootstrap" / "contracts"
REVIEWED_OPENAPI = CONTRACT_ROOT / "openapi.yaml"
REVIEWED_QUEUE_SCHEMA = CONTRACT_ROOT / "smoke-task.schema.json"
F001_CONTRACT_ROOT = PROJECT_ROOT / "specs" / "002-register-postgresql-source" / "contracts"
F001_REVIEWED_OPENAPI = F001_CONTRACT_ROOT / "openapi.yaml"
F001_REVIEWED_QUEUE_SCHEMA = F001_CONTRACT_ROOT / "operation-task.schema.json"
F002_CONTRACT_ROOT = PROJECT_ROOT / "specs" / "003-discover-pdf-collection" / "contracts"
F002_REVIEWED_OPENAPI = F002_CONTRACT_ROOT / "openapi.yaml"
F002_REVIEWED_QUEUE_SCHEMA = F002_CONTRACT_ROOT / "operation-task.schema.json"
F003_CONTRACT_ROOT = PROJECT_ROOT / "specs" / "004-discover-rest-mcp-capabilities" / "contracts"
F003_REVIEWED_OPENAPI = F003_CONTRACT_ROOT / "openapi.yaml"
F003_REVIEWED_QUEUE_SCHEMA = F003_CONTRACT_ROOT / "operation-task.schema.json"
F004_CONTRACT_ROOT = PROJECT_ROOT / "specs" / "005-retrieve-documentation-context" / "contracts"
F004_REVIEWED_OPENAPI = F004_CONTRACT_ROOT / "openapi.yaml"
F004_REVIEWED_QUEUE_SCHEMA = F004_CONTRACT_ROOT / "operation-task-v2.schema.json"
F004_CONTEXT_PACKAGE_SCHEMA = F004_CONTRACT_ROOT / "context-package.schema.json"
F005_CONTRACT_ROOT = PROJECT_ROOT / "specs" / "006-semantic-metadata-classification" / "contracts"
F005_REVIEWED_OPENAPI = F005_CONTRACT_ROOT / "openapi.yaml"
F005_REVIEWED_QUEUE_SCHEMA = F005_CONTRACT_ROOT / "operation-task-v3.schema.json"
F005_PROPOSAL_SCHEMA = F005_CONTRACT_ROOT / "annotation-proposal.schema.json"
F006_CONTRACT_ROOT = PROJECT_ROOT / "specs" / "007-hitl-review-enrichment" / "contracts"
F006_REVIEWED_OPENAPI = F006_CONTRACT_ROOT / "openapi.yaml"
F006_EVENTS_SCHEMA = F006_CONTRACT_ROOT / "review-events.schema.json"
F006_PUBLISH_SCHEMA = F006_CONTRACT_ROOT / "publish-eligibility.schema.json"
F006_VERIFIED_SCHEMA = F006_CONTRACT_ROOT / "verified-annotation.schema.json"
F007_CONTRACT_ROOT = PROJECT_ROOT / "specs" / "008-publish-catalog-handoff" / "contracts"
F007_REVIEWED_OPENAPI = F007_CONTRACT_ROOT / "openapi.yaml"
F007_TASK_SCHEMA = F007_CONTRACT_ROOT / "catalog-publication-task.schema.json"
F007_PLAN_SCHEMA = F007_CONTRACT_ROOT / "processing-plan.schema.json"
F007_EVENTS_SCHEMA = F007_CONTRACT_ROOT / "publication-events.schema.json"
F008_CONTRACT_ROOT = PROJECT_ROOT / "specs" / "009-layer2-intake-bootstrap" / "contracts"
F008_REVIEWED_OPENAPI = F008_CONTRACT_ROOT / "openapi.yaml"
F008_TASK_SCHEMA = F008_CONTRACT_ROOT / "layer2-intake-task.schema.json"
F008_PLAN_VIEW_SCHEMA = F008_CONTRACT_ROOT / "processing-plan-view.schema.json"
F008_EVENTS_SCHEMA = F008_CONTRACT_ROOT / "layer1-asset-published.schema.json"
F009_CONTRACT_ROOT = PROJECT_ROOT / "specs" / "010-postgresql-extraction-quality" / "contracts"
F009_REVIEWED_OPENAPI = F009_CONTRACT_ROOT / "openapi.yaml"
F009_TASK_SCHEMA = F009_CONTRACT_ROOT / "layer2-structured-processing-task.schema.json"
F009_MANIFEST_SCHEMA = F009_CONTRACT_ROOT / "structured-processing-manifest.schema.json"
F009_COMPLETED_SCHEMA = F009_CONTRACT_ROOT / "layer2-structured-processing-completed.schema.json"
F009_QUALITY_SCHEMA = F009_CONTRACT_ROOT / "quality-report.schema.json"
F009_NORMALIZED_SCHEMA = F009_CONTRACT_ROOT / "normalized-customer-record.schema.json"

_HTTP_SCHEMA_ALIASES = {
    "HealthResponse": "HealthObservation",
    "SmokeRun": "SmokeRunResponse",
    "StandardError": "ErrorEnvelope",
}
_PUBLIC_SCHEMAS = (
    "ApplicationBuild",
    "DependencyCheck",
    "HealthChecks",
    "HealthScope",
    "HealthResponse",
    "SmokePayload",
    "SmokeRunRequest",
    "SmokeResult",
    "SmokeFailure",
    "SmokeRun",
)
_SCHEMA_KEYS = frozenset(
    {
        "additionalProperties",
        "const",
        "enum",
        "format",
        "items",
        "maxLength",
        "maximum",
        "minItems",
        "minLength",
        "minimum",
        "pattern",
        "properties",
        "required",
        "type",
        "uniqueItems",
    }
)


class ContractViolation(ValueError):
    """A reviewed contract is invalid or differs from executable behavior."""


@dataclass(frozen=True, slots=True)
class ContractReport:
    openapi_operations: int
    compared_schemas: int
    queue_examples: int


@dataclass(frozen=True, slots=True)
class ReviewedContractReport:
    """Structural evidence for a reviewed contract without a runtime producer yet."""

    openapi_operations: int
    openapi_schemas: int
    local_references: int
    queue_examples: int


@dataclass(frozen=True, slots=True)
class F002ReviewedContractReport(ReviewedContractReport):
    """F002 structural evidence plus explicit F001 compatibility checks."""

    queue_v1_compatible: bool
    versioned_http_surfaces: bool


def _mapping(value: object, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ContractViolation(f"{label} must be an object")
    return cast(dict[str, Any], value)


def load_openapi(path: Path) -> dict[str, Any]:
    try:
        return _mapping(yaml.safe_load(path.read_text(encoding="utf-8")), str(path))
    except (OSError, yaml.YAMLError) as error:
        raise ContractViolation(f"invalid OpenAPI document: {path}") from error


def load_json_schema(path: Path) -> dict[str, Any]:
    try:
        return _mapping(json.loads(path.read_text(encoding="utf-8")), str(path))
    except (OSError, json.JSONDecodeError) as error:
        raise ContractViolation(f"invalid JSON Schema document: {path}") from error


def _iter_mappings(value: object) -> Sequence[Mapping[str, Any]]:
    """Flatten nested contract documents for deterministic structural validation."""
    found: list[Mapping[str, Any]] = []
    pending = [value]
    while pending:
        candidate = pending.pop()
        if isinstance(candidate, dict):
            found.append(candidate)
            pending.extend(candidate.values())
        elif isinstance(candidate, list):
            pending.extend(candidate)
    return found


def _validate_local_references(document: Mapping[str, Any]) -> int:
    reference_count = 0
    for mapping in _iter_mappings(document):
        reference = mapping.get("$ref")
        if reference is None:
            continue
        if not isinstance(reference, str) or not reference.startswith("#/"):
            raise ContractViolation(f"external reference is forbidden: {reference}")
        _resolve(document, mapping)
        reference_count += 1
    return reference_count


def verify_reviewed_openapi(
    path: Path = F001_REVIEWED_OPENAPI,
) -> tuple[int, int, int]:
    """Validate a reviewed OpenAPI document before its runtime routes exist."""
    reviewed = load_openapi(path)
    if reviewed.get("openapi") not in {"3.1.0", "3.1.1"}:
        raise ContractViolation(f"reviewed OpenAPI must use version 3.1.0 or 3.1.1: {path}")
    paths = _mapping(reviewed.get("paths"), "reviewed paths")
    components = _mapping(reviewed.get("components"), "reviewed components")
    schemas = _mapping(components.get("schemas"), "reviewed schemas")
    references = _validate_local_references(reviewed)

    operation_ids: list[str] = []
    for route, path_item in paths.items():
        for method, operation in _mapping(path_item, f"reviewed path {route}").items():
            if method not in {"delete", "get", "patch", "post", "put"}:
                continue
            operation_id = _mapping(operation, f"reviewed {method} {route}").get("operationId")
            if not isinstance(operation_id, str) or not operation_id:
                raise ContractViolation(f"operationId is missing at {method.upper()} {route}")
            operation_ids.append(operation_id)
    if len(operation_ids) != len(set(operation_ids)):
        raise ContractViolation("reviewed OpenAPI operationIds must be unique")

    for name, schema in schemas.items():
        try:
            Draft202012Validator.check_schema(_mapping(schema, f"reviewed schema {name}"))
        except SchemaError as error:
            raise ContractViolation(f"invalid reviewed OpenAPI schema: {name}") from error
    return len(operation_ids), len(schemas), references


def verify_reviewed_queue_schema(
    path: Path = F001_REVIEWED_QUEUE_SCHEMA,
    *,
    examples_path: Path | None = None,
) -> int:
    """Validate reviewed queue examples without coupling them to an unbuilt consumer."""
    schema = load_json_schema(path)
    try:
        Draft202012Validator.check_schema(schema)
    except SchemaError as error:
        raise ContractViolation(f"invalid JSON Schema: {path}") from error
    validator = Draft202012Validator(schema, format_checker=Draft202012Validator.FORMAT_CHECKER)
    examples_document = schema if examples_path is None else load_json_schema(examples_path)
    examples = examples_document.get("examples")
    if not isinstance(examples, list) or not examples:
        raise ContractViolation("reviewed queue schema must contain at least one valid example")
    for index, example in enumerate(examples):
        try:
            validator.validate(example)
        except ValidationError as error:
            raise ContractViolation(
                f"reviewed queue example {index} violates its schema"
            ) from error
    return len(examples)


def verify_reviewed_f001_contracts(
    openapi_path: Path = F001_REVIEWED_OPENAPI,
    queue_schema_path: Path = F001_REVIEWED_QUEUE_SCHEMA,
) -> ReviewedContractReport:
    """Read and structurally validate both reviewed F001 contracts."""
    operations, schemas, references = verify_reviewed_openapi(openapi_path)
    examples = verify_reviewed_queue_schema(queue_schema_path)
    return ReviewedContractReport(operations, schemas, references, examples)


def verify_reviewed_f002_contracts(
    openapi_path: Path = F002_REVIEWED_OPENAPI,
    queue_schema_path: Path = F002_REVIEWED_QUEUE_SCHEMA,
    *,
    f001_openapi_path: Path = F001_REVIEWED_OPENAPI,
    f001_queue_schema_path: Path = F001_REVIEWED_QUEUE_SCHEMA,
) -> F002ReviewedContractReport:
    """Validate F002 contracts and prove the frozen v1 surfaces remain isolated."""
    operations, schemas, references = verify_reviewed_openapi(openapi_path)

    f001_queue = load_json_schema(f001_queue_schema_path)
    f002_queue = load_json_schema(queue_schema_path)
    _require_expected(
        _schema_projection(f001_queue, f001_queue),
        _schema_projection(f002_queue, f002_queue),
        "f002.operation-task-v1",
    )
    _require_expected(
        _schema_projection(f002_queue, f002_queue),
        _schema_projection(f001_queue, f001_queue),
        "f001.operation-task-v1",
    )
    examples = verify_reviewed_queue_schema(
        queue_schema_path,
        examples_path=f001_queue_schema_path,
    )

    f001_paths = _mapping(load_openapi(f001_openapi_path).get("paths"), "F001 paths")
    f002_paths = _mapping(load_openapi(openapi_path).get("paths"), "F002 paths")
    if not f001_paths or not all(path.startswith("/api/v1/") for path in f001_paths):
        raise ContractViolation("F001 HTTP contract must remain exclusively under /api/v1")
    if not f002_paths or not all(path.startswith("/api/v2/") for path in f002_paths):
        raise ContractViolation("F002 HTTP contract must remain exclusively under /api/v2")
    if set(f001_paths) & set(f002_paths):
        raise ContractViolation("F001 and F002 HTTP paths must not overlap")

    return F002ReviewedContractReport(
        operations,
        schemas,
        references,
        examples,
        queue_v1_compatible=True,
        versioned_http_surfaces=True,
    )


F003ReviewedContractReport = F002ReviewedContractReport
_F003_FORBIDDEN_PATH_TOKENS = (
    "tools/call",
    "resources/read",
    "prompts/get",
    "business-operations",
)


def verify_reviewed_f003_contracts(
    openapi_path: Path = F003_REVIEWED_OPENAPI,
    queue_schema_path: Path = F003_REVIEWED_QUEUE_SCHEMA,
    *,
    f001_openapi_path: Path = F001_REVIEWED_OPENAPI,
    f002_openapi_path: Path = F002_REVIEWED_OPENAPI,
    f001_queue_schema_path: Path = F001_REVIEWED_QUEUE_SCHEMA,
    f002_queue_schema_path: Path = F002_REVIEWED_QUEUE_SCHEMA,
) -> F003ReviewedContractReport:
    """Validate F003 v3 contracts and prove frozen v1/v2/task-v1 surfaces stay isolated."""
    operations, schemas, references = verify_reviewed_openapi(openapi_path)

    f001_queue = load_json_schema(f001_queue_schema_path)
    f002_queue = load_json_schema(f002_queue_schema_path)
    f003_queue = load_json_schema(queue_schema_path)
    _require_expected(
        _schema_projection(f002_queue, f002_queue),
        _schema_projection(f003_queue, f003_queue),
        "f003.operation-task-v1",
    )
    _require_expected(
        _schema_projection(f001_queue, f001_queue),
        _schema_projection(f003_queue, f003_queue),
        "f001.operation-task-v1",
    )
    examples = verify_reviewed_queue_schema(
        queue_schema_path,
        examples_path=f001_queue_schema_path,
    )

    f001_paths = _mapping(load_openapi(f001_openapi_path).get("paths"), "F001 paths")
    f002_paths = _mapping(load_openapi(f002_openapi_path).get("paths"), "F002 paths")
    f003_paths = _mapping(load_openapi(openapi_path).get("paths"), "F003 paths")
    if not f001_paths or not all(path.startswith("/api/v1/") for path in f001_paths):
        raise ContractViolation("F001 HTTP contract must remain exclusively under /api/v1")
    if not f002_paths or not all(path.startswith("/api/v2/") for path in f002_paths):
        raise ContractViolation("F002 HTTP contract must remain exclusively under /api/v2")
    if not f003_paths or not all(path.startswith("/api/v3/") for path in f003_paths):
        raise ContractViolation("F003 HTTP contract must remain exclusively under /api/v3")
    overlapping_paths = (
        set(f001_paths) & set(f002_paths)
        or set(f001_paths) & set(f003_paths)
        or set(f002_paths) & set(f003_paths)
    )
    if overlapping_paths:
        raise ContractViolation("versioned HTTP paths must not overlap")
    if any(any(token in path for token in _F003_FORBIDDEN_PATH_TOKENS) for path in f003_paths):
        raise ContractViolation("F003 contract must not expose execution endpoints")

    return F003ReviewedContractReport(
        operations,
        schemas,
        references,
        examples,
        queue_v1_compatible=True,
        versioned_http_surfaces=True,
    )


F004ReviewedContractReport = F002ReviewedContractReport
_F004_FORBIDDEN_CONTEXT_FIELDS = ("classification", "domain", "purpose", "sensitivity")


def verify_reviewed_f004_contracts(
    openapi_path: Path = F004_REVIEWED_OPENAPI,
    queue_schema_path: Path = F004_REVIEWED_QUEUE_SCHEMA,
    context_package_path: Path = F004_CONTEXT_PACKAGE_SCHEMA,
    *,
    f001_openapi_path: Path = F001_REVIEWED_OPENAPI,
    f002_openapi_path: Path = F002_REVIEWED_OPENAPI,
    f003_openapi_path: Path = F003_REVIEWED_OPENAPI,
    f001_queue_schema_path: Path = F001_REVIEWED_QUEUE_SCHEMA,
    f003_queue_schema_path: Path = F003_REVIEWED_QUEUE_SCHEMA,
) -> F004ReviewedContractReport:
    """Validate F004 v4/task-v2/context-package and prove frozen v1-v3 stay isolated."""
    operations, schemas, references = verify_reviewed_openapi(openapi_path)
    examples = verify_reviewed_queue_schema(queue_schema_path)

    f001_queue = load_json_schema(f001_queue_schema_path)
    f003_queue = load_json_schema(f003_queue_schema_path)
    f004_queue = load_json_schema(queue_schema_path)
    _require_expected(
        _schema_projection(f001_queue, f001_queue),
        _schema_projection(f003_queue, f003_queue),
        "f004.operation-task-v1-regression",
    )
    if _schema_projection(f004_queue, f004_queue) == _schema_projection(f003_queue, f003_queue):
        raise ContractViolation("F004 operation-task v2 must be distinct from task v1")
    if f004_queue.get("properties", {}).get("schema_version", {}).get("const") != "2.0":
        raise ContractViolation("F004 operation-task schema_version must be 2.0")
    if "content" in f004_queue.get("properties", {}):
        raise ContractViolation("F004 operation-task v2 must not carry file bytes")

    context_schema = load_json_schema(context_package_path)
    try:
        Draft202012Validator.check_schema(context_schema)
    except SchemaError as error:
        raise ContractViolation(f"invalid ContextPackage schema: {context_package_path}") from error
    context_properties = _mapping(context_schema.get("properties"), "ContextPackage properties")
    if any(field in context_properties for field in _F004_FORBIDDEN_CONTEXT_FIELDS):
        raise ContractViolation("ContextPackage must not declare classification fields")
    if context_schema.get("additionalProperties") is not False:
        raise ContractViolation("ContextPackage must forbid additional properties")

    f001_paths = _mapping(load_openapi(f001_openapi_path).get("paths"), "F001 paths")
    f002_paths = _mapping(load_openapi(f002_openapi_path).get("paths"), "F002 paths")
    f003_paths = _mapping(load_openapi(f003_openapi_path).get("paths"), "F003 paths")
    f004_paths = _mapping(load_openapi(openapi_path).get("paths"), "F004 paths")
    if not f001_paths or not all(path.startswith("/api/v1/") for path in f001_paths):
        raise ContractViolation("F001 HTTP contract must remain exclusively under /api/v1")
    if not f002_paths or not all(path.startswith("/api/v2/") for path in f002_paths):
        raise ContractViolation("F002 HTTP contract must remain exclusively under /api/v2")
    if not f003_paths or not all(path.startswith("/api/v3/") for path in f003_paths):
        raise ContractViolation("F003 HTTP contract must remain exclusively under /api/v3")
    if not f004_paths or not all(path.startswith("/api/v4/") for path in f004_paths):
        raise ContractViolation("F004 HTTP contract must remain exclusively under /api/v4")
    overlapping_paths = (
        set(f001_paths) & set(f002_paths)
        or set(f001_paths) & set(f003_paths)
        or set(f001_paths) & set(f004_paths)
        or set(f002_paths) & set(f003_paths)
        or set(f002_paths) & set(f004_paths)
        or set(f003_paths) & set(f004_paths)
    )
    if overlapping_paths:
        raise ContractViolation("versioned HTTP paths must not overlap")

    return F004ReviewedContractReport(
        operations,
        schemas,
        references,
        examples,
        queue_v1_compatible=True,
        versioned_http_surfaces=True,
    )


F005ReviewedContractReport = F002ReviewedContractReport


def verify_reviewed_f005_contracts(
    openapi_path: Path = F005_REVIEWED_OPENAPI,
    queue_schema_path: Path = F005_REVIEWED_QUEUE_SCHEMA,
    proposal_schema_path: Path = F005_PROPOSAL_SCHEMA,
    *,
    f001_openapi_path: Path = F001_REVIEWED_OPENAPI,
    f002_openapi_path: Path = F002_REVIEWED_OPENAPI,
    f003_openapi_path: Path = F003_REVIEWED_OPENAPI,
    f004_openapi_path: Path = F004_REVIEWED_OPENAPI,
    f001_queue_schema_path: Path = F001_REVIEWED_QUEUE_SCHEMA,
    f004_queue_schema_path: Path = F004_REVIEWED_QUEUE_SCHEMA,
) -> F005ReviewedContractReport:
    """Validate F005 v5/task-v3/proposal and prove frozen v1-v4 stay isolated."""
    operations, schemas, references = verify_reviewed_openapi(openapi_path)
    examples = verify_reviewed_queue_schema(queue_schema_path)

    f001_queue = load_json_schema(f001_queue_schema_path)
    f003_queue = load_json_schema(F003_REVIEWED_QUEUE_SCHEMA)
    f004_queue = load_json_schema(f004_queue_schema_path)
    f005_queue = load_json_schema(queue_schema_path)
    _require_expected(
        _schema_projection(f001_queue, f001_queue),
        _schema_projection(f003_queue, f003_queue),
        "f005.operation-task-v1-regression",
    )
    if _schema_projection(f005_queue, f005_queue) == _schema_projection(f004_queue, f004_queue):
        raise ContractViolation("F005 operation-task v3 must be distinct from task v2")
    if f005_queue.get("properties", {}).get("schema_version", {}).get("const") != "3.0":
        raise ContractViolation("F005 operation-task schema_version must be 3.0")
    if f005_queue.get("properties", {}).get("operation", {}).get("const") != "classify_asset":
        raise ContractViolation("F005 operation-task operation must be classify_asset")
    for forbidden in ("content", "sample", "prompt", "chunk"):
        if forbidden in f005_queue.get("properties", {}):
            raise ContractViolation("F005 operation-task v3 must stay reference-only")

    proposal_schema = load_json_schema(proposal_schema_path)
    try:
        Draft202012Validator.check_schema(proposal_schema)
    except SchemaError as error:
        raise ContractViolation(
            f"invalid AnnotationProposal schema: {proposal_schema_path}"
        ) from error
    if proposal_schema.get("additionalProperties") is not False:
        raise ContractViolation("AnnotationProposal must forbid additional properties")
    claim_status = (
        proposal_schema.get("$defs", {})
        .get("semanticClaim", {})
        .get("properties", {})
        .get("verification_status", {})
        .get("enum", [])
    )
    if "VERIFIED" in claim_status:
        raise ContractViolation("F005 proposal claims must not allow VERIFIED")

    f001_paths = _mapping(load_openapi(f001_openapi_path).get("paths"), "F001 paths")
    f002_paths = _mapping(load_openapi(f002_openapi_path).get("paths"), "F002 paths")
    f003_paths = _mapping(load_openapi(f003_openapi_path).get("paths"), "F003 paths")
    f004_paths = _mapping(load_openapi(f004_openapi_path).get("paths"), "F004 paths")
    f005_paths = _mapping(load_openapi(openapi_path).get("paths"), "F005 paths")
    if not f005_paths or not all(path.startswith("/api/v5/") for path in f005_paths):
        raise ContractViolation("F005 HTTP contract must remain exclusively under /api/v5")
    overlapping_paths = (
        set(f001_paths) & set(f005_paths)
        or set(f002_paths) & set(f005_paths)
        or set(f003_paths) & set(f005_paths)
        or set(f004_paths) & set(f005_paths)
        or set(f001_paths) & set(f002_paths)
        or set(f001_paths) & set(f003_paths)
        or set(f001_paths) & set(f004_paths)
        or set(f002_paths) & set(f003_paths)
        or set(f002_paths) & set(f004_paths)
        or set(f003_paths) & set(f004_paths)
    )
    if overlapping_paths:
        raise ContractViolation("versioned HTTP paths must not overlap")
    del f001_queue
    return F005ReviewedContractReport(
        operations,
        schemas,
        references,
        examples,
        queue_v1_compatible=True,
        versioned_http_surfaces=True,
    )


def _resolve(document: Mapping[str, Any], value: Mapping[str, Any]) -> dict[str, Any]:
    reference = value.get("$ref")
    if not isinstance(reference, str):
        return dict(value)
    if not reference.startswith("#/"):
        raise ContractViolation(f"external reference is forbidden: {reference}")
    resolved: object = document
    for part in reference[2:].split("/"):
        resolved = _mapping(resolved, reference).get(part)
    return _mapping(resolved, reference)


def _schema_projection(document: Mapping[str, Any], schema: Mapping[str, Any]) -> object:
    resolved = _resolve(document, schema)
    schema_types = resolved.get("type")
    if isinstance(schema_types, list):
        common = {key: value for key, value in resolved.items() if key != "type"}
        return {
            "union": sorted(
                (
                    _schema_projection(
                        document,
                        {**(common if item != "null" else {}), "type": item},
                    )
                    for item in schema_types
                ),
                key=lambda item: json.dumps(item, sort_keys=True),
            )
        }
    projection: dict[str, object] = {}
    for key in sorted(_SCHEMA_KEYS):
        if key not in resolved:
            continue
        value = resolved[key]
        if key == "required" and isinstance(value, list):
            default_constants = {
                str(name)
                for name, child in resolved.get("properties", {}).items()
                if isinstance(child, dict) and "const" in child and "default" in child
            }
            projection[key] = sorted({str(item) for item in value} | default_constants)
        elif key == "enum" and isinstance(value, list):
            projection[key] = sorted(value, key=str)
        elif key == "properties" and isinstance(value, dict):
            projection[key] = {
                name: _schema_projection(document, _mapping(child, name))
                for name, child in sorted(value.items())
            }
        elif key == "items" and isinstance(value, dict):
            projection[key] = _schema_projection(document, value)
        elif key == "type" and isinstance(value, list):
            projection[key] = sorted(value)
        else:
            projection[key] = value
    union = resolved.get("oneOf", resolved.get("anyOf"))
    if isinstance(union, list):
        projection["union"] = sorted(
            (_schema_projection(document, _mapping(item, "union item")) for item in union),
            key=lambda item: json.dumps(item, sort_keys=True),
        )
    return projection


def _require_expected(expected: object, actual: object, location: str) -> None:
    """Require every reviewed constraint while permitting stricter generated constraints."""
    if isinstance(expected, dict):
        if not isinstance(actual, dict):
            raise ContractViolation(f"semantic mismatch at {location}")
        for key, value in expected.items():
            if key not in actual:
                raise ContractViolation(f"missing generated constraint at {location}.{key}")
            _require_expected(value, actual[key], f"{location}.{key}")
        return
    if isinstance(expected, list):
        if not isinstance(actual, list) or len(expected) != len(actual):
            raise ContractViolation(f"semantic mismatch at {location}")
        for index, (expected_item, actual_item) in enumerate(zip(expected, actual, strict=True)):
            _require_expected(expected_item, actual_item, f"{location}[{index}]")
        return
    if expected != actual:
        raise ContractViolation(f"semantic mismatch at {location}: expected {expected!r}")


def _parameter_signature(
    document: Mapping[str, Any], value: Mapping[str, Any]
) -> dict[str, object]:
    parameter = _resolve(document, value)
    schema = _mapping(parameter.get("schema"), "parameter schema")
    projected = _schema_projection(document, schema)
    if not bool(parameter.get("required", False)) and isinstance(projected, dict):
        union = projected.get("union")
        if isinstance(union, list):
            non_null = [item for item in union if item != {"type": "null"}]
            if len(non_null) == 1:
                projected = non_null[0]
    return {
        "name": parameter.get("name"),
        "in": parameter.get("in"),
        "required": bool(parameter.get("required", False)),
        "schema": projected,
    }


def _ref_name(document: Mapping[str, Any], value: Mapping[str, Any]) -> str | None:
    reference = value.get("$ref")
    if isinstance(reference, str):
        if reference.startswith("#/components/responses/"):
            return _ref_name(document, _resolve(document, value))
        return reference.rsplit("/", 1)[-1]
    resolved = _resolve(document, value)
    nested = resolved.get("content")
    if isinstance(nested, dict):
        media = nested.get("application/json")
        if isinstance(media, dict) and isinstance(media.get("schema"), dict):
            return _ref_name(document, cast(dict[str, Any], media["schema"]))
    return None


def _response_headers(document: Mapping[str, Any], value: Mapping[str, Any]) -> dict[str, object]:
    response = _resolve(document, value)
    headers = response.get("headers", {})
    if not isinstance(headers, dict):
        raise ContractViolation("response headers must be an object")
    return {
        name: _schema_projection(
            document,
            _mapping(_resolve(document, _mapping(header, name)).get("schema"), f"header {name}"),
        )
        for name, header in sorted(headers.items())
    }


def verify_openapi(
    reviewed_path: Path = REVIEWED_OPENAPI,
    *,
    generated: Mapping[str, Any] | None = None,
) -> tuple[int, int]:
    reviewed = load_openapi(reviewed_path)
    actual = dict(generated or create_app().openapi())
    if reviewed.get("openapi") != actual.get("openapi"):
        raise ContractViolation("OpenAPI version differs from reviewed contract")
    reviewed_paths = _mapping(reviewed.get("paths"), "reviewed paths")
    actual_paths = _mapping(actual.get("paths"), "generated paths")
    if set(reviewed_paths) != set(actual_paths):
        raise ContractViolation("generated HTTP paths differ from reviewed contract")

    operation_count = 0
    for path, reviewed_path_item in reviewed_paths.items():
        actual_path_item = _mapping(actual_paths[path], f"generated path {path}")
        expected_methods = {key for key in reviewed_path_item if key in {"get", "post"}}
        actual_methods = {key for key in actual_path_item if key in {"get", "post"}}
        if expected_methods != actual_methods:
            raise ContractViolation(f"HTTP methods differ at {path}")
        for method in expected_methods:
            operation_count += 1
            expected = _mapping(reviewed_path_item[method], f"reviewed {method} {path}")
            observed = _mapping(actual_path_item[method], f"generated {method} {path}")
            if expected.get("operationId") != observed.get("operationId"):
                raise ContractViolation(f"operationId differs at {method.upper()} {path}")
            if expected.get("security", []) != observed.get("security", []):
                raise ContractViolation(f"security differs at {method.upper()} {path}")
            expected_responses = _mapping(expected.get("responses"), "reviewed responses")
            observed_responses = _mapping(observed.get("responses"), "generated responses")
            if set(expected_responses) != set(observed_responses):
                raise ContractViolation(f"response statuses differ at {method.upper()} {path}")
            expected_parameters = sorted(
                (
                    _parameter_signature(reviewed, _mapping(item, "parameter"))
                    for item in expected.get("parameters", [])
                ),
                key=lambda item: (str(item["in"]), str(item["name"])),
            )
            observed_parameters = sorted(
                (
                    _parameter_signature(actual, _mapping(item, "parameter"))
                    for item in observed.get("parameters", [])
                ),
                key=lambda item: (str(item["in"]), str(item["name"])),
            )
            _require_expected(
                expected_parameters, observed_parameters, f"{method}.{path}.parameters"
            )
            expected_body = expected.get("requestBody")
            observed_body = observed.get("requestBody")
            if (expected_body is None) != (observed_body is None):
                raise ContractViolation(f"request body differs at {method.upper()} {path}")
            if isinstance(expected_body, dict) and isinstance(observed_body, dict):
                expected_body_name = _ref_name(reviewed, expected_body)
                observed_body_name = _ref_name(actual, observed_body)
                expected_alias = _HTTP_SCHEMA_ALIASES.get(
                    str(expected_body_name), str(expected_body_name)
                )
                if expected_alias != str(observed_body_name):
                    raise ContractViolation(f"request schema differs at {method.upper()} {path}")
            for status, expected_response in expected_responses.items():
                expected_response_mapping = _mapping(expected_response, str(status))
                observed_response_mapping = _mapping(observed_responses[status], str(status))
                expected_name = _ref_name(reviewed, expected_response_mapping)
                observed_name = _ref_name(actual, observed_response_mapping)
                if expected_name is not None:
                    alias = _HTTP_SCHEMA_ALIASES.get(expected_name, expected_name)
                    if alias != observed_name:
                        raise ContractViolation(
                            f"response schema differs at {method.upper()} {path} {status}"
                        )
                _require_expected(
                    _response_headers(reviewed, expected_response_mapping),
                    _response_headers(actual, observed_response_mapping),
                    f"{method}.{path}.responses.{status}.headers",
                )

    reviewed_schemas = _mapping(
        _mapping(reviewed.get("components"), "reviewed components").get("schemas"),
        "reviewed schemas",
    )
    actual_schemas = _mapping(
        _mapping(actual.get("components"), "generated components").get("schemas"),
        "generated schemas",
    )
    for name in _PUBLIC_SCHEMAS:
        actual_name = _HTTP_SCHEMA_ALIASES.get(name, name)
        if name not in reviewed_schemas or actual_name not in actual_schemas:
            raise ContractViolation(f"public schema is missing: {name}")
        expected_projection = _schema_projection(
            reviewed, _mapping(reviewed_schemas[name], f"reviewed schema {name}")
        )
        actual_projection = _schema_projection(
            actual, _mapping(actual_schemas[actual_name], f"generated schema {actual_name}")
        )
        _require_expected(expected_projection, actual_projection, f"components.schemas.{name}")
    return operation_count, len(_PUBLIC_SCHEMAS)


def verify_queue_schema(path: Path = REVIEWED_QUEUE_SCHEMA) -> int:
    schema = load_json_schema(path)
    try:
        Draft202012Validator.check_schema(schema)
    except SchemaError as error:
        raise ContractViolation(f"invalid JSON Schema: {path}") from error
    validator = Draft202012Validator(schema, format_checker=Draft202012Validator.FORMAT_CHECKER)
    examples = schema.get("examples")
    if not isinstance(examples, list) or not examples:
        raise ContractViolation("queue schema must contain at least one valid example")
    for index, example in enumerate(examples):
        try:
            validator.validate(example)
            SmokeTaskMessageV1.model_validate(example)
        except (ValidationError, ValueError) as error:
            raise ContractViolation(
                f"queue example {index} violates producer/consumer schema"
            ) from error
    runtime_schema = SmokeTaskMessageV1.model_json_schema()
    _require_expected(
        _schema_projection(schema, schema),
        _schema_projection(runtime_schema, runtime_schema),
        "queue",
    )
    return len(examples)


F006ReviewedContractReport = F002ReviewedContractReport
F007ReviewedContractReport = F002ReviewedContractReport
F008ReviewedContractReport = F002ReviewedContractReport
F009ReviewedContractReport = F002ReviewedContractReport


def verify_reviewed_f006_contracts(
    openapi_path: Path = F006_REVIEWED_OPENAPI,
    events_schema_path: Path = F006_EVENTS_SCHEMA,
    publish_schema_path: Path = F006_PUBLISH_SCHEMA,
    verified_schema_path: Path = F006_VERIFIED_SCHEMA,
    proposal_schema_path: Path = F005_PROPOSAL_SCHEMA,
    *,
    f001_openapi_path: Path = F001_REVIEWED_OPENAPI,
    f002_openapi_path: Path = F002_REVIEWED_OPENAPI,
    f003_openapi_path: Path = F003_REVIEWED_OPENAPI,
    f004_openapi_path: Path = F004_REVIEWED_OPENAPI,
    f005_openapi_path: Path = F005_REVIEWED_OPENAPI,
    f005_queue_schema_path: Path = F005_REVIEWED_QUEUE_SCHEMA,
) -> F006ReviewedContractReport:
    """Validate F006 v6/events/eligibility and prove frozen v1-v5 stay isolated."""
    operations, schemas, references = verify_reviewed_openapi(openapi_path)
    for path in (events_schema_path, publish_schema_path, verified_schema_path):
        schema = load_json_schema(path)
        try:
            Draft202012Validator.check_schema(schema)
        except SchemaError as error:
            raise ContractViolation(f"invalid F006 schema: {path}") from error

    proposal_schema = load_json_schema(proposal_schema_path)
    claim_status = (
        proposal_schema.get("$defs", {})
        .get("semanticClaim", {})
        .get("properties", {})
        .get("verification_status", {})
        .get("enum", [])
    )
    if "VERIFIED" in claim_status:
        raise ContractViolation("F005 proposal claims must not allow VERIFIED")

    f005_queue = load_json_schema(f005_queue_schema_path)
    if f005_queue.get("properties", {}).get("operation", {}).get("const") != "classify_asset":
        raise ContractViolation("F006 must not change task v3 operation")
    if "review" in f005_queue.get("properties", {}):
        raise ContractViolation("F006 must not add review fields to task v3")

    f001_paths = _mapping(load_openapi(f001_openapi_path).get("paths"), "F001 paths")
    f002_paths = _mapping(load_openapi(f002_openapi_path).get("paths"), "F002 paths")
    f003_paths = _mapping(load_openapi(f003_openapi_path).get("paths"), "F003 paths")
    f004_paths = _mapping(load_openapi(f004_openapi_path).get("paths"), "F004 paths")
    f005_paths = _mapping(load_openapi(f005_openapi_path).get("paths"), "F005 paths")
    f006_paths = _mapping(load_openapi(openapi_path).get("paths"), "F006 paths")
    if not f006_paths or not all(path.startswith("/api/v6/") for path in f006_paths):
        raise ContractViolation("F006 HTTP contract must remain exclusively under /api/v6")
    overlapping_paths = (
        set(f005_paths) & set(f006_paths)
        or set(f004_paths) & set(f006_paths)
        or set(f001_paths) & set(f006_paths)
        or set(f002_paths) & set(f006_paths)
        or set(f003_paths) & set(f006_paths)
    )
    if overlapping_paths:
        raise ContractViolation("versioned HTTP paths must not overlap")
    del f001_paths, f002_paths, f003_paths
    return F006ReviewedContractReport(
        operations,
        schemas,
        references,
        0,
        queue_v1_compatible=True,
        versioned_http_surfaces=True,
    )


def verify_reviewed_f007_contracts(
    openapi_path: Path = F007_REVIEWED_OPENAPI,
    task_schema_path: Path = F007_TASK_SCHEMA,
    plan_schema_path: Path = F007_PLAN_SCHEMA,
    events_schema_path: Path = F007_EVENTS_SCHEMA,
    *,
    f001_openapi_path: Path = F001_REVIEWED_OPENAPI,
    f002_openapi_path: Path = F002_REVIEWED_OPENAPI,
    f003_openapi_path: Path = F003_REVIEWED_OPENAPI,
    f004_openapi_path: Path = F004_REVIEWED_OPENAPI,
    f005_openapi_path: Path = F005_REVIEWED_OPENAPI,
    f006_openapi_path: Path = F006_REVIEWED_OPENAPI,
    f005_queue_schema_path: Path = F005_REVIEWED_QUEUE_SCHEMA,
) -> F007ReviewedContractReport:
    """Validate F007 v7/plan/events/task and prove frozen v1-v6 stay isolated."""
    operations, schemas, references = verify_reviewed_openapi(openapi_path)
    for path in (task_schema_path, plan_schema_path, events_schema_path):
        schema = load_json_schema(path)
        try:
            Draft202012Validator.check_schema(schema)
        except SchemaError as error:
            raise ContractViolation(f"invalid F007 schema: {path}") from error

    task = load_json_schema(task_schema_path)
    if task.get("properties", {}).get("operation", {}).get("const") != "catalog_publish":
        raise ContractViolation("F007 task must be catalog_publish")
    f005_queue = load_json_schema(f005_queue_schema_path)
    if f005_queue.get("properties", {}).get("operation", {}).get("const") != "classify_asset":
        raise ContractViolation("F007 must not change task v3 operation")
    if "catalog_publish" in f005_queue.get("properties", {}):
        raise ContractViolation("F007 must not add catalog_publish to task v3")

    f007_paths = _mapping(load_openapi(openapi_path).get("paths"), "F007 paths")
    if not f007_paths or not all(path.startswith("/api/v7/") for path in f007_paths):
        raise ContractViolation("F007 HTTP contract must remain exclusively under /api/v7")
    earlier = (
        _mapping(load_openapi(f001_openapi_path).get("paths"), "F001 paths"),
        _mapping(load_openapi(f002_openapi_path).get("paths"), "F002 paths"),
        _mapping(load_openapi(f003_openapi_path).get("paths"), "F003 paths"),
        _mapping(load_openapi(f004_openapi_path).get("paths"), "F004 paths"),
        _mapping(load_openapi(f005_openapi_path).get("paths"), "F005 paths"),
        _mapping(load_openapi(f006_openapi_path).get("paths"), "F006 paths"),
    )
    overlapping_paths = set()
    for paths in earlier:
        overlapping_paths |= set(paths) & set(f007_paths)
    if overlapping_paths:
        raise ContractViolation("versioned HTTP paths must not overlap")
    return F007ReviewedContractReport(
        operations,
        schemas,
        references,
        0,
        queue_v1_compatible=True,
        versioned_http_surfaces=True,
    )


def verify_reviewed_f008_contracts(
    openapi_path: Path = F008_REVIEWED_OPENAPI,
    task_schema_path: Path = F008_TASK_SCHEMA,
    plan_view_path: Path = F008_PLAN_VIEW_SCHEMA,
    events_schema_path: Path = F008_EVENTS_SCHEMA,
    *,
    f001_openapi_path: Path = F001_REVIEWED_OPENAPI,
    f007_openapi_path: Path = F007_REVIEWED_OPENAPI,
    f007_events_path: Path = F007_EVENTS_SCHEMA,
) -> F007ReviewedContractReport:
    """Validate F008 Layer 2 contracts and prove frozen v1/v7 stay isolated."""
    operations, schemas, references = verify_reviewed_openapi(openapi_path)
    for path in (task_schema_path, plan_view_path, events_schema_path):
        schema = load_json_schema(path)
        try:
            Draft202012Validator.check_schema(schema)
        except SchemaError as error:
            raise ContractViolation(f"invalid F008 schema: {path}") from error

    event = load_json_schema(events_schema_path)
    if "plan_fingerprint" in event.get("properties", {}):
        raise ContractViolation("F008 published event must not include plan_fingerprint")
    f007_events = load_json_schema(f007_events_path)
    published = f007_events.get("$defs", {}).get("assetPublished", {})
    if "plan_fingerprint" in published.get("properties", {}):
        raise ContractViolation("F007 published event must not include plan_fingerprint")

    task = load_json_schema(task_schema_path)
    if task.get("properties", {}).get("operation", {}).get("const") != "intake_published_asset":
        raise ContractViolation("F008 task must be intake_published_asset")

    f008_paths = _mapping(load_openapi(openapi_path).get("paths"), "F008 paths")
    if not f008_paths or not all(path.startswith("/api/v1/layer2/") for path in f008_paths):
        raise ContractViolation("F008 HTTP contract must remain exclusively under /api/v1/layer2")
    f001_paths = _mapping(load_openapi(f001_openapi_path).get("paths"), "F001 paths")
    f007_paths = _mapping(load_openapi(f007_openapi_path).get("paths"), "F007 paths")
    if set(f008_paths) & set(f001_paths):
        raise ContractViolation("F008 must not overlap F001 /api/v1 source paths")
    if set(f008_paths) & set(f007_paths):
        raise ContractViolation("F008 must not overlap F007 /api/v7 paths")
    return F007ReviewedContractReport(
        operations,
        schemas,
        references,
        0,
        queue_v1_compatible=True,
        versioned_http_surfaces=True,
    )


def verify_reviewed_f009_contracts(
    openapi_path: Path = F009_REVIEWED_OPENAPI,
    task_schema_path: Path = F009_TASK_SCHEMA,
    manifest_schema_path: Path = F009_MANIFEST_SCHEMA,
    completed_schema_path: Path = F009_COMPLETED_SCHEMA,
    quality_schema_path: Path = F009_QUALITY_SCHEMA,
    normalized_schema_path: Path = F009_NORMALIZED_SCHEMA,
    *,
    f001_openapi_path: Path = F001_REVIEWED_OPENAPI,
    f007_openapi_path: Path = F007_REVIEWED_OPENAPI,
) -> F007ReviewedContractReport:
    """Validate F009 Layer 2 additive contracts without inventing a new HTTP version."""
    operations, schemas, references = verify_reviewed_openapi(openapi_path)
    for path in (
        task_schema_path,
        manifest_schema_path,
        completed_schema_path,
        quality_schema_path,
        normalized_schema_path,
    ):
        schema = load_json_schema(path)
        try:
            Draft202012Validator.check_schema(schema)
        except SchemaError as error:
            raise ContractViolation(f"invalid F009 schema: {path}") from error
        if schema.get("additionalProperties") is not False:
            raise ContractViolation(f"F009 schema must forbid extra properties: {path}")
        dumped = json.dumps(schema)
        if "password" in dumped or "connection_string" in dumped:
            raise ContractViolation(f"F009 schema must not describe secrets: {path}")

    task = load_json_schema(task_schema_path)
    if task.get("properties", {}).get("operation", {}).get("const") != "structured_processing":
        raise ContractViolation("F009 task must be structured_processing")

    document = load_openapi(openapi_path)
    f009_paths = _mapping(document.get("paths"), "F009 paths")
    if not f009_paths or not all(path.startswith("/api/v1/layer2/") for path in f009_paths):
        raise ContractViolation("F009 HTTP contract must remain exclusively under /api/v1/layer2")
    if "/api/v1/layer2/runs/{run_id}/quality-report" not in f009_paths:
        raise ContractViolation("F009 OpenAPI must include quality-report")
    if any(path.startswith("/api/v9") for path in f009_paths):
        raise ContractViolation("F009 must not invent /api/v9")
    status = document.get("components", {}).get("schemas", {}).get("ProcessingRunStatus", {})
    status_enum = status.get("properties", {}).get("status", {}).get("enum", [])
    if "READY_FOR_ENTITY_RESOLUTION" not in status_enum:
        raise ContractViolation("F009 run status must include READY_FOR_ENTITY_RESOLUTION")
    if "SUCCEEDED" in status_enum:
        raise ContractViolation("F009 run status must not include SUCCEEDED")

    f001_paths = _mapping(load_openapi(f001_openapi_path).get("paths"), "F001 paths")
    f007_paths = _mapping(load_openapi(f007_openapi_path).get("paths"), "F007 paths")
    if set(f009_paths) & set(f001_paths):
        raise ContractViolation("F009 must not overlap F001 /api/v1 source paths")
    if set(f009_paths) & set(f007_paths):
        raise ContractViolation("F009 must not overlap F007 /api/v7 paths")
    return F007ReviewedContractReport(
        operations,
        schemas,
        references,
        0,
        queue_v1_compatible=True,
        versioned_http_surfaces=True,
    )


def verify_contracts(
    openapi_path: Path = REVIEWED_OPENAPI,
    queue_schema_path: Path = REVIEWED_QUEUE_SCHEMA,
) -> ContractReport:
    operations, schemas = verify_openapi(openapi_path)
    examples = verify_queue_schema(queue_schema_path)
    return ContractReport(operations, schemas, examples)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--openapi", type=Path, default=REVIEWED_OPENAPI)
    parser.add_argument("--queue-schema", type=Path, default=REVIEWED_QUEUE_SCHEMA)
    parser.add_argument("--f001-openapi", type=Path, default=F001_REVIEWED_OPENAPI)
    parser.add_argument("--f001-queue-schema", type=Path, default=F001_REVIEWED_QUEUE_SCHEMA)
    parser.add_argument("--f002-openapi", type=Path, default=F002_REVIEWED_OPENAPI)
    parser.add_argument("--f002-queue-schema", type=Path, default=F002_REVIEWED_QUEUE_SCHEMA)
    parser.add_argument("--f003-openapi", type=Path, default=F003_REVIEWED_OPENAPI)
    parser.add_argument("--f003-queue-schema", type=Path, default=F003_REVIEWED_QUEUE_SCHEMA)
    parser.add_argument("--f004-openapi", type=Path, default=F004_REVIEWED_OPENAPI)
    parser.add_argument("--f004-queue-schema", type=Path, default=F004_REVIEWED_QUEUE_SCHEMA)
    parser.add_argument("--f004-context-package", type=Path, default=F004_CONTEXT_PACKAGE_SCHEMA)
    parser.add_argument("--f005-openapi", type=Path, default=F005_REVIEWED_OPENAPI)
    parser.add_argument("--f005-queue-schema", type=Path, default=F005_REVIEWED_QUEUE_SCHEMA)
    parser.add_argument("--f005-proposal", type=Path, default=F005_PROPOSAL_SCHEMA)
    parser.add_argument("--f006-openapi", type=Path, default=F006_REVIEWED_OPENAPI)
    parser.add_argument("--f006-events", type=Path, default=F006_EVENTS_SCHEMA)
    parser.add_argument("--f006-publish", type=Path, default=F006_PUBLISH_SCHEMA)
    parser.add_argument("--f006-verified", type=Path, default=F006_VERIFIED_SCHEMA)
    parser.add_argument("--f007-openapi", type=Path, default=F007_REVIEWED_OPENAPI)
    parser.add_argument("--f007-task", type=Path, default=F007_TASK_SCHEMA)
    parser.add_argument("--f007-plan", type=Path, default=F007_PLAN_SCHEMA)
    parser.add_argument("--f007-events", type=Path, default=F007_EVENTS_SCHEMA)
    parser.add_argument("--f008-openapi", type=Path, default=F008_REVIEWED_OPENAPI)
    parser.add_argument("--f008-task", type=Path, default=F008_TASK_SCHEMA)
    parser.add_argument("--f008-plan-view", type=Path, default=F008_PLAN_VIEW_SCHEMA)
    parser.add_argument("--f008-events", type=Path, default=F008_EVENTS_SCHEMA)
    parser.add_argument("--f009-openapi", type=Path, default=F009_REVIEWED_OPENAPI)
    parser.add_argument("--f009-task", type=Path, default=F009_TASK_SCHEMA)
    parser.add_argument("--f009-manifest", type=Path, default=F009_MANIFEST_SCHEMA)
    parser.add_argument("--f009-completed", type=Path, default=F009_COMPLETED_SCHEMA)
    parser.add_argument("--f009-quality", type=Path, default=F009_QUALITY_SCHEMA)
    parser.add_argument("--f009-normalized", type=Path, default=F009_NORMALIZED_SCHEMA)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    arguments = _parser().parse_args(argv)
    try:
        report = verify_contracts(arguments.openapi, arguments.queue_schema)
        f001_report = verify_reviewed_f001_contracts(
            arguments.f001_openapi, arguments.f001_queue_schema
        )
        f002_report = verify_reviewed_f002_contracts(
            arguments.f002_openapi,
            arguments.f002_queue_schema,
            f001_openapi_path=arguments.f001_openapi,
            f001_queue_schema_path=arguments.f001_queue_schema,
        )
        f003_report = verify_reviewed_f003_contracts(
            arguments.f003_openapi,
            arguments.f003_queue_schema,
            f001_openapi_path=arguments.f001_openapi,
            f002_openapi_path=arguments.f002_openapi,
            f001_queue_schema_path=arguments.f001_queue_schema,
            f002_queue_schema_path=arguments.f002_queue_schema,
        )
        f004_report = verify_reviewed_f004_contracts(
            arguments.f004_openapi,
            arguments.f004_queue_schema,
            arguments.f004_context_package,
            f001_openapi_path=arguments.f001_openapi,
            f002_openapi_path=arguments.f002_openapi,
            f003_openapi_path=arguments.f003_openapi,
            f001_queue_schema_path=arguments.f001_queue_schema,
            f003_queue_schema_path=arguments.f003_queue_schema,
        )
        f005_report = verify_reviewed_f005_contracts(
            arguments.f005_openapi,
            arguments.f005_queue_schema,
            arguments.f005_proposal,
            f001_openapi_path=arguments.f001_openapi,
            f002_openapi_path=arguments.f002_openapi,
            f003_openapi_path=arguments.f003_openapi,
            f004_openapi_path=arguments.f004_openapi,
            f001_queue_schema_path=arguments.f001_queue_schema,
            f004_queue_schema_path=arguments.f004_queue_schema,
        )
        f006_report = verify_reviewed_f006_contracts(
            arguments.f006_openapi,
            arguments.f006_events,
            arguments.f006_publish,
            arguments.f006_verified,
            arguments.f005_proposal,
            f001_openapi_path=arguments.f001_openapi,
            f002_openapi_path=arguments.f002_openapi,
            f003_openapi_path=arguments.f003_openapi,
            f004_openapi_path=arguments.f004_openapi,
            f005_openapi_path=arguments.f005_openapi,
            f005_queue_schema_path=arguments.f005_queue_schema,
        )
        f007_report = verify_reviewed_f007_contracts(
            arguments.f007_openapi,
            arguments.f007_task,
            arguments.f007_plan,
            arguments.f007_events,
            f001_openapi_path=arguments.f001_openapi,
            f002_openapi_path=arguments.f002_openapi,
            f003_openapi_path=arguments.f003_openapi,
            f004_openapi_path=arguments.f004_openapi,
            f005_openapi_path=arguments.f005_openapi,
            f006_openapi_path=arguments.f006_openapi,
            f005_queue_schema_path=arguments.f005_queue_schema,
        )
        f008_report = verify_reviewed_f008_contracts(
            arguments.f008_openapi,
            arguments.f008_task,
            arguments.f008_plan_view,
            arguments.f008_events,
            f001_openapi_path=arguments.f001_openapi,
            f007_openapi_path=arguments.f007_openapi,
            f007_events_path=arguments.f007_events,
        )
        f009_report = verify_reviewed_f009_contracts(
            arguments.f009_openapi,
            arguments.f009_task,
            arguments.f009_manifest,
            arguments.f009_completed,
            arguments.f009_quality,
            arguments.f009_normalized,
            f001_openapi_path=arguments.f001_openapi,
            f007_openapi_path=arguments.f007_openapi,
        )
    except ContractViolation as error:
        print(json.dumps({"ok": False, "error": str(error)}))
        return 1
    print(
        json.dumps(
            {
                "ok": True,
                **asdict(report),
                "f001_reviewed": asdict(f001_report),
                "f002_reviewed": asdict(f002_report),
                "f003_reviewed": asdict(f003_report),
                "f004_reviewed": asdict(f004_report),
                "f005_reviewed": asdict(f005_report),
                "f006_reviewed": asdict(f006_report),
                "f007_reviewed": asdict(f007_report),
                "f008_reviewed": asdict(f008_report),
                "f009_reviewed": asdict(f009_report),
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
