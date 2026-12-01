from data_platform.layer2_processing.m05_entity_resolution.infrastructure.db.models import Base


def test_safe_metadata_tables_have_no_content_columns() -> None:
    forbidden = {"name", "address", "email", "phone", "body", "text", "raw_value", "secret"}
    for table in Base.metadata.tables.values():
        assert not (forbidden & set(table.columns.keys()))
