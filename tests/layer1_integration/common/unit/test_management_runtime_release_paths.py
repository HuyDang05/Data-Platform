"""Release-path tests for the durable Layer 1 management facade."""

from __future__ import annotations

import hashlib
import json
from collections import deque
from contextlib import nullcontext
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest

from data_platform.layer1_integration.contracts.v1 import EventEnvelopeV1
from data_platform.layer1_integration.m01_source_registry.infrastructure.db.models import (
    ConfigVersionRow,
    SourceRow,
)
from data_platform.layer1_integration.m03_validation_discovery.infrastructure.db.models import (
    AuditEventRow,
    CandidateReviewRow,
    CommandReceiptRow,
    DiscoveryRunRow,
    ManifestCandidateRow,
    OutboxEventRow,
    ReadReferenceRow,
    SourceManifestRow,
)
from data_platform.layer1_integration.wiring import management_runtime as runtime


class _Result:
    def __init__(self, values: list[Any]) -> None:
        self._values = values

    def scalars(self) -> list[Any]:
        return self._values


class _Session:
    def __init__(
        self,
        *,
        scalars: list[Any] | None = None,
        executes: list[list[Any]] | None = None,
        gets: dict[tuple[type[Any], UUID], Any] | None = None,
    ) -> None:
        self.scalar_values = deque(scalars or [])
        self.execute_values = deque(executes or [])
        self.get_values = gets or {}
        self.added: list[Any] = []
        self.flush_count = 0

    def scalar(self, _statement: Any) -> Any:
        return self.scalar_values.popleft() if self.scalar_values else None

    def execute(self, _statement: Any) -> _Result:
        if self.execute_values:
            return _Result(self.execute_values.popleft())
        return _Result([item for item in self.added if isinstance(item, CandidateReviewRow)])

    def get(self, row_type: type[Any], identifier: UUID, **_kwargs: Any) -> Any:
        return self.get_values.get((row_type, identifier))

    def add(self, value: Any) -> None:
        self.added.append(value)

    def flush(self) -> None:
        self.flush_count += 1


class _SessionFactory:
    def __init__(self, session: _Session) -> None:
        self.session = session

    def __call__(self) -> Any:
        return nullcontext(self.session)

    def begin(self) -> Any:
        return nullcontext(self.session)


def _facade(session: _Session) -> runtime.Layer1ManagementFacade:
    value = object.__new__(runtime.Layer1ManagementFacade)
    value._database = SimpleNamespace(session_factory=_SessionFactory(session))
    return value


def _asset(identity: str = "gdrive://drive-1/file-1", state: str = "ELIGIBLE") -> dict[str, Any]:
    return {
        "kind": "FILE",
        "identity": identity,
        "parent": "gdrive://drive-1/root",
        "technical_metadata": {
            "drive_id": "drive-1",
            "root_folder_id": "root",
            "file_id": "file-1",
            "mime_type": "application/pdf",
            "path": "/Policy.pdf",
        },
        "eligibility_state": state,
        "eligibility_reason": "MIME policy v1",
        "fact_origin": "DISCOVERED",
        "provenance": {"provider": "google-drive", "content_read": False},
    }


def _candidate(*, state: str = "APPROVED", eligibility: str = "ELIGIBLE") -> Any:
    now = datetime.now(UTC)
    return SimpleNamespace(
        candidate_id=uuid4(),
        organization_id="thesis-org",
        source_id=uuid4(),
        config_version_id=uuid4(),
        discovery_run_id=uuid4(),
        structure={"inline": json.dumps([_asset(state=eligibility)])},
        fingerprint="a" * 64,
        change_type="INITIAL",
        provenance={
            "policy_version": "google-drive-mime-v1",
            "source_binding": "immutable",
        },
        state=state,
        decision_version=0,
        created_at=now,
    )


def _asset_id(candidate: Any) -> str:
    return hashlib.sha256(f"{candidate.candidate_id}:gdrive://drive-1/file-1".encode()).hexdigest()[
        :32
    ]


