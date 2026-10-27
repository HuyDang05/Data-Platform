from pathlib import Path

import pytest

from data_platform.layer2.nosql_ingestion.composition import (
    NoSqlIngestionGate,
    build_nosql_ingestion_composition,
)
from tests.layer2.fixtures.nosql_ingestion.builders import FakeReader


@pytest.mark.integration
def test_m02_composition_requires_all_gates_and_stays_module_local(tmp_path: Path) -> None:
    reader = FakeReader([])
    with pytest.raises(ValueError, match="CP-L2-00"):
        build_nosql_ingestion_composition(
            NoSqlIngestionGate(False, True, True, "checkpoint"),
            reader=reader, local_content_root=tmp_path,
        )
    composition = build_nosql_ingestion_composition(
        NoSqlIngestionGate(True, True, True, "checkpoint"),
        reader=reader, local_content_root=tmp_path,
    )
    assert not composition.runtime_mounted


@pytest.mark.integration
def test_local_content_adapter_is_forbidden_in_production(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="forbidden in production"):
        build_nosql_ingestion_composition(
            NoSqlIngestionGate(True, True, True, "production"),
            reader=FakeReader([]), local_content_root=tmp_path,
        )
