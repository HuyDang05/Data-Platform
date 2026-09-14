"""US8 structured adjacent-version metadata diff rules."""

from __future__ import annotations

from dataclasses import replace
from uuid import UUID

import pytest

from data_platform.layer1.domain.metadata import (
    AssetRelationship,
    AssetType,
    CanonicalDataType,
    CanonicalMetadata,
    ChangeType,
    DeclaredTypeIdentity,
    ExternalIdentity,
    ResolutionStatus,
    SchemaField,
    diff_canonical_metadata,
)

IDENTITY = ExternalIdentity("crm_dev", "public", "customer")
TEXT_TYPE = DeclaredTypeIdentity("pg_catalog", "text", "S")
INT_TYPE = DeclaredTypeIdentity("pg_catalog", "int8", "N")
IDENTITY_TO_UUID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")


def _field(
    name: str,
    ordinal: int,
    *,
    source_datatype: str = "text",
    declared_type: DeclaredTypeIdentity = TEXT_TYPE,
    canonical_type: CanonicalDataType = CanonicalDataType.STRING,
    nullable: bool = True,
    primary_key_ordinal: int | None = None,
) -> SchemaField:
    return SchemaField(
        name=name,
        ordinal_position=ordinal,
        source_datatype=source_datatype,
        declared_type_identity=declared_type,
        canonical_datatype=canonical_type,
        nullable=nullable,
        primary_key_ordinal=primary_key_ordinal,
    )


def _foreign_key(target: str = "account") -> AssetRelationship:
    return AssetRelationship(
        source_columns=("account_id",),
        target=ExternalIdentity("crm_dev", "public", target),
        target_columns=("id",),
        resolution_status=ResolutionStatus.EXTERNAL,
    )


def _metadata(
    *fields: SchemaField,
    asset_type: AssetType = AssetType.TABLE,
    relationships: tuple[AssetRelationship, ...] = (),
) -> CanonicalMetadata:
    return CanonicalMetadata(
        asset_type=asset_type,
        identity=IDENTITY,
        object_comment=None,
        fields=fields,
        relationships=relationships,
    )


@pytest.mark.parametrize(
    ("before", "after", "change_type", "subject"),
    [
        (
            _metadata(_field("id", 1)),
            _metadata(_field("id", 1), _field("loyalty_tier", 2)),
            ChangeType.FIELD_ADDED,
            "field:loyalty_tier",
        ),
        (
            _metadata(_field("id", 1), _field("legacy_code", 2)),
            _metadata(_field("id", 1)),
            ChangeType.FIELD_REMOVED,
            "field:legacy_code",
        ),
        (
            _metadata(_field("id", 1)),
            _metadata(
                _field(
                    "id",
                    1,
                    source_datatype="bigint",
                    declared_type=INT_TYPE,
                    canonical_type=CanonicalDataType.INTEGER,
                )
            ),
            ChangeType.FIELD_TYPE_CHANGED,
            "field:id",
        ),
        (
            _metadata(_field("email", 1, nullable=True)),
            _metadata(_field("email", 1, nullable=False)),
            ChangeType.FIELD_NULLABILITY_CHANGED,
            "field:email",
        ),
        (
            _metadata(_field("id", 1)),
            _metadata(_field("id", 1, primary_key_ordinal=1)),
            ChangeType.PRIMARY_KEY_CHANGED,
            "primary_key",
        ),
        (
            _metadata(_field("account_id", 1)),
            _metadata(_field("account_id", 1), relationships=(_foreign_key(),)),
            ChangeType.FOREIGN_KEY_CHANGED,
            "foreign_keys",
        ),
    ],
)
def test_diff_emits_each_supported_change_type(
    before: CanonicalMetadata,
    after: CanonicalMetadata,
    change_type: ChangeType,
    subject: str,
) -> None:
    changes = diff_canonical_metadata(before, after)

    assert len(changes) == 1
    assert changes[0].change_type is change_type
    assert changes[0].subject == subject
    assert changes[0].before != changes[0].after


def test_rename_is_deterministically_reported_as_remove_then_add() -> None:
    before = _metadata(_field("old_name", 1))
    after = _metadata(_field("new_name", 1))

    changes = diff_canonical_metadata(before, after)

    assert [(change.change_type, change.subject) for change in changes] == [
        (ChangeType.FIELD_REMOVED, "field:old_name"),
        (ChangeType.FIELD_ADDED, "field:new_name"),
    ]


def test_table_to_view_change_keeps_identity_and_reports_asset_type() -> None:
    table = _metadata(_field("id", 1), asset_type=AssetType.TABLE)
    view = replace(table, asset_type=AssetType.VIEW)

    changes = diff_canonical_metadata(table, view)

    assert len(changes) == 1
    assert changes[0].change_type is ChangeType.FIELD_TYPE_CHANGED
    assert changes[0].subject == "asset_type"
    assert changes[0].before == "TABLE"
    assert changes[0].after == "VIEW"


def test_diff_ignores_comments_defaults_and_relationship_resolution_links() -> None:
    field = _field("id", 1)
    relationship = replace(
        _foreign_key(),
        resolution_status=ResolutionStatus.RESOLVED,
        target_asset_id=IDENTITY_TO_UUID,
    )
    before = replace(
        _metadata(field, relationships=(relationship,)),
        object_comment="before",
        fields=(replace(field, comment="before", safe_default_expression="1"),),
    )
    after = replace(
        before,
        object_comment="after",
        fields=(replace(before.fields[0], comment="after", safe_default_expression="2"),),
        relationships=(
            replace(
                relationship,
                target_asset_id=UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"),
            ),
        ),
    )

    assert diff_canonical_metadata(before, after) == ()
