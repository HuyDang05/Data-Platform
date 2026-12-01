"""Dependency direction and module boundaries of L3-M02."""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

ROOT = Path("src/data_platform/layer3_storage/m02_vector_index")


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            if node.level:
                parts = path.relative_to(ROOT).parts[:-1]
                base = list(parts[: len(parts) - node.level + 1])
                names.add(
                    ".".join(
                        ["data_platform.layer3_storage.m02_vector_index", *base, node.module or ""]
                    )
                )
            elif node.module:
                names.add(node.module)
        elif isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
    return names


def _layer(name: str) -> set[str]:
    return {module for path in (ROOT / name).rglob("*.py") for module in _imports(path)}


@pytest.mark.architecture
def test_domain_is_framework_free() -> None:
    for module in _layer("domain"):
        for forbidden in (
            "sqlalchemy",
            "pydantic",
            "celery",
            "pgvector",
            "data_platform.layer2_processing",
        ):
            assert not module.startswith(forbidden), module
        assert ".infrastructure" not in module and ".application" not in module


@pytest.mark.architecture
def test_application_depends_only_on_domain_ports_and_public() -> None:
    for module in _layer("application") | _layer("ports"):
        assert ".infrastructure" not in module, module
        assert not module.startswith(("sqlalchemy", "celery", "data_platform.layer2_processing")), (
            module
        )


@pytest.mark.architecture
def test_layer2_is_reached_only_through_public_contracts() -> None:
    all_modules = {module for path in ROOT.rglob("*.py") for module in _imports(path)}
    layer2 = {
        module for module in all_modules if module.startswith("data_platform.layer2_processing")
    }
    assert layer2 == {"data_platform.layer2_processing.m07_chunking_embedding.public.v2"}
    source = "\n".join(path.read_text(encoding="utf-8") for path in ROOT.rglob("*.py"))
    assert re.search(r"(?<!data_platform\.)layer2_processing", source) is None
    for forbidden in (
        "m07_chunks",
        "m07_shards",
        "layer3_curated",
        "layer3_catalog",
    ):
        assert forbidden not in source, forbidden


@pytest.mark.architecture
def test_public_surface_hides_infrastructure_and_m01_is_untouched() -> None:
    for module in _layer("public"):
        assert ".infrastructure" not in module and not module.startswith("sqlalchemy")
    curated = "\n".join(
        path.read_text(encoding="utf-8")
        for path in Path("src/data_platform/layer3_storage/m01_curated_store").rglob("*.py")
    )
    assert "vector_index" not in curated
    models = (ROOT / "infrastructure/db/models.py").read_text(encoding="utf-8")
    assert 'LAYER3_VECTOR_SCHEMA = "layer3_vector"' in models


@pytest.mark.architecture
def test_no_business_http_route_or_layer4_physical_index_access() -> None:
    source = "\n".join(path.read_text(encoding="utf-8") for path in ROOT.rglob("*.py"))
    assert "APIRouter" not in source and "fastapi" not in source
    layer4 = Path("src/data_platform/layer4_access")
    if layer4.exists():
        text = "\n".join(path.read_text(encoding="utf-8") for path in layer4.rglob("*.py"))
        assert "vector_index.infrastructure" not in text and "layer3_vector" not in text
