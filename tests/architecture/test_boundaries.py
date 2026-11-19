"""Executable dependency-boundary tests for the reset baseline."""

from __future__ import annotations

from importlib import import_module
from pathlib import Path

import pytest
from scripts.check_architecture import check_file, check_paths

from data_platform.foundation import contracts as foundation_contracts
from data_platform.layer1 import contracts as layer1_contracts
from data_platform.layer2 import contracts as layer2_contracts
from data_platform.shared import contracts as shared_contracts

FIXTURES = Path("tests/architecture/fixtures")


@pytest.mark.architecture
def test_current_source_and_runtime_configuration_obey_reset_boundaries() -> None:
    assert check_paths((Path("src/data_platform"),)) == ()


@pytest.mark.architecture
def test_layer1_domain_framework_fixture_is_rejected() -> None:
    violations = check_file(FIXTURES / "layer1/forbidden_framework.py")

    assert [(item.rule, item.evidence) for item in violations] == [
        ("ARCH003_LAYER1_DOMAIN_FRAMEWORK_FREE", "sqlalchemy")
    ]


@pytest.mark.architecture
def test_cross_layer_internal_fixture_is_rejected() -> None:
    violations = check_file(FIXTURES / "layers/forbidden_internal_import.py")

    assert [(item.rule, item.evidence) for item in violations] == [
        (
            "ARCH004_CROSS_LAYER_INTERNAL_IMPORT",
            "data_platform.layer1.infrastructure.repositories",
        )
    ]


@pytest.mark.architecture
def test_public_contract_fixture_is_allowed() -> None:
    assert check_file(FIXTURES / "layers/allowed_public_contract.py") == ()


@pytest.mark.architecture
def test_layer1_has_a_gated_production_composition() -> None:
    root = Path("src/data_platform/layer1")
    required = {
        "domain",
        "application",
        "application/ports",
        "adapters/postgresql",
        "adapters/mongodb",
        "adapters/s3",
        "adapters/google_drive",
        "adapters/rest_openapi",
        "adapters/mcp",
        "infrastructure",
        "api",
        "workers",
        "contracts/v1",
    }
    assert all((root / item / "README.md").is_file() for item in required)
    assert all((root / item / "__init__.py").is_file() for item in required)
    composition = (root / "composition.py").read_text(encoding="utf-8")
    assert "build_layer1_composition" in composition
    assert "DemoManagementService" not in composition


@pytest.mark.architecture
def test_layer2_foundation_has_exactly_eight_ownership_modules() -> None:
    root = Path("src/data_platform/layer2")
    modules = {
        "processing_workflow",
        "database_api_mcp_ingestion",
        "document_extraction",
        "cleaning_normalization",
        "entity_resolution",
        "semantic_enrichment",
        "chunking_embedding",
        "quality_review",
    }
    assert {item.name for item in root.iterdir() if (item / "domain").is_dir()} == modules
    for module in modules:
        assert all(
            (root / module / area / "__init__.py").is_file()
            for area in ("domain", "application", "ports", "infrastructure", "public")
        )
        assert (root / module / "infrastructure/adapters/__init__.py").is_file()
        for area in (
            "",
            ".domain",
            ".application",
            ".ports",
            ".infrastructure",
            ".infrastructure.adapters",
            ".public",
        ):
            package = import_module(f"data_platform.layer2.{module}{area}")
            if module not in {
                "processing_workflow",
                "database_api_mcp_ingestion",
                "document_extraction",
                "cleaning_normalization",
                "entity_resolution",
                "chunking_embedding",
            }:
                assert package.__all__ == ()


@pytest.mark.architecture
def test_layer2_domain_framework_and_provider_sdks_are_rejected() -> None:
    violations = check_file(FIXTURES / "layer2/domain/forbidden_framework.py")
    assert {(item.rule, item.evidence) for item in violations} == {
        ("ARCH014_LAYER2_DOMAIN_FRAMEWORK_FREE", "fastapi"),
        ("ARCH014_LAYER2_DOMAIN_FRAMEWORK_FREE", "pymongo"),
        ("ARCH014_LAYER2_DOMAIN_FRAMEWORK_FREE", "sqlalchemy"),
    }


