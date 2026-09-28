"""US3: fail-closed identity, contract, trust, and lifecycle mapping."""

from __future__ import annotations

from uuid import uuid4

import pytest

from data_platform.layer2.application.use_cases.ingest_published_asset import IngestPublishedAsset
from data_platform.layer2.contracts.errors import Layer2Error, Layer2ErrorCode
from data_platform.layer2.domain.event_contract import validate_published_event_payload
from data_platform.layer2.domain.inbox import parse_published_event
from data_platform.layer2.domain.processing_run import reconcile_handoff
from data_platform.layer2.domain.run_states import InboxStatus, ProcessingRunStatus
from data_platform.shared.kernel.clock import FixedClock
from integration.layer2.memory_store import FakePlanReader, MemoryIntakeStore
from unit.layer2.conftest_f008 import (
    NOW,
    TENANT,
    intake_policy,
    valid_plan_document,
    valid_published_event,
)


def _ingest(store: MemoryIntakeStore, plan: object | None = None) -> IngestPublishedAsset:
    return IngestPublishedAsset(
        store,
        FakePlanReader(plan if plan is not None else valid_plan_document()),
        intake_policy(),
        FixedClock(NOW),
    )


@pytest.mark.unit
def test_unsupported_event_schema_is_rejected() -> None:
    payload = valid_published_event()
    payload["schema_version"] = "2.0"
    with pytest.raises(Layer2Error) as error:
        validate_published_event_payload(payload)
    assert error.value.code == Layer2ErrorCode.L2_SCHEMA_VERSION_UNSUPPORTED


@pytest.mark.unit
def test_unsupported_plan_schema_is_rejected() -> None:
    plan = valid_plan_document()
    object.__setattr__(plan, "schema_version", "2.0")
    event = parse_published_event(valid_published_event())
    with pytest.raises(Layer2Error) as error:
        reconcile_handoff(event, plan)
    assert error.value.code == Layer2ErrorCode.L2_SCHEMA_VERSION_UNSUPPORTED


@pytest.mark.unit
def test_naive_occurred_at_is_contract_invalid() -> None:
    payload = valid_published_event()
    payload["occurred_at"] = "2026-09-28T08:00:00"
    with pytest.raises(Layer2Error) as error:
        validate_published_event_payload(payload)
    assert error.value.code == Layer2ErrorCode.L2_CONTRACT_INVALID


@pytest.mark.unit
def test_extra_event_field_is_contract_invalid() -> None:
    payload = valid_published_event()
    payload["plan_fingerprint"] = "a" * 64
    with pytest.raises(Layer2Error) as error:
        validate_published_event_payload(payload)
    assert error.value.code == Layer2ErrorCode.L2_CONTRACT_INVALID


@pytest.mark.unit
@pytest.mark.parametrize(
    ("mutate_event", "mutate_plan", "code"),
    [
        (
            lambda event: event.__setitem__("tenant_id", "other-tenant"),
            None,
            Layer2ErrorCode.L2_TENANT_MISMATCH,
        ),
        (
            lambda event: event.__setitem__("asset_id", str(uuid4())),
            None,
            Layer2ErrorCode.L2_ASSET_ID_MISMATCH,
        ),
        (
            lambda event: event.__setitem__("asset_version", 9),
            None,
            Layer2ErrorCode.L2_ASSET_VERSION_MISMATCH,
        ),
        (
            lambda event: event.__setitem__("processing_plan_version", 9),
            None,
            Layer2ErrorCode.L2_PLAN_VERSION_MISMATCH,
        ),
        (
            lambda event: event.__setitem__("catalog_ref", "ERP_DB.public.other"),
            None,
            Layer2ErrorCode.L2_CATALOG_REFERENCE_MISMATCH,
        ),
    ],
)
def test_identity_mismatch_codes(
    mutate_event: object, mutate_plan: object, code: Layer2ErrorCode
) -> None:
    del mutate_plan
    payload = valid_published_event()
    mutate_event(payload)  # type: ignore[operator]
    event = parse_published_event(payload)
    with pytest.raises(Layer2Error) as error:
        reconcile_handoff(event, valid_plan_document())
    assert error.value.code == code


@pytest.mark.unit
@pytest.mark.parametrize("status", ["DRAFT", "BLOCKED", "STALE", "SUPERSEDED"])
def test_plan_lifecycle_is_not_ready(status: str) -> None:
    plan = valid_plan_document()
    object.__setattr__(plan, "status", status)
    with pytest.raises(Layer2Error) as error:
        reconcile_handoff(parse_published_event(valid_published_event()), plan)
    assert error.value.code == Layer2ErrorCode.L2_PLAN_NOT_READY


@pytest.mark.unit
def test_matching_provisional_trust_is_blocked() -> None:
    payload = valid_published_event()
    payload["trust_state"] = "PROVISIONAL"
    plan = valid_plan_document()
    object.__setattr__(plan, "trust_state", "PROVISIONAL")
    with pytest.raises(Layer2Error) as error:
        reconcile_handoff(parse_published_event(payload), plan)
    assert error.value.code == Layer2ErrorCode.L2_TRUST_STATE_BLOCKED


@pytest.mark.unit
def test_trust_mismatch_is_contract_invalid() -> None:
    plan = valid_plan_document()
    object.__setattr__(plan, "trust_state", "PROVISIONAL")
    with pytest.raises(Layer2Error) as error:
        reconcile_handoff(parse_published_event(valid_published_event()), plan)
    assert error.value.code == Layer2ErrorCode.L2_CONTRACT_INVALID


@pytest.mark.unit
def test_malformed_fingerprint_is_invalid() -> None:
    plan = valid_plan_document()
    object.__setattr__(plan, "plan_fingerprint", "not-a-sha256")
    with pytest.raises(Layer2Error) as error:
        reconcile_handoff(parse_published_event(valid_published_event()), plan)
    assert error.value.code == Layer2ErrorCode.L2_PLAN_FINGERPRINT_INVALID


@pytest.mark.unit
def test_ingest_mismatch_persists_blocked_without_queue() -> None:
    store = MemoryIntakeStore()
    payload = valid_published_event()
    payload["tenant_id"] = "other-tenant"
    with pytest.raises(Layer2Error) as error:
        _ingest(store).execute(payload)
    assert error.value.code == Layer2ErrorCode.L2_TENANT_MISMATCH
    assert len(store.outbox) == 0
    assert store.source_adapter_calls == 0
    run = next(iter(store.runs.values()))
    assert run["status"] == ProcessingRunStatus.BLOCKED.value
    assert run["error_code"] == Layer2ErrorCode.L2_TENANT_MISMATCH
    inbox = next(iter(store.inbox.values()))
    assert inbox["status"] == InboxStatus.ACCEPTED.value
    assert payload["tenant_id"] != TENANT
