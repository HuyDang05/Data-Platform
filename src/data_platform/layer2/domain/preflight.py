"""Preflight for F009 structured extraction. Does not query source records."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass
from urllib.parse import urlsplit
from uuid import UUID

from data_platform.layer2.contracts.errors import Layer2Error, Layer2ErrorCode
from data_platform.layer2.domain.routing import STRUCTURED_EXTRACTION
from data_platform.layer2.domain.run_states import ProcessingRunStatus, StepRunStatus
from data_platform.layer2.domain.extraction_profile import ExtractionProfile
from data_platform.layer2.domain.source_binding import SourceBinding

_ALLOWED_RUN = frozenset(
    {ProcessingRunStatus.QUEUED.value, ProcessingRunStatus.RUNNING.value}
)
_ALLOWED_STEP = frozenset(
    {
        StepRunStatus.QUEUED.value,
        StepRunStatus.PREFLIGHT.value,
        StepRunStatus.RUNNING.value,
    }
)
_COMPATIBLE_TYPES = {
    "id": frozenset({"integer", "bigint", "int", "int4", "int8"}),
    "name": frozenset({"text", "varchar", "character varying"}),
    "email": frozenset({"text", "varchar", "character varying"}),
    "profile": frozenset({"jsonb", "json"}),
    "created_at": frozenset({"timestamptz", "timestamp with time zone", "timestamp"}),
}


@dataclass(frozen=True, slots=True)
class PreflightSuccess:
    profile: ExtractionProfile
    binding: SourceBinding
    schema_fingerprint: str


def projection_fingerprint(schema_name: str, object_name: str, columns: tuple[str, ...]) -> str:
    material = f"{schema_name}.{object_name}:{','.join(columns)}"
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def assert_raw_reference_supported(raw_reference: str | None) -> None:
    if raw_reference is None or not raw_reference.strip():
        raise Layer2Error(
            Layer2ErrorCode.L2_REFERENCE_INVALID,
            "raw_reference is missing",
        )
    parsed = urlsplit(raw_reference)
    if parsed.scheme in {"postgresql", "postgres"}:
        return
    parts = raw_reference.split(".")
    if len(parts) == 3 and all(part.replace("_", "").isalnum() for part in parts):
        return
    raise Layer2Error(
        Layer2ErrorCode.L2_REFERENCE_INVALID,
        "raw_reference is not a supported PostgreSQL URI",
    )


def run_preflight(
    *,
    tenant_id: str,
    run: Mapping[str, object],
    snapshot: Mapping[str, object],
    step: Mapping[str, object],
    profile: ExtractionProfile | None,
    binding: SourceBinding | None,
    schema_columns: Mapping[str, str] | None,
    inspect_schema: bool,
) -> PreflightSuccess:
    if str(run.get("tenant_id")) != tenant_id:
        raise Layer2Error(Layer2ErrorCode.L2_TENANT_MISMATCH, "Tenant does not match the run")
    if str(run.get("status")) not in _ALLOWED_RUN:
        raise Layer2Error(Layer2ErrorCode.L2_RUN_NOT_QUEUED, "Run is not ready for extraction")
    if str(run.get("route") or snapshot.get("route")) != STRUCTURED_EXTRACTION:
        raise Layer2Error(
            Layer2ErrorCode.L2_PROCESSOR_UNSUPPORTED,
            "Route is not STRUCTURED_EXTRACTION",
        )
    if str(snapshot.get("plan_fingerprint")) != str(run.get("plan_fingerprint")):
        raise Layer2Error(
            Layer2ErrorCode.L2_EXTRACTION_PROFILE_MISMATCH,
            "Snapshot fingerprint does not match the run",
        )
    if str(step.get("status")) not in _ALLOWED_STEP:
        raise Layer2Error(Layer2ErrorCode.L2_STEP_NOT_QUEUED, "Step is not ready for extraction")
    if profile is None:
        raise Layer2Error(
            Layer2ErrorCode.L2_EXTRACTION_PROFILE_NOT_FOUND,
            "No extraction profile is registered for the object",
        )
    object_name = profile.object_name
    if object_name in profile.denied_objects or object_name == "audit_log":
        raise Layer2Error(
            Layer2ErrorCode.L2_SOURCE_NOT_ALLOWED,
            "Object is not on the Layer 2 allowlist",
        )
    if binding is None:
        raise Layer2Error(
            Layer2ErrorCode.L2_SOURCE_BINDING_NOT_FOUND,
            "Layer 2 source binding was not found",
        )
    if object_name in binding.denied_objects or object_name not in binding.object_allowlist:
        raise Layer2Error(
            Layer2ErrorCode.L2_SOURCE_NOT_ALLOWED,
            "Object is not on the Layer 2 allowlist",
        )
    if profile.schema_name not in binding.schema_allowlist:
        raise Layer2Error(
            Layer2ErrorCode.L2_SOURCE_NOT_ALLOWED,
            "Schema is not on the Layer 2 allowlist",
        )
    if str(run.get("source_type") or "POSTGRESQL") != "POSTGRESQL":
        raise Layer2Error(
            Layer2ErrorCode.L2_SOURCE_NOT_ALLOWED,
            "Source type is not PostgreSQL",
        )
    if not profile.approved_projection:
        raise Layer2Error(
            Layer2ErrorCode.L2_EXTRACTION_PROFILE_MISMATCH,
            "Approved projection is empty",
        )
    if not profile.cursor_field:
        raise Layer2Error(
            Layer2ErrorCode.L2_STABLE_CURSOR_REQUIRED,
            "Stable cursor is required",
        )
    if profile.cursor_field not in profile.approved_projection:
        raise Layer2Error(
            Layer2ErrorCode.L2_STABLE_CURSOR_REQUIRED,
            "Stable cursor is not in the approved projection",
        )
    assert_raw_reference_supported(str(snapshot.get("raw_reference") or "") or None)
    if UUID(str(binding.source_id)) != UUID(str(run["source_id"])):
        raise Layer2Error(
            Layer2ErrorCode.L2_SOURCE_BINDING_NOT_FOUND,
            "Binding source_id does not match the run",
        )
    if not inspect_schema:
        return PreflightSuccess(profile, binding, profile.expected_schema_fingerprint)
    if schema_columns is None:
        raise Layer2Error(Layer2ErrorCode.L2_SCHEMA_DRIFT, "Source schema is unavailable")
    for column in profile.approved_projection:
        if column not in schema_columns:
            raise Layer2Error(
                Layer2ErrorCode.L2_SCHEMA_DRIFT,
                "Required column is missing from the source schema",
            )
        actual = schema_columns[column].lower()
        allowed = _COMPATIBLE_TYPES.get(column)
        if allowed is not None and actual not in allowed:
            raise Layer2Error(
                Layer2ErrorCode.L2_SCHEMA_DRIFT,
                "Required column type is not compatible",
            )
    fingerprint = projection_fingerprint(
        profile.schema_name, profile.object_name, profile.approved_projection
    )
    if fingerprint != profile.expected_schema_fingerprint:
        raise Layer2Error(
            Layer2ErrorCode.L2_EXTRACTION_PROFILE_MISMATCH,
            "Schema fingerprint does not match the extraction profile",
        )
    return PreflightSuccess(profile, binding, fingerprint)
