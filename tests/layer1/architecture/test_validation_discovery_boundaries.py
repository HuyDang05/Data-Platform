from pathlib import Path

import pytest
from scripts.check_architecture import check_paths


@pytest.mark.architecture
def test_m03_dependency_direction_and_global_activation() -> None:
    root = Path(__file__).resolve().parents[3]
    module = root / "src" / "data_platform" / "layer1" / "validation_discovery"
    assert check_paths((module,)) == ()
    composition = root / "src" / "data_platform" / "layer1" / "composition.py"
    assert "LAYER1_IMPLEMENTED = False" in composition.read_text(encoding="utf-8")
