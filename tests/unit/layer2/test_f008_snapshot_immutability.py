"""AC-017: workflow snapshot is immutable after it is planned."""

from __future__ import annotations

from dataclasses import FrozenInstanceError, replace
from uuid import uuid4

import pytest

from data_platform.layer2.application.use_cases.ingest_published_asset import IngestPublishedAsset
from data_platform.layer2.contracts.errors import Layer2Error, Layer2ErrorCode
from data_platform.layer2.domain.inbox import parse_published_event
from data_platform.layer2.domain.workflow_snapshot import (
    create_workflow_snapshot,
    replace_workflow_snapshot,
)
from data_platform.shared.kernel.clock import FixedClock
from integration.layer2.memory_store import FakePlanReader, MemoryIntakeStore
from unit.layer2.conftest_f008 import NOW, intake_policy, valid_plan_document, valid_published_event


@pytest.mark.unit
def test_workflow_snapshot_dataclass_is_frozen() -> None:
    snapshot = create_workflow_snapshot(
        snapshot_id=uuid4(),
        event=parse_published_event(valid_published_event()),
        plan=valid_plan_document(),
        run_id=uuid4(),
        route="STRUCTURED_EXTRACTION",
        policy=intake_policy(),
        now=NOW,
    )
    with pytest.raises(FrozenInstanceError):
        snapshot.policy_version = "mutated"  # type: ignore[misc]


@pytest.mark.unit
def test_replace_workflow_snapshot_is_rejected_after_planned() -> None:
    store = MemoryIntakeStore()
    IngestPublishedAsset(
        store, FakePlanReader(valid_plan_document()), intake_policy(), FixedClock(NOW)
    ).execute(valid_published_event())
    row = next(iter(store.snapshots.values()))
    snapshot = create_workflow_snapshot(
        snapshot_id=row["snapshot_id"],  # type: ignore[arg-type]
        event=parse_published_event(valid_published_event()),
        plan=valid_plan_document(),
        run_id=row["run_id"],  # type: ignore[arg-type]
        route=str(row["route"]),
        policy=intake_policy(),
        now=NOW,
    )
    original = str(row["policy_version"])
    with pytest.raises(Layer2Error) as error:
        replace_workflow_snapshot(snapshot, policy_version="intake-policy-mutated")
    assert error.value.code == Layer2ErrorCode.L2_INTERNAL_ERROR
    with pytest.raises(Layer2Error), store.transaction() as unit:
        unit.replace_workflow_snapshot(snapshot.snapshot_id, policy_version="x")
    assert next(iter(store.snapshots.values()))["policy_version"] == original
    later_policy = replace(intake_policy(), policy_version="later-policy")
    assert original != later_policy.policy_version
