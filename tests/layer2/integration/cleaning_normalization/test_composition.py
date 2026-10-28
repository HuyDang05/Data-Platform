from pathlib import Path

import pytest

from data_platform.layer2.cleaning_normalization.composition import (
    CleaningNormalizationGate,
    build_cleaning_normalization_composition,
)
from data_platform.layer2.cleaning_normalization.workers import (
    CleaningNormalizationTasks,
    cleaning_normalization_registration,
)


def test_composition_is_capability_gated_and_not_globally_mounted(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="contract checkpoint"):
        build_cleaning_normalization_composition(
            CleaningNormalizationGate(False, True, True, "checkpoint"),
            local_content_root=tmp_path,
        )
    composition = build_cleaning_normalization_composition(
        CleaningNormalizationGate(True, True, True, "checkpoint"),
        local_content_root=tmp_path,
    )
    assert composition.runtime_mounted is False
    assert CleaningNormalizationTasks(composition).composition is composition
    assert not cleaning_normalization_registration(
        contract_checkpoint_passed=True,
        runtime_enabled=False,
        checkpoint_approved=True,
    ).enabled
    assert cleaning_normalization_registration(
        contract_checkpoint_passed=True,
        runtime_enabled=True,
        checkpoint_approved=True,
    ).enabled