def test_publish_creates_manifest_reference_receipt_outbox_and_audit(monkeypatch: Any) -> None:
    candidate = _candidate()
    discovery = SimpleNamespace(
        state="SUCCEEDED",
        run_id=candidate.discovery_run_id,
        validation_run_id=uuid4(),
        config_hash="b" * 64,
        policy_version="google-drive-mime-v1",
        adapter_snapshot={
            "key": "google-drive-metadata",
            "version": "1.0.0",
            "checksum": "c" * 64,
            "connector_key": "google-drive",
        },
    )
    source = SimpleNamespace(
        source_id=candidate.source_id,
        organization_id="thesis-org",
        lifecycle="ACTIVE",
    )
    config = SimpleNamespace(
        config_version_id=candidate.config_version_id,
        source_id=candidate.source_id,
        credential_ref_id=uuid4(),
    )
    session = _Session(
        scalars=[None, candidate, None],
        executes=[[], []],
        gets={
            (DiscoveryRunRow, candidate.discovery_run_id): discovery,
            (SourceRow, candidate.source_id): source,
            (ConfigVersionRow, candidate.config_version_id): config,
        },
    )
    prepared: list[Any] = []
    monkeypatch.setattr(
        runtime,
        "SqlM03SourcePublicationParticipant",
        lambda: SimpleNamespace(prepare=lambda fact, _session: prepared.append(fact)),
    )

    receipt = _facade(session).publish(
        str(candidate.candidate_id),
        actor="reviewer",
        reason="approved for Layer 2",
        expected_version=0,
        idempotency_key="publish-1",
        organization_id="thesis-org",
    )

    assert receipt["manifest_version"] == 1
    assert receipt["handoff"]["eligible_assets"][0]["mime_type"] == "application/pdf"
    assert receipt["handoff"]["eligible_assets"][0]["provenance"]["content_read"] is False
    assert candidate.state == "PUBLISHED" and candidate.decision_version == 1
    assert prepared[0].candidate_id == candidate.candidate_id
    assert any(isinstance(item, SourceManifestRow) for item in session.added)
    assert any(isinstance(item, ReadReferenceRow) for item in session.added)
    assert any(isinstance(item, CommandReceiptRow) for item in session.added)
    assert any(isinstance(item, OutboxEventRow) for item in session.added)
    outbox = next(item for item in session.added if isinstance(item, OutboxEventRow))
    assert outbox.event_type == "layer1.source-manifest.published.v1"
    assert EventEnvelopeV1.model_validate(outbox.payload).payload.kind == "MANIFEST_PUBLISHED"
    assert any(isinstance(item, AuditEventRow) for item in session.added)


def test_publish_replays_matching_receipt_and_rejects_key_reuse() -> None:
    candidate_id = str(uuid4())
    request = {
        "candidate_id": candidate_id,
        "expected_version": 2,
        "reason": "release",
    }
    request_hash = hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest()
    existing = SimpleNamespace(request_hash=request_hash, result={"manifest_version": 3})

    replay = _facade(_Session(scalars=[existing])).publish(
        candidate_id,
        actor="reviewer",
        reason="release",
        expected_version=2,
        idempotency_key="publish-2",
    )
    assert replay == {"manifest_version": 3, "replayed": True}

    with pytest.raises(runtime.ManagementConflict, match="idempotency key payload differs"):
        _facade(_Session(scalars=[SimpleNamespace(request_hash="different")])).publish(
            candidate_id,
            actor="reviewer",
            reason="release",
            expected_version=2,
            idempotency_key="publish-2",
        )


