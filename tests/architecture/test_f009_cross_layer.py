"""F009 postgres/staging adapters must not import Layer 1 internals."""

from __future__ import annotations

from pathlib import Path

import pytest
from scripts.check_architecture import check_file, check_paths

FIXTURES = Path("tests/architecture/fixtures")
ADAPTERS = (
    Path("src/data_platform/layer2/infrastructure/postgres"),
    Path("src/data_platform/layer2/infrastructure/staging"),
)


@pytest.mark.architecture
def test_f009_postgres_and_staging_adapters_have_no_layer1_internal_imports() -> None:
    violations = check_paths(ADAPTERS)
    assert violations == ()
    for path in ADAPTERS:
        for source in path.rglob("*.py"):
            text = source.read_text(encoding="utf-8")
            assert "data_platform.layer1.infrastructure" not in text
            assert "data_platform.layer1.domain" not in text
            assert "data_platform.layer1.application" not in text


@pytest.mark.architecture
@pytest.mark.parametrize(
    ("fixture", "imported"),
    [
        (
            "layers/forbidden_layer2_postgres_layer1_infra.py",
            "data_platform.layer1.infrastructure.postgres.credentials",
        ),
        (
            "layers/forbidden_layer2_staging_layer1_domain.py",
            "data_platform.layer1.domain.source",
        ),
    ],
)
def test_f009_adapter_fixtures_still_flag_layer1_internals(fixture: str, imported: str) -> None:
    violations = check_file(FIXTURES / fixture)
    assert any(
        item.rule == "ARCH005_CROSS_LAYER_PUBLIC_CONTRACT_ONLY" and item.imported_module == imported
        for item in violations
    )
