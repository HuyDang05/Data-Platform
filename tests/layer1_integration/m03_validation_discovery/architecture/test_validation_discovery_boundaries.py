from pathlib import Path

import pytest
from scripts.check_architecture import check_paths


@pytest.mark.architecture
def test_m03_dependency_direction_and_gated_global_activation() -> None:
    root = Path(__file__).resolve().parents[4]
    module = root / "src" / "data_platform" / "layer1_integration" / "m03_validation_discovery"
    assert check_paths((module,)) == ()
    composition = (
        root / "src" / "data_platform" / "layer1_integration" / "wiring" / "composition.py"
    )
    source = composition.read_text(encoding="utf-8")
    assert "build_layer1_composition" in source
    assert "DemoManagementService" not in source
