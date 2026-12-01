"""Executable dependency-boundary tests for the reset baseline."""

from __future__ import annotations

from importlib import import_module
from pathlib import Path

import pytest
from scripts.check_architecture import check_file, check_paths

from data_platform.foundation import contracts as foundation_contracts
from data_platform.layer1_integration import contracts as layer1_contracts
from data_platform.layer2_processing import contracts as layer2_contracts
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
            "data_platform.layer1_integration.infrastructure.repositories",
        )
    ]


@pytest.mark.architecture
def test_public_contract_fixture_is_allowed() -> None:
    assert check_file(FIXTURES / "layers/allowed_public_contract.py") == ()


@pytest.mark.architecture
def test_layer1_has_a_gated_production_composition() -> None:
    root = Path("src/data_platform/layer1_integration")
    composition = (root / "wiring" / "composition.py").read_text(encoding="utf-8")
    assert "build_layer1_composition" in composition
    assert "DemoManagementService" not in composition


@pytest.mark.architecture
def test_layer2_foundation_has_exactly_eight_ownership_modules() -> None:
    root = Path("src/data_platform/layer2_processing")
    modules = {
        "m01_processing_workflow",
        "m02_ingestion",
        "m03_document_extraction",
        "m04_cleaning_normalization",
        "m05_entity_resolution",
        "m06_semantic_enrichment",
        "m07_chunking_embedding",
        "m08_quality_review",
    }
    assert {item.name for item in root.iterdir() if (item / "domain").is_dir()} == modules
    for module in modules:
        assert all(
            (root / module / area / "__init__.py").is_file()
            for area in ("domain", "application", "ports", "infrastructure", "public")
        )
        for area in (
            "",
            ".domain",
            ".application",
            ".ports",
            ".infrastructure",
            ".public",
        ):
            package = import_module(f"data_platform.layer2_processing.{module}{area}")
            if module not in {
                "m01_processing_workflow",
                "m02_ingestion",
                "m03_document_extraction",
                "m04_cleaning_normalization",
                "m05_entity_resolution",
                "m07_chunking_embedding",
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
            "data_platform.layer2_processing.m02_ingestion.infrastructure",
        )
    ]
    assert [(item.rule, item.evidence) for item in internal] == [
        (
            "ARCH015_LAYER2_MODULE_INTERNAL_IMPORT",
            "data_platform.layer2_processing.m03_document_extraction.domain",
        )
    ]
    assert allowed == ()


@pytest.mark.architecture
def test_cleaning_normalization_domain_is_framework_free_and_runtime_closed() -> None:
    root = Path("src/data_platform/layer2_processing/m04_cleaning_normalization")
    domain = "\n".join(path.read_text(encoding="utf-8") for path in (root / "domain").glob("*.py"))
    application = "\n".join(
        path.read_text(encoding="utf-8") for path in (root / "application").rglob("*.py")
    )
    assert all(
        name not in domain for name in ("sqlalchemy", "pymongo", "googleapiclient", "celery")
    )
    assert "document_extraction.domain" not in application
    assert all(name not in domain.lower() for name in ("openai", "llm", "entity_resolution"))


def _composition_root_source() -> str:
    """The composition root: bootstrap.py and its Layer 2 builder."""
    return "".join(
        Path(f"src/data_platform/{name}.py").read_text(encoding="utf-8")
        for name in ("bootstrap", "bootstrap_layer2")
    )


@pytest.mark.architecture
def test_bootstrap_mounts_reviewed_layer1_and_gateway_without_demo() -> None:
    source = _composition_root_source()

    assert "data_platform.layer1_integration.wiring.composition" in source
    assert "data_platform.layer5_management.m01_management_gateway" in source
    assert "data_platform.demo" not in source
    assert "enable_layer2_runtime" in source
    assert "_build_layer2_runtime" in source
    assert (
        "(FOUNDATION_QUEUE, LAYER1_RUN_QUEUE, *LAYER2_QUEUES, LAYER2_MAINTENANCE_QUEUE)" in source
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
    root = Path("src/data_platform/layer2_processing/m08_quality_review")
    domain = "\n".join(path.read_text(encoding="utf-8") for path in (root / "domain").glob("*.py"))
    owners = (root / "infrastructure/adapters/owners.py").read_text(encoding="utf-8")
    assert all(name not in domain for name in ("fastapi", "sqlalchemy", "pymongo", "celery"))
    assert ".domain" not in owners and ".infrastructure" not in owners


@pytest.mark.architecture
def test_m01_has_no_provider_reader_or_layer1_internal_dependency() -> None:
    root = Path("src/data_platform/layer2_processing/m01_processing_workflow")
    sources = "\n".join(path.read_text(encoding="utf-8") for path in root.rglob("*.py"))
    assert "PublishedAssetReaderV1" not in sources
    assert "pymongo" not in sources
    assert "googleapiclient" not in sources
    assert "data_platform.layer1_integration.contracts.v1" in sources
    assert "data_platform.layer1_integration.m01_source_registry" not in sources
    assert "data_platform.layer1_integration.m03_validation_discovery" not in sources
    assert "enable_layer2_runtime" in _composition_root_source()


@pytest.mark.architecture
def test_m02_dependency_direction_provider_and_storage_boundaries() -> None:
    root = Path("src/data_platform/layer2_processing/m02_ingestion")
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
    assert "data_platform.layer1_integration.contracts.v1" in infrastructure
    assert "data_platform.layer1_integration.m01_source_registry" not in infrastructure
    assert "Layer3ArtifactPortV1" not in (domain + application + infrastructure)


@pytest.mark.architecture
def test_document_extraction_domain_and_public_boundary_are_framework_free() -> None:
    root = Path("src/data_platform/layer2_processing/m03_document_extraction")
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
    root = Path("src/data_platform/layer2_processing/m07_chunking_embedding")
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
