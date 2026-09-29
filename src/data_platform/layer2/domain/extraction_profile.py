"""Reviewed extraction profile identity. No SQL and no credentials."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ExtractionProfile:
    profile_id: str
    profile_version: str
    tenant_id: str
    source_type: str
    asset_type: str
    database: str
    schema_name: str
    object_name: str
    approved_projection: tuple[str, ...]
    denied_objects: tuple[str, ...]
    cursor_field: str
    cursor_ordering: str
    expected_schema_fingerprint: str
    batch_size: int
    statement_timeout_seconds: int
    default_region: str | None = None
    allowed_json_paths: tuple[str, ...] = ()
    normalization_ruleset_id: str = "customer-normalize-f009-v1"
    normalization_ruleset_version: str = "customer-normalize-f009-v1"
