import ast
from pathlib import Path

ROOT = Path("src/data_platform/layer4_access/m04_semantic_retriever")


def test_domain_is_framework_free() -> None:
    forbidden = {"pydantic", "sqlalchemy", "fastapi", "psycopg", "torch", "transformers"}
    for path in (ROOT / "domain").glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        imports = {
            node.names[0].name.split(".")[0]
            for node in ast.walk(tree)
            if isinstance(node, ast.Import)
        }
        imports |= {
            (node.module or "").split(".")[0]
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom)
        }
        assert not imports & forbidden, (path, imports & forbidden)


def test_module_has_no_private_cross_module_or_direct_store_imports() -> None:
    forbidden = (
        "layer2.",
        "layer3_storage.m02_vector_index.application",
        "layer3_storage.m02_vector_index.infrastructure",
        "layer3_storage.m02_vector_index.domain",
        "sqlalchemy",
        "psycopg",
        "fastapi",
        "celery",
    )
    for path in ROOT.rglob("*.py"):
        source = path.read_text(encoding="utf-8")
        assert not any(item in source for item in forbidden), path
