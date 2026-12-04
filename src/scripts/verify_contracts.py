"""Verify the executable foundation contract registry against runtime OpenAPI."""

from __future__ import annotations

import argparse
import json
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker
from pydantic import BaseModel
from referencing import Registry, Resource

from data_platform.foundation.api.app import create_app
from data_platform.foundation.contracts.health import HealthObservation
from data_platform.foundation.contracts.smoke import (
    SmokeRunRequest,
    SmokeRunResponse,
    SmokeTaskMessageV1,
)
from data_platform.layer1_integration.contracts.v1 import (
    ProblemDetailsV1,
    ReferenceRevokeOutcomeV1,
    ReferenceRevokeRequestedV1,
    SourceConfigVersionV1,
    SourceLifecycleEventV1,
    SourceRegistrationV1,
)
from data_platform.layer1_integration.contracts.v2 import (
    FileAssetReadRequestV2,
    FileByteChunkV2,
    FileReadHandleV2,
)
from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    ManifestIntakeReceiptV1,
    ProcessingRunStatusV1,
    ProcessingStepCommandV1,
    ProcessingStepStatusV1,
    WorkflowControlCommandV1,
)
from data_platform.layer2_processing.m02_ingestion.public.v1 import (
    IngestionCheckpointV1,
    RawEnvelopeBatchReadRequestV1,
    RawEnvelopeBatchReferenceV1,
    RawEnvelopeCollectionPageRequestV1,
    RawEnvelopeCollectionPageV1,
    RawEnvelopeCollectionReferenceV1,
    RawEnvelopeCollectionResolveRequestV1,
    RawEnvelopeV1,
    SchemaDriftObservationV1,
)
from data_platform.layer2_processing.m03_document_extraction.public.v1 import (
    CitationLocatorV1,
    DocumentElementV1,
    DocumentExtractionBatchReadRequestV1,
    DocumentExtractionBatchReferenceV1,
    DocumentExtractionPageV1,
    DocumentVersionV1,
    ExtractionCheckpointV1,
)
from data_platform.layer2_processing.m07_chunking_embedding.public.v2 import (
    ChunkMaterializationPageV2,
    EmbeddingRowPageV2,
    EmbeddingSetMaterializationV2,
    LexicalProfileMaterializationV2,
    MaterializationPayloadV2,
    MaterializationRequestV2,
)
from data_platform.layer3_storage.m01_curated_store.public.v1 import (
    CuratedReadRequestV1,
    CuratedReadResponseV1,
    CuratedVisibilityCommandV1,
    CuratedVisibilityResultV1,
    CuratedWriteRequestV1,
    CuratedWriteResultV1,
)
from data_platform.layer3_storage.m02_vector_index.public.v1 import (
    VectorSearchRequestV1,
    VectorSearchResponseV1,
    VectorVisibilityCommandV1,
    VectorVisibilityResultV1,
    VectorWriteRequestV1,
    VectorWriteResultV1,
)
from data_platform.layer4_access.m01_unified_access.public.v1 import (
    GovernedKnowledgeResponseV1,
    KnowledgeAccessAuditMetadataV1,
    KnowledgeCapabilitySnapshotV1,
    KnowledgeQueryV1,
    SafeErrorV1,
)
from data_platform.shared.contracts.errors import ErrorEnvelope

