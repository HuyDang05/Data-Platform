"""SQL catalog projection mapping for F007 US1."""

from __future__ import annotations

from uuid import uuid4

from data_platform.layer1.domain.catalog_projection import (
    build_projection,
    catalog_fqn,
    map_sql_catalog_body,
)
from data_platform.layer1.domain.metadata import (
    AssetType,
    CanonicalDataType,
    CanonicalMetadata,
    DeclaredTypeIdentity,
    ExternalIdentity,
    SchemaField,
)


def _metadata() -> CanonicalMetadata:
    return CanonicalMetadata(
        asset_type=AssetType.TABLE,
        identity=ExternalIdentity("ERP_DB", "public", "tbl_24"),
        object_comment=None,
        fields=(
            SchemaField(
                name="employee_id",
                ordinal_position=1,
                source_datatype="text",
                declared_type_identity=DeclaredTypeIdentity(
                    schema_name="pg_catalog", type_name="text"
                ),
                canonical_datatype=CanonicalDataType.STRING,
                nullable=False,
            ),
        ),
        relationships=(),
    )


def test_sql_projection_maps_columns_owner_domain_glossary_tags_and_trust() -> None:
    body = map_sql_catalog_body(
        metadata=_metadata(),
        display_name="Friendly Employees",
        owner="hr-owner",
        domain="HR",
        glossary_terms=("employee",),
        tags=("internal",),
        trust_state="VERIFIED",
    )
    assert body["catalog_kind"] == "TABLE"
    assert body["object_name"] == "tbl_24"
    assert body["columns"][0]["name"] == "employee_id"
    assert body["owner"] == "hr-owner"
    assert body["domain"] == "HR"
    assert body["glossary_terms"] == ["employee"]
    assert body["tags"] == ["internal"]
    assert body["trust_state"] == "VERIFIED"


def test_catalog_fqn_uses_object_name_not_display_name() -> None:
    source_id = uuid4()
    identity = catalog_fqn(
        tenant_id="local-demo",
        source_id=source_id,
        schema_name="public",
        object_name="tbl_24",
    )
    assert "Friendly Employees" not in identity
    assert identity.endswith(".public.tbl_24")
    projection = build_projection(
        tenant_id="local-demo",
        asset_id=uuid4(),
        asset_version=1,
        source_id=source_id,
        schema_name="public",
        object_name="tbl_24",
        asset_type="TABLE",
        mapping_version="catalog-mapping-f007-v1",
        body=map_sql_catalog_body(
            metadata=_metadata(),
            display_name="Friendly Employees",
            owner=None,
            domain=None,
            glossary_terms=(),
            tags=(),
            trust_state="VERIFIED",
        ),
    )
    assert projection.catalog_fqn == identity
    assert "Friendly" not in projection.catalog_fqn
