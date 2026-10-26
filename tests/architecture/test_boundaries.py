"""Executable dependency-boundary tests for the reset baseline."""

from __future__ import annotations

from pathlib import Path

import pytest
from scripts.check_architecture import check_file, check_paths

from data_platform.foundation import contracts as foundation_contracts
from data_platform.layer1 import contracts as layer1_contracts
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
    assert not Path("src/data_platform/layer2").exists()


@pytest.mark.architecture
def test_bootstrap_mounts_reviewed_layer1_and_gateway_without_demo() -> None:
    source = Path("src/data_platform/bootstrap.py").read_text(encoding="utf-8")

    assert "data_platform.layer1.composition" in source
    assert "data_platform.layer5.management_gateway" in source
    assert "data_platform.demo" not in source
    assert "data_platform.layer2" not in source
    assert "--queues={FOUNDATION_QUEUE},{LAYER1_RUN_QUEUE}" in source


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


@pytest.mark.architecture
def test_manifest_publication_has_one_active_event_name() -> None:
    source_root = Path("src/data_platform")
    sources = "\n".join(
        path.read_text(encoding="utf-8") for path in sorted(source_root.rglob("*.py"))
    )

    assert "Layer1ManifestPublishedV1" not in sources
    assert "layer1.source-manifest.published.v1" in sources