PROJECT_ROOT = Path(__file__).resolve().parents[2]
M01_CONTRACT_ROOT = PROJECT_ROOT / "specs" / "l1-m01-source-registry" / "contracts"
M02_CONTRACT_ROOT = PROJECT_ROOT / "specs" / "l1-m02-connector-adapters" / "contracts"
M03_CONTRACT_ROOT = PROJECT_ROOT / "specs" / "l1-m03-validation-discovery" / "contracts"
L2_M01_CONTRACT_ROOT = PROJECT_ROOT / "specs" / "l2-m01-processing-workflow" / "contracts"
L2_M02_CONTRACT_ROOT = PROJECT_ROOT / "specs" / "l2-m02-ingestion" / "contracts"
L2_M03_CONTRACT_ROOT = PROJECT_ROOT / "specs" / "l2-m03-document-extraction" / "contracts"
L3_M01_CONTRACT_ROOT = PROJECT_ROOT / "specs" / "l3-m01-curated-store" / "contracts"
L3_M02_CONTRACT_ROOT = PROJECT_ROOT / "specs" / "l3-m02-vector-index" / "contracts"
L4_M01_CONTRACT_ROOT = PROJECT_ROOT / "specs" / "l4-m01-unified-access" / "contracts"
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
    "layer1.m01.problem.v1": ProblemDetailsV1,
    "layer1.m01.reference-revoke-outcome.v1": ReferenceRevokeOutcomeV1,
    "layer1.m01.reference-revoke-requested.v1": ReferenceRevokeRequestedV1,
    "layer1.m01.source-config-version.v1": SourceConfigVersionV1,
    "layer1.m01.source-lifecycle-event.v1": SourceLifecycleEventV1,
    "layer1.m01.source-registration.v1": SourceRegistrationV1,
    "shared.error.v1": ErrorEnvelope,
}
M01_SCHEMA_EXAMPLES: Mapping[str, tuple[str, str]] = {
    "source-registration-v1.schema.json": ("source-registration-v1.examples.json", "valid"),
    "source-config-version-v1.schema.json": (
        "source-config-version-v1.examples.json",
        "valid",
    ),
    "source-lifecycle-event-v1.schema.json": ("source-lifecycle-v1.examples.json", "events"),
    "revoke-read-reference-intent-v1.schema.json": (
        "source-lifecycle-v1.examples.json",
        "revoke_intents",
    ),
    "revoke-read-reference-outcome-v1.schema.json": (
        "source-lifecycle-v1.examples.json",
        "revoke_outcomes",
    ),
    "problem-details-v1.schema.json": ("problem-details-v1.examples.json", "valid"),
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


def _json_object(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ContractViolation(f"invalid JSON contract {path}: {error}") from error
    return _mapping(value, str(path))


def _validate_m01_candidates() -> None:
    examples_root = M01_CONTRACT_ROOT / "examples"
    format_checker = FormatChecker()
    for schema_name, (example_name, collection_name) in M01_SCHEMA_EXAMPLES.items():
        schema = _json_object(M01_CONTRACT_ROOT / schema_name)
        Draft202012Validator.check_schema(schema)
        example_document = _json_object(examples_root / example_name)
        examples = example_document.get(collection_name)
        if not isinstance(examples, list) or not examples:
            raise ContractViolation(f"{example_name}:{collection_name} must be a non-empty array")
        validator = Draft202012Validator(schema, format_checker=format_checker)
        for index, example in enumerate(examples):
            failures = sorted(validator.iter_errors(example), key=lambda item: list(item.path))
            if failures:
                raise ContractViolation(
                    f"{example_name}:{collection_name}[{index}] failed: {failures[0].message}"
                )

    registration_examples = _json_object(examples_root / "source-registration-v1.examples.json")[
        "valid"
    ]
    config_examples = _json_object(examples_root / "source-config-version-v1.examples.json")[
        "valid"
    ]
    lifecycle_examples = _json_object(examples_root / "source-lifecycle-v1.examples.json")
    problem_examples = _json_object(examples_root / "problem-details-v1.examples.json")["valid"]
    for item in registration_examples:
        SourceRegistrationV1.model_validate(item)
    for item in config_examples:
        SourceConfigVersionV1.model_validate(item)
    for item in lifecycle_examples["events"]:
        SourceLifecycleEventV1.model_validate(item)
    for item in lifecycle_examples["revoke_intents"]:
        ReferenceRevokeRequestedV1.model_validate(item)
    for item in lifecycle_examples["revoke_outcomes"]:
        ReferenceRevokeOutcomeV1.model_validate(item)
    for item in problem_examples:
        ProblemDetailsV1.model_validate(item)

    openapi = (M01_CONTRACT_ROOT / "openapi-management-v1.yaml").read_text(encoding="utf-8")
    required_tokens = (
        "openapi: 3.1.0",
        "version: 1.0.0",
        "url: /api/v1",
        "operationId: registerSource",
        "operationId: publishConfigVersion",
        "operationId: disableSource",
        "operationId: archiveSource",
        "application/problem+json",
        "./problem-details-v1.schema.json",
    )
    missing = [token for token in required_tokens if token not in openapi]
    if missing:
        raise ContractViolation(f"M01 OpenAPI is missing tokens: {missing}")


def _validate_m02_candidates() -> int:
    schemas = tuple(_json_object(path) for path in sorted(M02_CONTRACT_ROOT.glob("*.schema.json")))
    registry: Registry[Any] = Registry()
    for schema in schemas:
        Draft202012Validator.check_schema(schema)
        registry = registry.with_resource(str(schema["$id"]), Resource.from_contents(schema))
    for schema in schemas:
        contract_name = str(schema["$id"]).split(":")[-2]
        example_path = M02_CONTRACT_ROOT / "examples" / f"{contract_name}-v1.json"
        example = _json_object(example_path)
        failures = sorted(
            Draft202012Validator(
                schema, registry=registry, format_checker=FormatChecker()
            ).iter_errors(example),
            key=lambda item: list(item.path),
        )
        if failures:
            raise ContractViolation(f"{example_path.name} failed: {failures[0].message}")
    return len(schemas)


def _validate_m03_candidates() -> int:
    schemas = {
        path.name: _json_object(path) for path in sorted(M03_CONTRACT_ROOT.glob("*.schema.json"))
    }
    registry: Registry[Any] = Registry()
    for schema in schemas.values():
        Draft202012Validator.check_schema(schema)
        registry = registry.with_resource(str(schema["$id"]), Resource.from_contents(schema))
    example_bindings: Mapping[str, tuple[str, str | None]] = {
        "asset-read-boundary-v1.schema.json": ("asset-read-boundary-v1.json", None),
        "validation-result-v1.schema.json": ("run-results-v1.json", "validation"),
        "discovery-result-v1.schema.json": ("run-results-v1.json", "discovery"),
        "technical-discovery-page-v1.schema.json": ("technical-discovery-page-v1.json", None),
        "observed-health-v1.schema.json": ("observed-health-v1.json", None),
        "source-manifest-v1.schema.json": ("source-manifest-v1.json", None),
        "connector-read-reference-v1.schema.json": ("connector-read-reference-v1.json", None),
        "m03-publication-fact-v1.schema.json": (
            "publication-coordination-v1.json",
            "publication_fact",
        ),
        "reference-revoke-outcome-v2.schema.json": (
            "publication-coordination-v1.json",
            "revoke_outcome_v2",
        ),
        "problem-details-v2.schema.json": ("problem-details-v2.json", None),
    }
    for schema_name, (example_name, key) in example_bindings.items():
        example: object = _json_object(M03_CONTRACT_ROOT / "examples" / example_name)
        if key is not None:
            example = _mapping(example, example_name)[key]
        failures = sorted(
            Draft202012Validator(
                schemas[schema_name], registry=registry, format_checker=FormatChecker()
            ).iter_errors(example),
            key=lambda item: list(item.path),
        )
        if failures:
            raise ContractViolation(f"{example_name} failed: {failures[0].message}")

    event_examples = _json_object(M03_CONTRACT_ROOT / "examples" / "event-envelope-v1.json")
    events = event_examples.get("events")
    if not isinstance(events, list) or len(events) != 6:
        raise ContractViolation("event-envelope-v1.json must contain six event variants")
    event_validator = Draft202012Validator(
        schemas["event-envelope-v1.schema.json"],
        registry=registry,
        format_checker=FormatChecker(),
    )
    for event in events:
        event_validator.validate(event)
    return len(schemas)


def _validate_l2_m01_candidates() -> int:
    schemas = {
        path.name: _json_object(path) for path in sorted(L2_M01_CONTRACT_ROOT.glob("*.schema.json"))
    }
    registry: Registry[Any] = Registry()
    for root in (M03_CONTRACT_ROOT, L2_M01_CONTRACT_ROOT):
        for path in sorted(root.glob("*.schema.json")):
            schema = _json_object(path)
            if "$id" in schema:
                registry = registry.with_resource(
                    str(schema["$id"]), Resource.from_contents(schema)
                )
    runtime: Mapping[str, type[BaseModel]] = {
        "manifest-intake-receipt-v1.schema.json": ManifestIntakeReceiptV1,
        "processing-step-command-v1.schema.json": ProcessingStepCommandV1,
        "processing-step-status-v1.schema.json": ProcessingStepStatusV1,
        "workflow-control-command-v1.schema.json": WorkflowControlCommandV1,
        "processing-run-status-v1.schema.json": ProcessingRunStatusV1,
    }
    for schema_name, model in runtime.items():
        schema = schemas[schema_name]
        Draft202012Validator.check_schema(schema)
        example_path = (
            L2_M01_CONTRACT_ROOT / "examples" / schema_name.replace(".schema.json", ".json")
        )
        example = _json_object(example_path)
        Draft202012Validator(schema, registry=registry, format_checker=FormatChecker()).validate(
            example
        )
        model.model_validate(example)
    ProcessingStepCommandV1.model_validate(
        _json_object(
            L2_M01_CONTRACT_ROOT / "examples" / "processing-step-command-m02-resume-v1.json"
        )
    )
    ProcessingStepCommandV1.model_validate(
        _json_object(L2_M01_CONTRACT_ROOT / "examples" / "processing-step-command-m03-v1.json")
    )
    ProcessingStepCommandV1.model_validate(
        _json_object(
            L2_M01_CONTRACT_ROOT / "examples" / "processing-step-command-m03-resume-v1.json"
        )
    )
    return len(schemas)


def _validate_l2_m02_candidates() -> int:
    runtime: Mapping[str, type[BaseModel]] = {
        "raw-envelope-v1.schema.json": RawEnvelopeV1,
        "raw-envelope-batch-reference-v1.schema.json": RawEnvelopeBatchReferenceV1,
        "raw-envelope-batch-read-request-v1.schema.json": RawEnvelopeBatchReadRequestV1,
        "raw-envelope-collection-reference-v1.schema.json": RawEnvelopeCollectionReferenceV1,
        "raw-envelope-collection-resolve-request-v1.schema.json": (
            RawEnvelopeCollectionResolveRequestV1
        ),
        "raw-envelope-collection-page-request-v1.schema.json": (RawEnvelopeCollectionPageRequestV1),
        "raw-envelope-collection-page-v1.schema.json": RawEnvelopeCollectionPageV1,
        "ingestion-checkpoint-v1.schema.json": IngestionCheckpointV1,
        "schema-drift-observation-v1.schema.json": SchemaDriftObservationV1,
    }
    for schema_name, model in runtime.items():
        schema = _json_object(L2_M02_CONTRACT_ROOT / schema_name)
        Draft202012Validator.check_schema(schema)
        example = _json_object(
            L2_M02_CONTRACT_ROOT / "examples" / schema_name.replace(".schema.json", ".json")
        )
        Draft202012Validator(schema, format_checker=FormatChecker()).validate(example)
        model.model_validate(example)
        required = set(schema.get("required", []))
        runtime_required = {
            name
            for name, field in model.model_fields.items()
            if field.is_required() or field.default is not None
        }
        if not required.issubset(runtime_required):
            raise ContractViolation(f"M02 runtime/schema required-field drift: {schema_name}")
    l1_schema = _json_object(M03_CONTRACT_ROOT / "asset-read-boundary-v2.schema.json")
    l1_example = _json_object(M03_CONTRACT_ROOT / "examples" / "asset-read-boundary-v2.json")
    Draft202012Validator.check_schema(l1_schema)
    Draft202012Validator(l1_schema, format_checker=FormatChecker()).validate(
        {"request": l1_example["request"], "batch": l1_example["batch"]}
    )
    return len(runtime) + 1


def _validate_l2_m03_candidates() -> int:
    runtime: Mapping[str, type[BaseModel]] = {
        "citation-locator-v1.schema.json": CitationLocatorV1,
        "document-element-v1.schema.json": DocumentElementV1,
        "document-extraction-batch-read-request-v1.schema.json": (
            DocumentExtractionBatchReadRequestV1
        ),
        "document-extraction-batch-reference-v1.schema.json": (DocumentExtractionBatchReferenceV1),
        "document-extraction-page-v1.schema.json": DocumentExtractionPageV1,
        "document-version-v1.schema.json": DocumentVersionV1,
        "extraction-checkpoint-v1.schema.json": ExtractionCheckpointV1,
    }
    schemas = {
        path.name: _json_object(path) for path in sorted(L2_M03_CONTRACT_ROOT.glob("*.schema.json"))
    }
    registry: Registry[Any] = Registry()
    for schema in schemas.values():
        Draft202012Validator.check_schema(schema)
        registry = registry.with_resource(str(schema["$id"]), Resource.from_contents(schema))
    for schema_name, model in runtime.items():
        example_path = (
            L2_M03_CONTRACT_ROOT / "examples" / schema_name.replace(".schema.json", ".json")
        )
        example = _json_object(example_path)
        Draft202012Validator(
            schemas[schema_name], registry=registry, format_checker=FormatChecker()
        ).validate(example)
        model.model_validate(example)

    file_schema = _json_object(M03_CONTRACT_ROOT / "file-asset-read-boundary-v2.schema.json")
    file_example = _json_object(M03_CONTRACT_ROOT / "examples" / "file-asset-read-boundary-v2.json")
    Draft202012Validator.check_schema(file_schema)
    Draft202012Validator(file_schema, format_checker=FormatChecker()).validate(
        {name: file_example[name] for name in ("request", "handle", "chunk")}
    )
    FileAssetReadRequestV2.model_validate(file_example["request"])
    FileReadHandleV2.model_validate(file_example["handle"])
    FileByteChunkV2.model_validate(file_example["chunk"])
    return len(runtime) + 1


def _validate_l3_m01_candidates() -> int:
    schemas = {
        path.name: _json_object(path) for path in sorted(L3_M01_CONTRACT_ROOT.glob("*.schema.json"))
    }
    registry: Registry[Any] = Registry()
    for schema in schemas.values():
        Draft202012Validator.check_schema(schema)
        registry = registry.with_resource(str(schema["$id"]), Resource.from_contents(schema))

    bindings: Mapping[str, tuple[str, Mapping[str, type[BaseModel]]]] = {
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
    for schema_name, (example_name, runtime) in bindings.items():
        examples = _json_object(L3_M01_CONTRACT_ROOT / "examples" / example_name)
        validator = Draft202012Validator(
            schemas[schema_name], registry=registry, format_checker=FormatChecker()
        )
        for key, model in runtime.items():
            example = examples[key]
            validator.validate(example)
            model.model_validate(example)
    return len(schemas)


def _validate_l3_m02_candidates() -> int:
    schemas = {
        path.name: _json_object(path) for path in sorted(L3_M02_CONTRACT_ROOT.glob("*.schema.json"))
    }
    registry: Registry[Any] = Registry()
    for schema in schemas.values():
        Draft202012Validator.check_schema(schema)
        registry = registry.with_resource(str(schema["$id"]), Resource.from_contents(schema))
    bindings: Mapping[str, tuple[str, Mapping[str, type[BaseModel]]]] = {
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
    for schema_name, (example_name, runtime) in bindings.items():
        examples = _json_object(L3_M02_CONTRACT_ROOT / "examples" / example_name)
        validator = Draft202012Validator(
            schemas[schema_name], registry=registry, format_checker=FormatChecker()
        )
        for key, model in runtime.items():
            example = examples[key]
            validator.validate(example)
            model.model_validate(example)
    # The M07 V2 candidate is runtime-addressable: every schema message has a strict DTO.
    m07 = schemas["m07-materialization-reader-v2.schema.json"]["$defs"]
    m07_models: Mapping[str, type[BaseModel]] = {
        "request": MaterializationRequestV2,
        "chunkPage": ChunkMaterializationPageV2,
        "embeddingSet": EmbeddingSetMaterializationV2,
        "embeddingPage": EmbeddingRowPageV2,
        "payload": MaterializationPayloadV2,
        "lexicalProfile": LexicalProfileMaterializationV2,
    }
    for definition, m07_model in m07_models.items():
        if set(m07[definition]["properties"]) != set(m07_model.model_fields):
            raise ContractViolation(f"M07 V2 {definition} schema/DTO fields differ")
    return len(schemas)


def _validate_l4_m01_contracts() -> int:
    bindings: Mapping[str, type[BaseModel]] = {
        "knowledge-query-v1": KnowledgeQueryV1,
        "governed-knowledge-response-v1": GovernedKnowledgeResponseV1,
        "safe-error-v1": SafeErrorV1,
        "audit-metadata-v1": KnowledgeAccessAuditMetadataV1,
        "knowledge-capability-v1": KnowledgeCapabilitySnapshotV1,
    }
    for name, model in bindings.items():
        schema = _json_object(L4_M01_CONTRACT_ROOT / f"{name}.schema.json")
        example = _json_object(L4_M01_CONTRACT_ROOT / "examples" / f"{name}.json")
        Draft202012Validator.check_schema(schema)
        Draft202012Validator(schema, format_checker=FormatChecker()).validate(example)
        model.model_validate(example)
    openapi = (L4_M01_CONTRACT_ROOT / "openapi-knowledge-v1.yaml").read_text(encoding="utf-8")
    for token in (
        "openapi: 3.1.0",
        "version: 1.0.0",
        "VerifiedBearer",
        "executeKnowledgeQuery",
        "readKnowledgeCapabilities",
    ):
        if token not in openapi:
            raise ContractViolation(f"L4-M01 OpenAPI is missing {token}")
    return len(bindings)


def verify_contracts() -> ContractReport:
    """Validate every registered schema and its foundation runtime surface."""
    for name, model in CONTRACT_REGISTRY.items():
        schema = model.model_json_schema()
        if schema.get("type") != "object":
            raise ContractViolation(f"{name} must be an object schema")
        json.dumps(schema, sort_keys=True)

    _validate_m01_candidates()
    m02_schema_count = _validate_m02_candidates()
    m03_schema_count = _validate_m03_candidates()
    l2_m01_schema_count = _validate_l2_m01_candidates()
    l2_m02_schema_count = _validate_l2_m02_candidates()
    l2_m03_schema_count = _validate_l2_m03_candidates()
    l3_m01_schema_count = _validate_l3_m01_candidates()
    l3_m02_schema_count = _validate_l3_m02_candidates()
    l4_m01_schema_count = _validate_l4_m01_contracts()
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
        schema_count=(
            len(schemas)
            + m02_schema_count
            + m03_schema_count
            + l2_m01_schema_count
            + l2_m02_schema_count
            + l2_m03_schema_count
            + l3_m01_schema_count
            + l3_m02_schema_count
            + l4_m01_schema_count
        ),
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
