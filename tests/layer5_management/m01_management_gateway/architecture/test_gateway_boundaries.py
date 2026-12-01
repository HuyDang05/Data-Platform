import ast
from pathlib import Path

ROOT = Path(__file__).parents[4]


def test_gateway_does_not_import_module_infrastructure_or_orm() -> None:
    gateway = ROOT / "src/data_platform/layer5_management/m01_management_gateway"
    forbidden = (".infrastructure", "sqlalchemy")
    for path in gateway.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        imports = [
            node.module or "" for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)
        ] + [
            alias.name
            for node in ast.walk(tree)
            if isinstance(node, ast.Import)
            for alias in node.names
        ]
        assert not any(any(token in item for token in forbidden) for item in imports)
