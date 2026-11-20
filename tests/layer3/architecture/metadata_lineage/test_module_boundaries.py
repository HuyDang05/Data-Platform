import ast
from pathlib import Path

import pytest
from scripts.check_architecture import check_paths

ROOT = Path(__file__).resolve().parents[4]
SOURCE = ROOT / "src" / "data_platform"


@pytest.mark.architecture
def test_m04_domain_is_framework_free_and_layer2_imports_are_public() -> None:
    violations = check_paths((SOURCE / "layer3" / "metadata_lineage",))
    assert violations == ()


@pytest.mark.architecture
def test_layer3_has_exactly_four_business_modules() -> None:
    modules = {
        path.name
        for path in (SOURCE / "layer3").iterdir()
        if path.is_dir() and (path / "domain").is_dir()
    }
    assert modules == {"curated_store", "vector_index", "knowledge_graph", "metadata_lineage"}


@pytest.mark.architecture
@pytest.mark.parametrize(
    "path",
    [
        SOURCE / "layer4" / "metadata_lineage.py",
        SOURCE / "layer5" / "management_gateway" / "application.py",
    ],
)
def test_l4_l5_use_only_m04_public_contracts(path: Path) -> None:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    imports = {
        node.module
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module is not None
    }
    internal = {
        name
        for name in imports
        if name.startswith("data_platform.layer3.metadata_lineage") and ".public." not in name
    }
    assert internal == set()
