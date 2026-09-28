"""ARCH005: Layer 1 must not import Layer 2; Layer 2 may import Layer 1 contracts only."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest
from scripts.check_architecture import check_file

ROOT = Path("src/data_platform")


def _imported_modules(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.as_posix())
    names: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.append(node.module)
    return names


@pytest.mark.architecture
def test_layer1_source_does_not_import_layer2() -> None:
    offenders: list[str] = []
    for path in sorted((ROOT / "layer1").rglob("*.py")):
        for imported in _imported_modules(path):
            if imported == "data_platform.layer2" or imported.startswith("data_platform.layer2."):
                offenders.append(f"{path.as_posix()}:{imported}")
    assert offenders == []


@pytest.mark.architecture
def test_layer2_source_imports_only_layer1_contracts() -> None:
    offenders: list[str] = []
    for path in sorted((ROOT / "layer2").rglob("*.py")):
        for imported in _imported_modules(path):
            if not imported.startswith("data_platform.layer1"):
                continue
            if imported == "data_platform.layer1.contracts" or imported.startswith(
                "data_platform.layer1.contracts."
            ):
                continue
            offenders.append(f"{path.as_posix()}:{imported}")
    assert offenders == []


@pytest.mark.architecture
def test_published_asset_sink_stays_in_foundation() -> None:
    path = ROOT / "foundation/infrastructure/queue/published_asset_sink.py"
    violations = check_file(path)
    assert violations == ()
    imported = " ".join(_imported_modules(path))
    assert "data_platform.layer1" not in imported
    assert "data_platform.layer2" not in imported
    assert "data_platform.layer2.intake" in path.read_text(encoding="utf-8")