def test_publication_event_renews_expired_reference_with_fresh_event_identity() -> None:
    examples = json.loads(
        (
            Path(__file__).resolve().parents[4]
            / "specs/l1-m03-validation-discovery/contracts/examples/event-envelope-v1.json"
        ).read_text(encoding="utf-8")
    )["events"]
    original_payload = next(
        item for item in examples if item["event_type"].endswith("manifest.published.v1")
    )
    original = EventEnvelopeV1.model_validate(original_payload)
    published = original.payload
    expired = SimpleNamespace(
        binding={"canonical_reference": published.read_reference.model_dump(mode="json")},
        expires_at=datetime.now(UTC) - timedelta(minutes=1),
        status="ACTIVE",
        aggregate_version=published.read_reference.aggregate_version,
        terminal_reason=None,
    )
    source = SimpleNamespace(
        organization_id=original.organization_id,
        lifecycle="ACTIVE",
    )
    session = _Session(
        scalars=[SimpleNamespace(payload=original_payload), expired],
        gets={(SourceRow, published.manifest.source_id): source},
    )

    replay = EventEnvelopeV1.model_validate_json(
        _facade(session).publication_event(str(original.aggregate_id), original.organization_id)
    )

    assert replay.event_id != original.event_id
    assert replay.causation_id == original.event_id
    assert replay.payload.manifest == published.manifest
    assert replay.payload.published_assets == published.published_assets
    assert replay.payload.read_reference.reference_id != published.read_reference.reference_id
    assert replay.payload.read_reference.status == "ACTIVE"
    assert replay.payload.read_reference.expires_at > datetime.now(UTC)
    assert expired.status == "EXPIRED" and expired.terminal_reason == "EXPIRED"
    renewed = next(item for item in session.added if isinstance(item, ReadReferenceRow))
    assert renewed.reference_id == replay.payload.read_reference.reference_id


def test_publish_replacement_revokes_active_reference_before_new_insert(
    monkeypatch: Any,
) -> None:
    candidate = _candidate()
    discovery = SimpleNamespace(
        state="SUCCEEDED",
        run_id=candidate.discovery_run_id,
        validation_run_id=uuid4(),
        config_hash="b" * 64,
        policy_version="google-drive-mime-v1",
        adapter_snapshot={
            "key": "google-drive-metadata",
            "version": "1.0.0",
            "checksum": "c" * 64,
        },
    )
    source = SimpleNamespace(
        source_id=candidate.source_id,
        organization_id="thesis-org",
        lifecycle="ACTIVE",
    )
    config = SimpleNamespace(
        config_version_id=candidate.config_version_id,
        source_id=candidate.source_id,
        credential_ref_id=uuid4(),
    )
    current = SimpleNamespace(manifest_version=1, status="CURRENT", superseded_at=None)
    active_reference = SimpleNamespace(status="ACTIVE", aggregate_version=1, terminal_reason=None)
    session = _Session(
        scalars=[None, candidate, current, active_reference],
        executes=[[], []],
        gets={
            (DiscoveryRunRow, candidate.discovery_run_id): discovery,
            (SourceRow, candidate.source_id): source,
            (ConfigVersionRow, candidate.config_version_id): config,
        },
    )
    monkeypatch.setattr(
        runtime,
        "SqlM03SourcePublicationParticipant",
        lambda: SimpleNamespace(prepare=lambda _fact, _session: None),
    )

    receipt = _facade(session).publish(
        str(candidate.candidate_id),
        actor="reviewer",
        reason="publish replacement",
        expected_version=1,
        idempotency_key="publish-replacement",
        organization_id="thesis-org",
    )

    assert receipt["manifest_version"] == 2
    assert current.status == "SUPERSEDED"
    assert active_reference.status == "REVOKED"
    assert active_reference.aggregate_version == 2
    assert active_reference.terminal_reason == "REPLACED"
    assert session.flush_count == 1


