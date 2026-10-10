"""Executable dependency-boundary tests for the reset baseline."""

from __future__ import annotations

from pathlib import Path

import pytest
from scripts.check_architecture import check_file, check_paths

from data_platform.foundation import contracts as foundation_contracts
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
def test_layer1_is_an_explicit_non_implemented_skeleton() -> None:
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
    assert "LAYER1_IMPLEMENTED = False" in (root / "composition.py").read_text(encoding="utf-8")
    assert not Path("src/data_platform/layer2").exists()


@pytest.mark.architecture
def test_bootstrap_is_foundation_only() -> None:
    source = Path("src/data_platform/bootstrap.py").read_text(encoding="utf-8")

    assert "data_platform.layer1" not in source
    assert "data_platform.layer2" not in source
    assert "--queues={FOUNDATION_QUEUE}" in source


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
