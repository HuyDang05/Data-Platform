"""Executable dependency-boundary tests for Foundation and Layer 1."""

from __future__ import annotations

from pathlib import Path

import pytest
from scripts.check_architecture import check_file, check_paths

from data_platform.foundation import contracts as foundation_contracts
from data_platform.shared import contracts as shared_contracts

FIXTURES = Path("tests/architecture/fixtures")


@pytest.mark.architecture
@pytest.mark.parametrize(
    ("fixture", "expected"),
    [
        ("foundation/allowed_dependency.py", ()),
        (
            "foundation/forbidden_reverse.py",
            (
                (
                    "ARCH004_FOUNDATION_DEPENDENCY_DIRECTION",
                    "data_platform.foundation.infrastructure.db.session",
                ),
            ),
        ),
        (
            "foundation/forbidden_framework.py",
            (("ARCH002_FRAMEWORK_FREE_CORE", "sqlalchemy"),),
        ),
        (
            "layer1/forbidden_framework.py",
            (("ARCH002_FRAMEWORK_FREE_CORE", "sqlalchemy"),),
        ),
        (
            "layer1/forbidden_foundation.py",
            (
                (
                    "ARCH005_CROSS_LAYER_PUBLIC_CONTRACT_ONLY",
                    "data_platform.foundation.infrastructure.db",
                ),
            ),
        ),
        ("layers/allowed_public_contract.py", ()),
        (
            "layers/forbidden_internal_import.py",
            (
                (
                    "ARCH005_CROSS_LAYER_PUBLIC_CONTRACT_ONLY",
                    "data_platform.layer1.infrastructure.repositories",
                ),
            ),
        ),
    ],
)
def test_boundary_fixture_reports_exact_rule_and_import(
    fixture: str, expected: tuple[tuple[str, str], ...]
) -> None:
    path = FIXTURES / fixture
    violations = check_file(path)

    assert tuple((item.rule, item.imported_module) for item in violations) == expected
    assert all(item.path == path.as_posix() for item in violations)


@pytest.mark.architecture
def test_current_source_obeys_boundaries_without_unplanned_future_layer_placeholders() -> None:
    violations = check_paths((Path("src/data_platform"),))
    future_layers = tuple(
        path
        for number in range(2, 6)
        if (path := Path(f"src/data_platform/layer{number}")).exists()
    )

    assert violations == ()
    assert future_layers == ()


@pytest.mark.architecture
def test_relative_import_cannot_bypass_cross_layer_boundary(tmp_path: Path) -> None:
    consumer = tmp_path / "src/data_platform/layer2/application/consumer.py"
    consumer.parent.mkdir(parents=True)
    consumer.write_text(
        "from ...layer1.infrastructure import repository\n",
        encoding="utf-8",
    )

    violations = check_file(consumer, project_root=tmp_path)

    assert [(item.rule, item.imported_module) for item in violations] == [
        (
            "ARCH005_CROSS_LAYER_PUBLIC_CONTRACT_ONLY",
            "data_platform.layer1.infrastructure",
        )
    ]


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