def test_review_asset_resolves_needs_review_and_records_audit() -> None:
    candidate = _candidate(state="READY", eligibility="NEEDS_REVIEW")
    session = _Session(scalars=[candidate, 0], executes=[[]])

    projection = _facade(session).review_asset(
        str(candidate.candidate_id),
        _asset_id(candidate),
        decision="ELIGIBLE",
        actor="reviewer",
        reason="verified MIME from provider metadata",
        expected_version=0,
        organization_id="thesis-org",
    )

    assert projection["assets"][0]["eligibility_state"] == "ELIGIBLE"
    assert projection["assets"][0]["review"]["actor"] == "reviewer"
    assert "APPROVE" in projection["allowed_actions"]
    assert candidate.decision_version == 1
    assert any(isinstance(item, AuditEventRow) for item in session.added)


def test_candidate_decision_enforces_review_gate_then_approves() -> None:
    blocked = _candidate(state="READY", eligibility="NEEDS_REVIEW")
    with pytest.raises(runtime.ManagementConflict, match="all reviews must be resolved"):
        _facade(_Session(scalars=[blocked], executes=[[]])).decide_candidate(
            str(blocked.candidate_id),
            action="APPROVE",
            actor="reviewer",
            reason="approve",
            expected_version=0,
        )

    candidate = _candidate(state="READY")
    session = _Session(
        scalars=[candidate, 0],
        executes=[[], []],
        gets={(SourceRow, candidate.source_id): SimpleNamespace(business_owner_id="data-owner")},
    )
    projection = _facade(session).decide_candidate(
        str(candidate.candidate_id),
        action="APPROVE",
        actor="reviewer",
        reason="all assets checked",
        expected_version=0,
    )
    assert projection["state"] == "APPROVED"
    assert projection["allowed_actions"] == ["PUBLISH"]


def test_request_changes_uses_persistable_terminal_state() -> None:
    candidate = _candidate(state="READY")
    session = _Session(scalars=[candidate, 0], executes=[[], []])

    projection = _facade(session).decide_candidate(
        str(candidate.candidate_id),
        action="REQUEST_CHANGES",
        actor="reviewer",
        reason="scope must be narrowed",
        expected_version=0,
    )

    assert projection["state"] == "NEEDS_CHANGES"
    assert len(projection["state"]) <= 16
    assert projection["allowed_actions"] == []


def test_read_models_return_runs_assets_candidates_manifests_and_audit() -> None:
    now = datetime.now(UTC)
    candidate = _candidate()
    validation = SimpleNamespace(
        run_id=uuid4(),
        source_id=candidate.source_id,
        state="SUCCEEDED",
        terminal_code=None,
        queued_at=now - timedelta(minutes=2),
        completed_at=now - timedelta(minutes=1),
    )
    discovery = SimpleNamespace(
        run_id=candidate.discovery_run_id,
        source_id=candidate.source_id,
        state="PARTIAL",
        terminal_code="PAGE_LIMIT",
        queued_at=now,
        completed_at=now,
    )
    manifest = SimpleNamespace(
        manifest_id=uuid4(),
        manifest_version=1,
        source_id=candidate.source_id,
        config_version_id=candidate.config_version_id,
        candidate_id=candidate.candidate_id,
        fingerprint="d" * 64,
        status="CURRENT",
        published_at=now,
        content={"assets": [_asset()]},
    )
    reference = SimpleNamespace(status="ACTIVE")
    audit = SimpleNamespace(
        event_id=uuid4(),
        metadata_json={"actor": "reviewer", "reason": "verified"},
        action="CANDIDATE_APPROVED",
        source_id=candidate.source_id,
        occurred_at=now,
        correlation_id=uuid4(),
        result="COMMITTED",
    )

    runs, _ = _facade(_Session(executes=[[validation], [discovery]])).list_runs("thesis-org")
    assert [item["kind"] for item in runs] == ["discover", "validate"]
    assert runs[0]["allowed_actions"] == ["RETRY"]

    assets, _ = _facade(_Session(executes=[[candidate], []])).list_assets("thesis-org")
    assert assets[0]["asset_id"] == _asset_id(candidate)
    assert assets[0]["hierarchy"][0]["kind"] == "DRIVE"

    candidate_session = _Session(
        executes=[[candidate], []],
        scalars=[0],
        gets={(SourceRow, candidate.source_id): SimpleNamespace(business_owner_id="data-owner")},
    )
    candidates, _ = _facade(candidate_session).list_candidates("thesis-org")
    assert candidates[0]["publication_gate"] == "READY_FOR_PUBLICATION"
    assert candidates[0]["publication_blockers"] == []

    blocked_session = _Session(executes=[[candidate], []], scalars=[0])
    blocked, _ = _facade(blocked_session).list_candidates("thesis-org")
    assert blocked[0]["publication_gate"] == "BUSINESS_OWNER_REQUIRED"
    assert blocked[0]["publication_blockers"] == ["BUSINESS_OWNER_REQUIRED"]
    assert "PUBLISH" not in blocked[0]["allowed_actions"]

    manifest_session = _Session(executes=[[manifest]], scalars=[reference])
    manifests, _ = _facade(manifest_session).manifests(str(candidate.source_id), "thesis-org")
    assert manifests[0]["handoff_state"] == "ACTIVE"

    # L1-M03 rows first, then L1-M01 source-registry rows (none here); merged newest first.
    audits, cursor = _facade(_Session(executes=[[audit], []])).list_audit("thesis-org")
    assert audits[0]["actor"] == "reviewer"
    assert audits[0]["reason"] == "verified"
    assert audits[0]["layer"] == "L1"
    assert audits[0]["module"] == "L1-M03"
    assert cursor is None
    # A malformed correlation filter can never match a UUID column: empty, no query.
    assert _facade(_Session()).list_audit("thesis-org", correlation_id="not-a-uuid") == ([], None)


