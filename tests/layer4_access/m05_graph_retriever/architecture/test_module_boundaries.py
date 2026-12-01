"""Architecture boundaries for framework-free domain and public-only adapters."""

import ast
from pathlib import Path

import pytest

ROOT = Path("src/data_platform/layer4_access/m05_graph_retriever")


def imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text())
    values: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            values.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            values.add(node.module)
    return values


@pytest.mark.architecture
def test_domain_has_no_framework_or_infrastructure_imports() -> None:
    forbidden = ("pydantic", "fastapi", "sqlalchemy", "neo4j", "data_platform.layer3_storage")
    for path in (ROOT / "domain").glob("*.py"):
        assert not any(value.startswith(forbidden) for value in imports(path)), path


@pytest.mark.architecture
def test_l3_adapter_imports_only_public_v1() -> None:
    source = (ROOT / "infrastructure" / "l3_graph.py").read_text()
    assert "data_platform.layer3_storage.m03_knowledge_graph.public.v1" in source
    for token in ("m03_knowledge_graph.infrastructure", "neo4j", "repositories", "Cypher"):
        assert token not in source