@pytest.mark.architecture
def test_layer2_dependency_direction_and_module_internals_are_enforced() -> None:
    reverse = check_file(FIXTURES / "layer2/application/reverse_dependency.py")
    internal = check_file(FIXTURES / "layer2/modules/forbidden_internal_import.py")
    allowed = check_file(FIXTURES / "layer2/modules/allowed_public_import.py")
    assert [(item.rule, item.evidence) for item in reverse] == [
        (
            "ARCH016_LAYER2_DEPENDENCY_DIRECTION",
            "data_platform.layer2.database_api_mcp_ingestion.infrastructure",
        )
    ]
    assert [(item.rule, item.evidence) for item in internal] == [
        (
            "ARCH015_LAYER2_MODULE_INTERNAL_IMPORT",
            "data_platform.layer2.document_extraction.domain",
        )
    ]
    assert allowed == ()


@pytest.mark.architecture
def test_cleaning_normalization_domain_is_framework_free_and_runtime_closed() -> None:
    root = Path("src/data_platform/layer2/cleaning_normalization")
    domain = "\n".join(path.read_text(encoding="utf-8") for path in (root / "domain").glob("*.py"))
    application = "\n".join(
        path.read_text(encoding="utf-8") for path in (root / "application").rglob("*.py")
    )
    workers = (root / "workers/registration.py").read_text(encoding="utf-8")
    assert all(
        name not in domain for name in ("sqlalchemy", "pymongo", "googleapiclient", "celery")
    )
    assert "document_extraction.domain" not in application
    assert all(name not in domain.lower() for name in ("openai", "llm", "entity_resolution"))
    assert "REGISTERED_BY_DEFAULT = False" in workers


@pytest.mark.architecture
def test_bootstrap_mounts_reviewed_layer1_and_gateway_without_demo() -> None:
    source = Path("src/data_platform/bootstrap.py").read_text(encoding="utf-8")

    assert "data_platform.layer1.composition" in source
    assert "data_platform.layer5.management_gateway" in source
    assert "data_platform.demo" not in source
    assert "enable_layer2_runtime" in source
    assert "_build_layer2_runtime" in source
    assert (
        "(FOUNDATION_QUEUE, LAYER1_RUN_QUEUE, *LAYER2_QUEUES, LAYER2_MAINTENANCE_QUEUE)"
        in source
    )
    assert 'f"--queues={selected_queues}"' in source


@pytest.mark.architecture
def test_contract_packages_export_only_stable_public_types() -> None:
    assert set(foundation_contracts.__all__) == {
        "API_PRODUCER",
        "ApplicationBuild",
        "CONTRACT_VERSION",
        "DependencyCheck",
        "HealthChecks",
        "HealthObservation",
        "HealthScope",
        "IdempotencyKey",
        "SmokeFailure",
        "SmokePayload",
        "SmokeResult",
        "SmokeRunRequest",
        "SmokeRunResponse",
        "SmokeTaskMessageV1",
        "WORKER_PRODUCER",
    }
    assert set(shared_contracts.__all__) == {
        "AccessContext",
        "ApplicationBuildContract",
        "ErrorEnvelope",
        "RequestContext",
    }
    forbidden = {"Base", "Celery", "DatabaseRuntime", "SmokeRun", "SqlSmokeRepository"}
    assert forbidden.isdisjoint(foundation_contracts.__all__)
    assert forbidden.isdisjoint(shared_contracts.__all__)
    assert {
        "AssetReadRequestV1",
        "ConnectorReadReferenceV1",
        "EventEnvelopeV1",
        "PublishedAssetReaderV1",
        "PublishedAssetV1",
        "SourceManifestV1",
        "StructuredBatchV1",
    } <= set(layer1_contracts.__all__)
    assert forbidden.isdisjoint(layer1_contracts.__all__)
    assert {
        "ArtifactReceiptV1",
        "ImmutableArtifactReferenceV1",
        "ProblemDetailsV1",
        "ProcessingContextV1",
        "StageArtifactRequestV1",
    } <= set(layer2_contracts.__all__)
    assert forbidden.isdisjoint(layer2_contracts.__all__)


@pytest.mark.architecture
def test_manifest_publication_has_one_active_event_name() -> None:
    source_root = Path("src/data_platform")
    sources = "\n".join(
        path.read_text(encoding="utf-8") for path in sorted(source_root.rglob("*.py"))
    )

    assert "Layer1ManifestPublishedV1" not in sources
    assert "layer1.source-manifest.published.v1" in sources


