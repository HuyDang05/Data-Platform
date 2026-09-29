"""F009 postgres/staging adapters must not import Layer 1 internals; no layer3."""

from __future__ import annotations

from pathlib import Path

import pytest
from scripts.check_architecture import check_file, check_paths

FIXTURES = Path("tests/architecture/fixtures")


@pytest.mark.architecture
@pytest.mark.parametrize(
    ("fixture", "expected"),
    [
        (
            "layers/forbidden_layer2_postgres_layer1_infra.py",
            (
                (
                    "ARCH005_CROSS_LAYER_PUBLIC_CONTRACT_ONLY",
                    "data_platform.layer1.infrastructure.postgres.credentials",
                ),
            ),
        ),
        (
            "layers/forbidden_layer2_staging_layer1_domain.py",
            (
                (
                    "ARCH005_CROSS_LAYER_PUBLIC_CONTRACT_ONLY",
                    "data_platform.layer1.domain.source",
                ),
            ),
        ),
    ],
)
def test_f009_adapter_fixtures_block_layer1_internals(
    fixture: str, expected: tuple[tuple[str, str], ...]
) -> None:
    path = FIXTURES / fixture
    violations = check_file(path)
    assert tuple((item.rule, item.imported_module) for item in violations) == expected


@pytest.mark.architecture
def test_f009_does_not_create_layer3_package() -> None:
    violations = check_paths((Path("src/data_platform"),))
    assert violations == ()
    assert not Path("src/data_platform/layer3").exists()
