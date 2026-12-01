from data_platform.layer2_processing.m07_chunking_embedding.domain.units import (
    AtomicUnit,
    UnitKind,
    mandatory_dependency_ids,
)


def test_table_row_depends_on_header() -> None:
    header = object.__new__(AtomicUnit)
    object.__setattr__(header, "unit_id", "h")
    object.__setattr__(header, "kind", UnitKind.TABLE_HEADER)
    row = object.__new__(AtomicUnit)
    object.__setattr__(row, "unit_id", "r")
    object.__setattr__(row, "kind", UnitKind.TABLE_ROW)
    object.__setattr__(row, "dependency_ids", ())
    assert mandatory_dependency_ids(row, (header,)) == ("h",)
