from __future__ import annotations

import ast
from pathlib import Path

import pytest

ROOT = Path("src/data_platform/layer4/structured_retriever")
FORBIDDEN = (
    "data_platform.layer3.curated_store.domain",
    "data_platform.layer3.curated_store.application",
    "data_platform.layer3.curated_store.infrastructure",
    "data_platform.layer2",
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
                if name.startswith("data_platform.layer3.curated_store") and not name.startswith(
                    "data_platform.layer3.curated_store.public.v1"
                ):
                    violations.append(f"{path}:{node.lineno}:{name}")
    assert not violations, "\n".join(violations)
