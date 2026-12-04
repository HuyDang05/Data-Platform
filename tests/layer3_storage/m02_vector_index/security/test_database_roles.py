"""Migrator/writer/reader grant matrix, cross-schema write denial and Layer 4 DML denial."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text

from tests.layer3_storage.support.vector_index_support import postgres_url

VERSIONS = Path("src/migrations/layer3/vector/versions")
CONTENT = (
    "m02_chunk_versions",
    "m02_embedding_profiles",
    "m02_vocabulary_terms",
    "m02_lexical_vectors",
    "m02_lexical_term_weights",
    "m02_dense_vectors",
)


def _grants() -> list[str]:
    source = "\n".join(path.read_text(encoding="utf-8") for path in VERSIONS.glob("*.py"))
    return re.findall(r"GRANT [^\"]+", source)


@pytest.mark.security
def test_grant_statements_are_least_privilege() -> None:
    grants = _grants()
    joined = "\n".join(grants)
    assert "DELETE" not in joined and "TRUNCATE" not in joined and "ALL PRIVILEGES" not in joined
    assert not any("UPDATE" in grant and "{table.name}" in grant for grant in grants)
    reader = [grant for grant in grants if "l3_m02_reader" in grant and "SEQUENCE" not in grant]
    assert all(
        grant.startswith(("GRANT SELECT ON", "GRANT USAGE ON SCHEMA"))
        or "m02_audit_events" in grant
        for grant in reader
    )
    assert "layer4" not in joined.lower()
    for forbidden in ("layer2_processing", "layer3_curated", "layer3_catalog"):
        assert forbidden not in joined


@pytest.mark.security
def test_real_target_grant_matrix() -> None:
    url = postgres_url()
    if url is None:
        pytest.skip("BLOCKED: grants need the disposable PostgreSQL target (CP00)")
    from tests.layer3_storage.support.vector_index_support import postgres_sessions

    postgres_sessions()
    engine = create_engine(url, hide_parameters=True)
    with engine.connect() as connection:

        def allowed(role: str, table: str, privilege: str) -> bool:
            return bool(
                connection.execute(
                    text("SELECT has_table_privilege(:role, :table, :privilege)"),
                    {"role": role, "table": f"layer3_vector.{table}", "privilege": privilege},
                ).scalar()
            )

        for table in CONTENT:
            assert allowed("l3_m02_writer", table, "INSERT")
            assert not allowed("l3_m02_writer", table, "UPDATE")
            assert not allowed("l3_m02_writer", table, "DELETE")
            assert allowed("l3_m02_reader", table, "SELECT")
            assert not allowed("l3_m02_reader", table, "INSERT")
        for schema in ("layer2_processing", "layer3_curated"):
            exists = connection.execute(
                text("SELECT 1 FROM pg_namespace WHERE nspname = :name"), {"name": schema}
            ).scalar()
            if exists:
                assert not connection.execute(
                    text("SELECT has_schema_privilege('l3_m02_writer', :name, 'USAGE')"),
                    {"name": schema},
                ).scalar()
