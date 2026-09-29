"""Controlled PostgreSQL reads. Credentials resolve only at this boundary."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from hashlib import sha256
from json import dumps
from typing import Any
from uuid import UUID

from data_platform.layer2.domain.extraction_profile import ExtractionProfile
from data_platform.layer2.infrastructure.postgres.keyset import render_keyset_query

GOLD_SCHEMA = {
    "id": "integer",
    "name": "text",
    "email": "text",
    "profile": "jsonb",
    "created_at": "timestamptz",
}


class MemoryControlledAccess:
    """In-process read-only source used by F009 tests. Never talks to Layer 1."""

    def __init__(
        self,
        rows: Sequence[Mapping[str, Any]],
        *,
        schema_columns: Mapping[str, str] | None = None,
        snapshot_marker: str = "fake-snapshot-1",
    ) -> None:
        self._rows = [dict(row) for row in rows]
        self.schema_columns = dict(schema_columns or GOLD_SCHEMA)
        self.snapshot_marker = snapshot_marker
        self.sql_log: list[str] = []
        self.inspect_calls = 0
        self.fetch_calls = 0
        self.dml_calls = 0

    def preflight(
        self,
        *,
        tenant_id: str,
        run_id: UUID,
        binding_id: str,
        object_name: str,
        projected_columns: Sequence[str],
    ) -> Mapping[str, object]:
        del tenant_id, run_id, binding_id, projected_columns
        if object_name == "audit_log":
            return {"outcome": "DENIED", "isolation": "REPEATABLE READ", "read_only": True}
        return {"outcome": "ALLOWED", "isolation": "REPEATABLE READ", "read_only": True}

    def inspect_schema(
        self,
        *,
        tenant_id: str,
        run_id: UUID,
        binding_id: str,
        schema_name: str,
        object_name: str,
    ) -> Mapping[str, str]:
        del tenant_id, run_id, binding_id, schema_name
        self.inspect_calls += 1
        if object_name == "audit_log":
            return {}
        return dict(self.schema_columns)

    def fetch_keyset_page(
        self,
        *,
        tenant_id: str,
        run_id: UUID,
        binding_id: str,
        profile: ExtractionProfile,
        cursor_after: str | None,
        batch_size: int,
    ) -> Mapping[str, object]:
        del tenant_id, run_id, binding_id, batch_size
        query = render_keyset_query(profile, cursor_after=cursor_after)
        self.sql_log.append(query.sql)
        self.fetch_calls += 1
        ordered = sorted(self._rows, key=lambda row: int(row["id"]))
        if cursor_after is None:
            page = ordered[: query.batch_size]
        else:
            page = [row for row in ordered if int(row["id"]) > int(cursor_after)][
                : query.batch_size
            ]
        projected = [{key: row.get(key) for key in query.columns} for row in page]
        payload = dumps(projected, sort_keys=True, default=str, separators=(",", ":"))
        encoded = payload.encode("utf-8")
        return {
            "rows": projected,
            "sql": query.sql,
            "parameters": query.parameters,
            "source_snapshot_marker": self.snapshot_marker,
            "content_checksum": sha256(encoded).hexdigest(),
            "byte_count": len(encoded),
            "isolation": "REPEATABLE READ",
            "read_only": True,
        }
