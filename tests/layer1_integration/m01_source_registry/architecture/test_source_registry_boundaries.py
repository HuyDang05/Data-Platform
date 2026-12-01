"""Nested module boundary checks for L1-M01."""

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.architecture

MODULE = Path("src/data_platform/layer1_integration/m01_source_registry")


def imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text())
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
    return names


def test_domain_is_framework_and_adapter_free() -> None:
    forbidden = ("fastapi", "pydantic", "sqlalchemy", "alembic", "celery", "psycopg")
    domain_imports = {name for path in (MODULE / "domain").glob("*.py") for name in imports(path)}
    assert not any(name.startswith(forbidden) for name in domain_imports)


def test_application_does_not_import_infrastructure_or_foreign_internals() -> None:
    application_imports = {
        name for path in (MODULE / "application").rglob("*.py") for name in imports(path)
    }
    assert not any("source_registry.infrastructure" in name for name in application_imports)
    assert not any(
        "layer1_integration.m02_connector_adapters" in name for name in application_imports
    )
    assert not any(
        "layer1_integration.m03_validation_discovery" in name
        and not name.startswith(
            "data_platform.layer1_integration.m03_validation_discovery.contracts"
        )
        for name in application_imports
    )


def test_global_bootstrap_remains_unactivated() -> None:
    bootstrap = Path("src/data_platform/bootstrap.py").read_text()
    assert "source_registry" not in bootstrap
