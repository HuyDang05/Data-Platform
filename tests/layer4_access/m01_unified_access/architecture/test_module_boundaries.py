import ast
from pathlib import Path

from scripts.check_architecture import check_paths


def test_m01_has_no_architecture_violations() -> None:
    root = Path("src/data_platform/layer4_access/m01_unified_access")
    assert check_paths((root,)) == ()


def test_domain_is_framework_free_and_module_has_no_persistence() -> None:
    root = Path("src/data_platform/layer4_access/m01_unified_access")
    forbidden = {"pydantic", "fastapi", "sqlalchemy", "redis", "pymongo", "starlette"}
    for path in (root / "domain").glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        imports = {
            node.names[0].name.split(".")[0]
            for node in ast.walk(tree)
            if isinstance(node, ast.Import)
        }
        imports |= {
            str(node.module).split(".")[0]
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom)
        }
        assert not imports.intersection(forbidden)
    assert not list(root.rglob("*migration*"))
    assert not list(root.rglob("*repository*"))