@pytest.mark.architecture
def test_m08_domain_is_framework_free_and_owner_access_uses_public_contracts() -> None:
    root = Path("src/data_platform/layer2/quality_review")
    domain = "\n".join(path.read_text(encoding="utf-8") for path in (root / "domain").glob("*.py"))
    owners = (root / "infrastructure/adapters/owners.py").read_text(encoding="utf-8")
    publication = (root / "infrastructure/adapters/publication.py").read_text(encoding="utf-8")
    assert all(name not in domain for name in ("fastapi", "sqlalchemy", "pymongo", "celery"))
    assert ".domain" not in owners and ".infrastructure" not in owners
    assert "contracts.v2" not in publication


@pytest.mark.architecture
def test_m01_has_no_provider_reader_or_layer1_internal_dependency() -> None:
    root = Path("src/data_platform/layer2/processing_workflow")
    sources = "\n".join(path.read_text(encoding="utf-8") for path in root.rglob("*.py"))
    assert "PublishedAssetReaderV1" not in sources
    assert "pymongo" not in sources
    assert "googleapiclient" not in sources
    assert "data_platform.layer1.contracts.v1" in sources
    assert "data_platform.layer1.source_registry" not in sources
    assert "data_platform.layer1.validation_discovery" not in sources
    bootstrap = Path("src/data_platform/bootstrap.py").read_text(encoding="utf-8")
    assert "enable_layer2_runtime" in bootstrap


@pytest.mark.architecture
def test_m02_dependency_direction_provider_and_storage_boundaries() -> None:
    root = Path("src/data_platform/layer2/database_api_mcp_ingestion")
    domain = "\n".join(path.read_text(encoding="utf-8") for path in (root / "domain").rglob("*.py"))
    application = "\n".join(
        path.read_text(encoding="utf-8") for path in (root / "application").rglob("*.py")
    )
    infrastructure = "\n".join(
        path.read_text(encoding="utf-8") for path in (root / "infrastructure").rglob("*.py")
    )
    for prohibited in ("fastapi", "sqlalchemy", "celery", "pymongo", "googleapiclient"):
        assert prohibited not in domain
    for prohibited in ("sqlalchemy", "pymongo", "googleapiclient"):
        assert prohibited not in application
    assert "pymongo" not in infrastructure
    assert "from bson" in infrastructure
    assert "data_platform.layer1.contracts.v1" in infrastructure
    assert "data_platform.layer1.source_registry" not in infrastructure
    assert "Layer3ArtifactPortV1" not in (domain + application + infrastructure)


@pytest.mark.architecture
def test_document_extraction_domain_and_public_boundary_are_framework_free() -> None:
    root = Path("src/data_platform/layer2/document_extraction")
    domain_and_public = list((root / "domain").glob("*.py")) + list((root / "public").rglob("*.py"))
    forbidden = (
        "import sqlalchemy",
        "from sqlalchemy",
        "import googleapiclient",
        "from googleapiclient",
        "import pypdf",
        "from pypdf",
        "import docx",
        "from docx",
        "import celery",
        "from celery",
        "import openai",
        "from openai",
    )
    for path in domain_and_public:
        source = path.read_text(encoding="utf-8")
        assert not any(token in source for token in forbidden), path
    application = "\n".join(
        path.read_text(encoding="utf-8") for path in (root / "application").rglob("*.py")
    )
    assert "document_extraction.infrastructure" not in application
    assert "layer3" not in application.lower()


@pytest.mark.architecture
def test_m07_domain_owner_and_vector_index_boundaries() -> None:
    root = Path("src/data_platform/layer2/chunking_embedding")
    domain = "\n".join(path.read_text(encoding="utf-8") for path in (root / "domain").glob("*.py"))
    application = "\n".join(
        path.read_text(encoding="utf-8") for path in (root / "application").rglob("*.py")
    )
    infrastructure = "\n".join(
        path.read_text(encoding="utf-8") for path in (root / "infrastructure").rglob("*.py")
    )
    assert all(
        name not in domain
        for name in ("pydantic", "sqlalchemy", "celery", "httpx", "torch", "transformers")
    )
    assert "semantic_enrichment.domain" not in application
    assert "cleaning_normalization.domain" not in application
    assert "layer3" not in (domain + application + infrastructure).lower()
    assert "vector_index" not in (domain + application + infrastructure).lower()
