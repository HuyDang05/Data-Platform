"""US3 AC-014: secret canary never lands on persist, log, event, audit, or API."""

from __future__ import annotations

from uuid import uuid4

import pytest

from data_platform.layer2.application.use_cases.ingest_published_asset import IngestPublishedAsset
from data_platform.layer2.contracts.errors import Layer2Error, Layer2ErrorCode
from data_platform.layer2.domain.run_states import InboxStatus
from data_platform.layer2.domain.safety import assert_no_forbidden_keys, forbidden_key_paths
from data_platform.shared.kernel.clock import FixedClock
from integration.layer2.memory_store import FakePlanReader, MemoryIntakeStore
from unit.layer2.conftest_f008 import NOW, intake_policy, valid_plan_document, valid_published_event

CANARY = f"f008-runtime-canary-{uuid4().hex}"


class _AuditProbe:
    def __init__(self) -> None:
        self.payloads: list[str] = []

    def record_idempotency_conflict(self, **kwargs: object) -> None:
        self.payloads.append(repr(kwargs))


def _surfaces(store: MemoryIntakeStore, error: Layer2Error, audit: _AuditProbe) -> str:
    return repr(
        {
            "inbox": store.inbox,
            "runs": store.runs,
            "snapshots": store.snapshots,
            "outbox": store.outbox,
            "error": error.message,
            "code": error.code,
            "audit": audit.payloads,
        }
    )


@pytest.mark.security
def test_forbidden_keys_are_detected_recursively() -> None:
    assert forbidden_key_paths({"nested": {"refresh_token": CANARY}}) == ("nested.refresh_token",)
    with pytest.raises(Layer2Error) as error:
        assert_no_forbidden_keys({"api_key": CANARY})
    assert error.value.code == Layer2ErrorCode.L2_CONTRACT_INVALID
    assert CANARY not in error.value.message


@pytest.mark.security
def test_secret_canary_on_event_is_rejected_and_not_persisted_plaintext() -> None:
    store = MemoryIntakeStore()
    audit = _AuditProbe()
    payload = valid_published_event()
    payload["password"] = CANARY
    with pytest.raises(Layer2Error) as error:
        IngestPublishedAsset(
            store,
            FakePlanReader(valid_plan_document()),
            intake_policy(),
            FixedClock(NOW),
            audit=audit,
        ).execute(payload)
    assert error.value.code == Layer2ErrorCode.L2_CONTRACT_INVALID
    inbox = next(iter(store.inbox.values()))
    assert inbox["status"] == InboxStatus.REJECTED.value
    assert CANARY not in _surfaces(store, error.value, audit)
    assert store.source_adapter_calls == 0
    assert len(store.runs) == 0
    assert len(store.outbox) == 0


@pytest.mark.security
def test_secret_canary_on_plan_is_blocked_without_storing_canary() -> None:
    store = MemoryIntakeStore()
    audit = _AuditProbe()
    plan = valid_plan_document()
    object.__setattr__(
        plan,
        "quality_gates",
        ({"gate": "quality", "expectation": "pass", "secret_ref": CANARY},),
    )
    with pytest.raises(Layer2Error) as error:
        IngestPublishedAsset(
            store,
            FakePlanReader(plan),
            intake_policy(),
            FixedClock(NOW),
            audit=audit,
        ).execute(valid_published_event())
    assert error.value.code == Layer2ErrorCode.L2_CONTRACT_INVALID
    assert CANARY not in _surfaces(store, error.value, audit)
    assert len(store.outbox) == 0
    assert store.source_adapter_calls == 0
