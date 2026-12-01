from __future__ import annotations

import ast
from pathlib import Path

import pytest

ROOT = Path("src/data_platform/layer4_access/m06_metadata_lineage_retriever")
FORBIDDEN = (
    "sqlalchemy",
    "psycopg",
    "pymongo",
    "fastapi",
    "django",
    "requests",
    "data_platform.layer1_integration",
    "data_platform.layer2_processing",
)


@pytest.mark.architecture
def test_m06_has_no_framework_persistence_raw_source_or_internal_module_import() -> None:
    violations: list[str] = []
    for path in ROOT.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [item.name for item in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            for name in names:
                if name.startswith(FORBIDDEN) or ".infrastructure" in name or ".repository" in name:
                    violations.append(f"{path}:{node.lineno}:{name}")
                if name.startswith("data_platform.layer3_storage") and ".public." not in name:
                    violations.append(f"{path}:{node.lineno}:{name}")
                if (
                    name.startswith("data_platform.layer4_access")
                    and "metadata_lineage_retriever" not in name
                ):
                    violations.append(f"{path}:{node.lineno}:{name}")
    assert not violations, "\n".join(violations)


@pytest.mark.architecture
def test_domain_does_not_import_public_application_or_adapters() -> None:
    for path in (ROOT / "domain").rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        imports = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.extend(item.name for item in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imports.append(node.module)
        assert not any(
            segment in name.split(".")
            for name in imports
            for segment in ("public", "application", "infrastructure")
        )
