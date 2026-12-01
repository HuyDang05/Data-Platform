from __future__ import annotations

import ast
from pathlib import Path

import pytest

ROOT = Path("src/data_platform/layer4_access/m03_structured_retriever")
FORBIDDEN = (
    "data_platform.layer3_storage.m01_curated_store.domain",
    "data_platform.layer3_storage.m01_curated_store.application",
    "data_platform.layer3_storage.m01_curated_store.infrastructure",
    "data_platform.layer2_processing",
    "sqlalchemy",
    "fastapi",
    "django",
)


@pytest.mark.architecture
def test_m03_imports_only_the_l3_public_contract_and_no_store_or_framework() -> None:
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
                if name.startswith(FORBIDDEN):
                    violations.append(f"{path}:{node.lineno}:{name}")
                if name.startswith(
                    "data_platform.layer3_storage.m01_curated_store"
                ) and not name.startswith(
                    "data_platform.layer3_storage.m01_curated_store.public.v1"
                ):
                    violations.append(f"{path}:{node.lineno}:{name}")
    assert not violations, "\n".join(violations)
