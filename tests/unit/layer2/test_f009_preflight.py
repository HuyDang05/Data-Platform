"""Preflight: profile, cursor, allowlist, snapshot fingerprint."""

from __future__ import annotations

from dataclasses import replace
from uuid import UUID

import pytest

from data_platform.layer2.contracts.errors import Layer2Error, Layer2ErrorCode
from data_platform.layer2.domain.preflight import projection_fingerprint, run_preflight
from data_platform.layer2.domain.routing import STRUCTURED_EXTRACTION
from data_platform.layer2.infrastructure.intake.extraction_profile import load_extraction_profile
from data_platform.layer2.infrastructure.postgres.bindings import load_source_bindings
from unit.layer2.conftest_f008 import FINGERPRINT, SOURCE_ID, TENANT


def _run(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "tenant_id": TENANT,
        "status": "QUEUED",
        "route": STRUCTURED_EXTRACTION,
        "plan_fingerprint": FINGERPRINT,
        "source_id": SOURCE_ID,
        "source_type": "POSTGRESQL",
    }
    payload.update(overrides)
    return payload


def _snapshot(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "tenant_id": TENANT,
        "route": STRUCTURED_EXTRACTION,
        "plan_fingerprint": FINGERPRINT,
        "raw_reference": "postgresql://crm-db:5432/crm_dev",
    }
    payload.update(overrides)
    return payload


def _step(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {"status": "QUEUED", "step_key": STRUCTURED_EXTRACTION}
    payload.update(overrides)
    return payload


@pytest.mark.unit
def test_gold_profile_fingerprint_matches_approved_projection() -> None:
    profile = load_extraction_profile()
    assert (
        projection_fingerprint(
            profile.schema_name, profile.object_name, profile.approved_projection
        )
        == profile.expected_schema_fingerprint
    )


@pytest.mark.unit
def test_preflight_accepts_gold_profile_and_binding() -> None:
    profile = load_extraction_profile()
    binding = load_source_bindings()[0]
    ready = run_preflight(
        tenant_id=TENANT,
        run=_run(),
        snapshot=_snapshot(),
        step=_step(),
        profile=profile,
        binding=binding,
        schema_columns=None,
        inspect_schema=False,
    )
    assert ready.profile.object_name == "customer"
    assert ready.binding.binding_id == "binding-f009-crm-customer-v1"
    assert not any(
        value == "password" for value in (ready.binding.secret_alias, ready.binding.role_alias)
    )
    assert ready.binding.secret_alias == "layer2-source-password"  # noqa: S105


@pytest.mark.unit
def test_missing_profile_is_not_found() -> None:
    with pytest.raises(Layer2Error) as caught:
        run_preflight(
            tenant_id=TENANT,
            run=_run(),
            snapshot=_snapshot(),
            step=_step(),
            profile=None,
            binding=load_source_bindings()[0],
            schema_columns=None,
            inspect_schema=False,
        )
    assert caught.value.code == Layer2ErrorCode.L2_EXTRACTION_PROFILE_NOT_FOUND.value


@pytest.mark.unit
def test_missing_cursor_is_rejected() -> None:
    profile = replace(load_extraction_profile(), cursor_field="")
    with pytest.raises(Layer2Error) as caught:
        run_preflight(
            tenant_id=TENANT,
            run=_run(),
            snapshot=_snapshot(),
            step=_step(),
            profile=profile,
            binding=load_source_bindings()[0],
            schema_columns=None,
            inspect_schema=False,
        )
    assert caught.value.code == Layer2ErrorCode.L2_STABLE_CURSOR_REQUIRED.value


@pytest.mark.unit
def test_audit_log_is_not_allowed() -> None:
    profile = replace(load_extraction_profile(), object_name="audit_log")
    with pytest.raises(Layer2Error) as caught:
        run_preflight(
            tenant_id=TENANT,
            run=_run(),
            snapshot=_snapshot(),
            step=_step(),
            profile=profile,
            binding=load_source_bindings()[0],
            schema_columns=None,
            inspect_schema=False,
        )
    assert caught.value.code == Layer2ErrorCode.L2_SOURCE_NOT_ALLOWED.value


@pytest.mark.unit
def test_snapshot_fingerprint_mismatch_is_blocked() -> None:
    with pytest.raises(Layer2Error) as caught:
        run_preflight(
            tenant_id=TENANT,
            run=_run(),
            snapshot=_snapshot(plan_fingerprint="b" * 64),
            step=_step(),
            profile=load_extraction_profile(),
            binding=load_source_bindings()[0],
            schema_columns=None,
            inspect_schema=False,
        )
    assert caught.value.code == Layer2ErrorCode.L2_EXTRACTION_PROFILE_MISMATCH.value


@pytest.mark.unit
def test_schema_fingerprint_mismatch_is_blocked() -> None:
    profile = replace(load_extraction_profile(), expected_schema_fingerprint="0" * 64)
    with pytest.raises(Layer2Error) as caught:
        run_preflight(
            tenant_id=TENANT,
            run=_run(),
            snapshot=_snapshot(),
            step=_step(),
            profile=profile,
            binding=load_source_bindings()[0],
            schema_columns={
                "id": "integer",
                "name": "text",
                "email": "text",
                "profile": "jsonb",
                "created_at": "timestamptz",
            },
            inspect_schema=True,
        )
    assert caught.value.code == Layer2ErrorCode.L2_EXTRACTION_PROFILE_MISMATCH.value


@pytest.mark.unit
def test_binding_source_id_must_match_run() -> None:
    with pytest.raises(Layer2Error) as caught:
        run_preflight(
            tenant_id=TENANT,
            run=_run(source_id=UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")),
            snapshot=_snapshot(),
            step=_step(),
            profile=load_extraction_profile(),
            binding=load_source_bindings()[0],
            schema_columns=None,
            inspect_schema=False,
        )
    assert caught.value.code == Layer2ErrorCode.L2_SOURCE_BINDING_NOT_FOUND.value