def test_handoff_requires_active_unexpired_reference() -> None:
    now = datetime.now(UTC)
    candidate = _candidate(state="PUBLISHED")
    candidate_items = json.loads(candidate.structure["inline"])
    candidate_items.append(
        {
            **candidate_items[0],
            "identity": "gdrive://drive-1/file-out-of-scope",
            "eligibility_state": "OUT_OF_SCOPE",
        }
    )
    candidate.structure["inline"] = json.dumps(candidate_items)
    published_asset = runtime.Layer1ManagementFacade._candidate_assets(candidate)[0]
    manifest = SimpleNamespace(
        manifest_id=uuid4(),
        manifest_version=1,
        source_id=candidate.source_id,
        config_version_id=candidate.config_version_id,
        candidate_id=candidate.candidate_id,
        fingerprint="e" * 64,
        published_at=now,
        content={"assets": [published_asset]},
        organization_id="thesis-org",
    )
    reference = SimpleNamespace(
        reference_id=uuid4(), status="ACTIVE", expires_at=now + timedelta(hours=1)
    )
    source = SimpleNamespace(lifecycle="ACTIVE")
    session = _Session(
        scalars=[reference],
        gets={
            (SourceManifestRow, manifest.manifest_id): manifest,
            (SourceRow, candidate.source_id): source,
            (ManifestCandidateRow, candidate.candidate_id): candidate,
        },
    )
    handoff = _facade(session).handoff(str(manifest.manifest_id), "thesis-org")
    assert handoff["read_reference"]["revocation_state"] == "ACTIVE"
    assert len(handoff["eligible_assets"]) == 1
    assert handoff["eligible_assets"][0]["eligibility"] == "ELIGIBLE"

    expired = SimpleNamespace(
        reference_id=uuid4(), status="ACTIVE", expires_at=now - timedelta(seconds=1)
    )
    expired_session = _Session(
        scalars=[expired],
        gets={
            (SourceManifestRow, manifest.manifest_id): manifest,
            (SourceRow, candidate.source_id): source,
        },
    )
    with pytest.raises(runtime.ManagementConflict, match="no longer valid"):
        _facade(expired_session).handoff(str(manifest.manifest_id), "thesis-org")
