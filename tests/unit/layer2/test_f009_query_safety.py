"""Query safety: no SELECT *, quoted identifiers, no SQL from raw_reference."""

from __future__ import annotations

from dataclasses import replace

import pytest

from data_platform.layer2.contracts.errors import Layer2Error, Layer2ErrorCode
from data_platform.layer2.infrastructure.intake.extraction_profile import load_extraction_profile
from data_platform.layer2.infrastructure.postgres.keyset import (
    assert_query_does_not_use_raw_reference,
    quote_ident,
    render_keyset_query,
)


@pytest.mark.unit
def test_keyset_query_projects_approved_columns_only() -> None:
    query = render_keyset_query(load_extraction_profile(), cursor_after=None)
    folded = query.sql.upper()
    assert "SELECT *" not in folded
    assert "OFFSET" not in folded
    assert query.sql.startswith(
        'SELECT "id", "name", "email", "profile", "created_at" FROM "public"."customer"'
    )
    assert query.parameters == (3,)


@pytest.mark.unit
def test_keyset_query_uses_cursor_not_offset() -> None:
    query = render_keyset_query(load_extraction_profile(), cursor_after="3")
    assert "OFFSET" not in query.sql.upper()
    assert 'WHERE "id" > %s' in query.sql
    assert query.parameters == ("3", 3)


@pytest.mark.unit
def test_select_star_projection_is_rejected() -> None:
    profile = replace(load_extraction_profile(), approved_projection=("id", "*"))
    with pytest.raises(Layer2Error) as caught:
        render_keyset_query(profile, cursor_after=None)
    assert caught.value.code == Layer2ErrorCode.L2_EXTRACTION_COMMAND_INVALID.value


@pytest.mark.unit
def test_identifiers_are_quoted() -> None:
    assert quote_ident("customer") == '"customer"'
    with pytest.raises(Layer2Error):
        quote_ident('customer"; DROP TABLE public.audit_log; --')


@pytest.mark.unit
def test_raw_reference_is_not_interpolated() -> None:
    raw = "postgresql://crm-db/crm_dev"
    query = render_keyset_query(load_extraction_profile(), cursor_after=None)
    assert_query_does_not_use_raw_reference(query.sql, raw)
    with pytest.raises(Layer2Error) as caught:
        assert_query_does_not_use_raw_reference(f"SELECT 1 FROM {raw}", raw)  # noqa: S608
    assert caught.value.code == Layer2ErrorCode.L2_REFERENCE_INVALID.value
