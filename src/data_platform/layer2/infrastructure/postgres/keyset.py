"""Keyset query shape. SQL is derived from the profile, never from raw_reference."""

from __future__ import annotations

import re
from dataclasses import dataclass

from data_platform.layer2.contracts.errors import Layer2Error, Layer2ErrorCode
from data_platform.layer2.domain.extraction_profile import ExtractionProfile

_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


@dataclass(frozen=True, slots=True)
class KeysetQuery:
    sql: str
    parameters: tuple[object, ...]
    columns: tuple[str, ...]
    cursor_field: str
    batch_size: int


def quote_ident(name: str) -> str:
    if not _IDENT.fullmatch(name):
        raise Layer2Error(
            Layer2ErrorCode.L2_REFERENCE_INVALID,
            "Identifier is not allowed",
        )
    return f'"{name}"'


def render_keyset_query(profile: ExtractionProfile, *, cursor_after: str | None) -> KeysetQuery:
    if not profile.approved_projection:
        raise Layer2Error(
            Layer2ErrorCode.L2_EXTRACTION_PROFILE_MISMATCH,
            "Approved projection is empty",
        )
    if profile.cursor_field not in profile.approved_projection:
        raise Layer2Error(
            Layer2ErrorCode.L2_STABLE_CURSOR_REQUIRED,
            "Stable cursor is not in the approved projection",
        )
    if "*" in profile.approved_projection:
        raise Layer2Error(
            Layer2ErrorCode.L2_EXTRACTION_COMMAND_INVALID,
            "SELECT * is not allowed",
        )
    columns = tuple(quote_ident(name) for name in profile.approved_projection)
    table = f"{quote_ident(profile.schema_name)}.{quote_ident(profile.object_name)}"
    cursor = quote_ident(profile.cursor_field)
    select_list = ", ".join(columns)
    if cursor_after is None:
        sql = f"SELECT {select_list} FROM {table} ORDER BY {cursor} ASC LIMIT %s"  # noqa: S608
        parameters: tuple[object, ...] = (profile.batch_size,)
    else:
        sql = (
            f"SELECT {select_list} FROM {table} WHERE {cursor} > %s ORDER BY {cursor} ASC LIMIT %s"  # noqa: S608
        )
        parameters = (cursor_after, profile.batch_size)
    folded = sql.upper()
    if "SELECT *" in folded.replace(" ", " "):
        raise Layer2Error(
            Layer2ErrorCode.L2_EXTRACTION_COMMAND_INVALID,
            "SELECT * is not allowed",
        )
    if "OFFSET" in folded:
        raise Layer2Error(
            Layer2ErrorCode.L2_EXTRACTION_COMMAND_INVALID,
            "OFFSET is not allowed when a stable cursor exists",
        )
    return KeysetQuery(
        sql=sql,
        parameters=parameters,
        columns=profile.approved_projection,
        cursor_field=profile.cursor_field,
        batch_size=profile.batch_size,
    )


def assert_query_does_not_use_raw_reference(sql: str, raw_reference: str | None) -> None:
    if raw_reference and raw_reference in sql:
        raise Layer2Error(
            Layer2ErrorCode.L2_REFERENCE_INVALID,
            "raw_reference must not be interpolated into SQL",
        )
