import json
from datetime import datetime, timedelta
from pathlib import Path
from uuid import UUID

import pytest

from data_platform.layer1.validation_discovery.application.authorization import (
    AccessDenied,
    authorize,
)
from data_platform.layer1.validation_discovery.application.commands.build_candidate import (
    build_candidate,
)
from data_platform.layer1.validation_discovery.application.commands.cancel_discovery import (
    cancel_discovery,
)
from data_platform.layer1.validation_discovery.application.commands.execute_discovery import (
    accept_page,
    complete_discovery,
)
from data_platform.layer1.validation_discovery.application.commands.execute_validation import (
    execute_validation,
)
from data_platform.layer1.validation_discovery.application.commands.manage_reference import (
    renew_reference,
)
from data_platform.layer1.validation_discovery.application.commands.request_discovery import (
    request_discovery,
)
from data_platform.layer1.validation_discovery.application.commands.resume_discovery import (
    resume_discovery,
)
from data_platform.layer1.validation_discovery.application.events import (
    build_event,
    publication_event_types,
)
from data_platform.layer1.validation_discovery.application.idempotency import (
    IdempotencyConflict,
    make_receipt,
    replay,
    request_hash,
)
from data_platform.layer1.validation_discovery.application.models import (
    AccessContext,
    CommandMetadata,
    CommandResult,
    RunRequest,
)
from data_platform.layer1.validation_discovery.application.queries.artefacts import stable_page
from data_platform.layer1.validation_discovery.contracts.v1 import TechnicalDiscoveryPageV1
from data_platform.layer1.validation_discovery.domain.discovery import DiscoveryCheckpoint
from data_platform.layer1.validation_discovery.domain.references import issue_reference
from data_platform.layer1.validation_discovery.domain.runs import RunAggregate
from data_platform.layer1.validation_discovery.domain.values import RunSnapshot, RunState
from data_platform.layer1.validation_discovery.infrastructure.artefacts.store import (
    InMemoryArtefactStore,
)


@pytest.mark.unit
def test_authorization_is_non_disclosing_and_idempotency_is_exact(now: datetime) -> None:
    context = AccessContext(
        "org", "principal", frozenset({"source-admin"}), "management", UUID(int=1), UUID(int=2)
    )
    authorize(context, action="publish", resource_organization_id="org")
    with pytest.raises(AccessDenied, match="not found"):
        authorize(context, action="read", resource_organization_id="foreign")
    value_hash = request_hash({"a": 1})
    receipt = make_receipt(
        organization_id="org",
        command_kind="publish",
        key="key",
        request_hash_value=value_hash,
        result=CommandResult(200, {"ok": True}),
        now=now,
    )
    assert replay(receipt, expected_hash=value_hash, now=now).replayed
    with pytest.raises(IdempotencyConflict):
        replay(receipt, expected_hash=request_hash({"a": 2}), now=now)
    assert replay(receipt, expected_hash=value_hash, now=now + timedelta(hours=25)) is None


@pytest.mark.unit
def test_run_execution_candidate_reference_and_event_flows(
    now: datetime, snapshot: RunSnapshot
) -> None:
    run = RunAggregate(UUID(int=10), snapshot).claim(
        owner="worker", now=now, expires_at=now + timedelta(seconds=30)
    )
    completed, evidence = execute_validation(
        run,
        execute_step=lambda step: {"status": "PASSED", "code": step.value},
        now=now,
    )
    assert completed.state is RunState.SUCCEEDED and len(evidence) == 7
    context = AccessContext(
        "org", "principal", frozenset({"source-admin"}), "management", UUID(int=1), UUID(int=2)
    )
    request = RunRequest(UUID(int=11), snapshot, CommandMetadata(context, "key", now))
    discovery = request_discovery(request, validation=completed, now=now)
    fixture = Path(
        "specs/003-l1-m03-validation-discovery/contracts/examples/technical-discovery-page-v1.json"
    )
    page = TechnicalDiscoveryPageV1.model_validate(json.loads(fixture.read_text(encoding="utf-8")))
    checkpoint = accept_page(DiscoveryCheckpoint(), page, run=discovery)
    assert checkpoint.accepted_items == len(page.items)
    partial = complete_discovery(discovery, now=now, partial=True)
    assert resume_discovery(partial, snapshot).state is RunState.QUEUED
    assert cancel_discovery(discovery, now=now).state is RunState.CANCELLED
    items = [{"kind": "COLUMN", "identity": "public.t.id", "attributes": {}}]
    candidate = build_candidate(
        candidate_id=UUID(int=12),
        source_id=UUID(int=1),
        config_version_id=UUID(int=2),
        discovery_run_id=UUID(int=11),
        items=items,
        previous=None,
        created_at=now,
        artefacts=InMemoryArtefactStore(),
    )
    assert candidate.structure.inline is not None
    reference = issue_reference(
        reference_id=UUID(int=13),
        source_id=UUID(int=1),
        config_version_id=UUID(int=2),
        manifest_id=UUID(int=14),
        capabilities={"READ"},
        allowed_capabilities={"READ"},
        now=now,
    )
    old, replacement = renew_reference(
        reference, new_reference_id=UUID(int=15), now=now, allowed_capabilities={"READ"}
    )
    assert old.state.value == "REVOKED" and replacement.state.value == "ACTIVE"
    event = build_event(
        event_id=UUID(int=16),
        event_type="type",
        organization_id="org",
        aggregate_id=UUID(int=1),
        aggregate_version=1,
        correlation_id=UUID(int=2),
        occurred_at=now,
        payload={"kind": "SAFE"},
    )
    assert event["producer"] == "L1-M03"
    assert publication_event_types("NO_CHANGE") == ()
    assert len(publication_event_types("INITIAL")) == 2
    assert stable_page((1, 2, 3), offset=0, size=2) == ((1, 2), 2)
