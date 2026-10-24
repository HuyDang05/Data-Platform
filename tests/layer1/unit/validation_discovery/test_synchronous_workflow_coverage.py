from __future__ import annotations

from collections import deque
from contextlib import nullcontext
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest

from data_platform.layer1.validation_discovery.contracts.v1 import OperationalSourceConfigV1
from data_platform.layer1.validation_discovery.contracts.v1.discovery import BoundCursorV1
from data_platform.layer1.validation_discovery.infrastructure.db.models import (
    DiscoveryCheckpointRow,
    DiscoveryRunRow,
    ManifestCandidateRow,
    ReadReferenceRow,
    ValidationRunRow,
)
from data_platform.layer1.validation_discovery.infrastructure.synchronous_workflow import (
    M03WorkflowError,
    SynchronousPostgreSQLWorkflow,
    _budget,
    _decode_cursor,
    _encode_cursor,
    _failed_step_order,
    _health,
    _manifest_content,
    _manifest_items,
    _operation,
    _public_pin,
    _reference_binding,
    _reference_projection,
    _snapshot,
    _step_projection,
)


def _config() -> OperationalSourceConfigV1:
    return OperationalSourceConfigV1(
        organization_id="org-one",
        source_id=uuid4(),
        config_version_id=uuid4(),
        config_version_no=3,
        config_hash="a" * 64,
        source_type="POSTGRESQL",
        source_lifecycle="ACTIVE",
        endpoint={
            "host": "db.example",
            "port": 5432,
            "database": "warehouse",
            "tls_mode": "REQUIRE",
        },
        scope={"include_schemas": ["public", "analytics"]},
        credential_ref_id=uuid4(),
        tls_profile_ref="tls-profile",
        adapter_pin={"key": "postgresql", "version": "1.0.0", "checksum": "b" * 64},
        upstream_revision=7,
    )


class _Session:
    def __init__(self) -> None:
        self.get_values: dict[type[Any], Any] = {}
        self.scalar_values: deque[Any] = deque()
        self.scalars_values: deque[list[Any]] = deque()
        self.added: list[Any] = []

    def get(self, model: type[Any], key: UUID, **_: Any) -> Any:
        del key
        return self.get_values.get(model)

    def scalar(self, _: Any) -> Any:
        return self.scalar_values.popleft() if self.scalar_values else None

    def scalars(self, _: Any) -> Any:
        return iter(self.scalars_values.popleft() if self.scalars_values else [])

    def add(self, value: Any) -> None:
        self.added.append(value)
        self.get_values[type(value)] = value


class _Sessions:
    def __init__(self, session: _Session) -> None:
        self.session = session

    def __call__(self) -> Any:
        return nullcontext(self.session)

    def begin(self) -> Any:
        return nullcontext(self.session)


class _Sources:
    def __init__(self, config: OperationalSourceConfigV1 | None) -> None:
        self.config = config

    def operational_config(
        self, source_id: UUID, config_version_id: UUID
    ) -> OperationalSourceConfigV1:
        if self.config is None:
            raise LookupError("missing")
        assert (source_id, config_version_id) == (
            self.config.source_id,
            self.config.config_version_id,
        )
        return self.config


def _workflow(
    session: _Session, config: OperationalSourceConfigV1 | None = None
) -> SynchronousPostgreSQLWorkflow:
    return SynchronousPostgreSQLWorkflow(
        session_factory=_Sessions(session),  # type: ignore[arg-type]
        sources=_Sources(config),  # type: ignore[arg-type]
        publisher=SimpleNamespace(),
        connector=SimpleNamespace(),
    )


def test_synchronous_contract_helpers_are_deterministic_and_secret_free() -> None:
    config = _config()
    request_id = uuid4()
    snapshot = _snapshot(config, request_id)
    assert _public_pin(snapshot) == config.adapter_pin
    assert snapshot["request_id"] == snapshot["correlation_id"] == str(request_id)
    assert _budget()["max_attempts"] == 1

    validation = _operation(config, request_id, "VALIDATE_CONNECTION")
    cursor_value = BoundCursorV1(
        cursor_kind="postgresql",
        opaque_value="next",
        binding_checksum="f" * 64,
    )
    discovery = _operation(
        config, request_id, "DISCOVER_STRUCTURE", cursor=cursor_value, sequence=2
    )
    assert validation.discovery_run_id is None
    assert discovery.discovery_run_id == request_id and discovery.page_sequence == 2
    assert discovery.endpoint.host == "db.example"
    assert tuple(discovery.include_schemas) == ("public", "analytics")

    assert [
        _failed_step_order(value)
        for value in (None, "CONFIG", "DNS", "TLS", "AUTHENTICATION", "AUTHORIZATION", "OTHER")
    ] == [7, 2, 3, 4, 5, 6, 7]
    assert [
        _health(value)
        for value in (
            None,
            "CONFIG",
            "DNS",
            "TLS",
            "AUTHENTICATION",
            "AUTHORIZATION",
            "RATE_LIMIT",
            "OTHER",
        )
    ] == [
        "HEALTHY",
        "MISCONFIGURED",
        "UNREACHABLE",
        "TLS_FAILED",
        "AUTH_FAILED",
        "PERMISSION_DENIED",
        "RATE_LIMITED",
        "DEGRADED",
    ]

    now = datetime(2026, 10, 24, tzinfo=UTC)
    step = SimpleNamespace(
        step_name="DNS",
        step_order=3,
        status="PASSED",
        attempt=1,
        evidence={"normalized": True},
        truncated=False,
        evidence_size=20,
        error_code=None,
    )
    assert _step_projection(step, now, now)["completed_at"] == now.isoformat()
    assert _step_projection(step, now, None)["completed_at"] is None

    candidate = SimpleNamespace(
        candidate_id=uuid4(),
        discovery_run_id=uuid4(),
        structure={"items": [{"identity": "public.orders"}]},
        fingerprint="c" * 64,
        change_type="INITIAL",
    )
    manifest_id = uuid4()
    content = _manifest_content(config, candidate, manifest_id, 1, uuid4(), now)
    assert _manifest_items(content) == [{"identity": "public.orders"}]
    assert "credential_ref_id" not in content
    binding = _reference_binding(config, manifest_id, 1, uuid4(), now)
    assert binding["credential_ref_id"] == str(config.credential_ref_id)
    assert binding["expires_at"] == (now + timedelta(hours=24)).isoformat()

    cursor = _encode_cursor(42)
    assert _decode_cursor(cursor) == 42
    with pytest.raises(M03WorkflowError, match="cursor is invalid"):
        _decode_cursor("not-a-number")


def test_synchronous_read_projections_and_terminal_controls() -> None:
    now = datetime(2026, 10, 24, tzinfo=UTC)
    config = _config()
    run_id = uuid4()
    validation = SimpleNamespace(
        run_id=run_id,
        organization_id=config.organization_id,
        source_id=config.source_id,
        config_version_id=config.config_version_id,
        config_hash=config.config_hash,
        adapter_snapshot={
            **config.adapter_pin,
            "request_id": str(run_id),
            "correlation_id": str(run_id),
        },
        policy_version="postgresql-operational-v1",
        state="SUCCEEDED",
        terminal_code=None,
        queued_at=now,
        completed_at=now,
    )
    step = SimpleNamespace(
        step_name="CONNECT",
        step_order=3,
        status="PASSED",
        attempt=1,
        evidence={},
        truncated=False,
        evidence_size=2,
        error_code=None,
    )
    health = SimpleNamespace(status="HEALTHY")
    session = _Session()
    session.get_values[ValidationRunRow] = validation
    session.scalars_values.append([step])
    session.scalar_values.append(health)
    workflow = _workflow(session, config)
    result = workflow.get_validation(run_id)
    assert result["status"] == "SUCCEEDED" and result["observed_health"] == "HEALTHY"

    validation.state = "RUNNING"
    assert workflow.cancel_validation(run_id, "cancel-key")["status"] == "CANCELLED"
    session.get_values[ValidationRunRow] = None
    with pytest.raises(M03WorkflowError, match="validation run was not found"):
        workflow.cancel_validation(run_id, "cancel-key")

    discovery = SimpleNamespace(
        run_id=run_id,
        organization_id=config.organization_id,
        source_id=config.source_id,
        config_version_id=config.config_version_id,
        validation_run_id=uuid4(),
        config_hash=config.config_hash,
        adapter_snapshot=validation.adapter_snapshot,
        policy_version="postgresql-operational-v1",
        state="SUCCEEDED",
        attempt=1,
        terminal_code=None,
        queued_at=now,
        completed_at=now,
    )
    checkpoint = SimpleNamespace(
        coverage={"completed_scopes": ["public"], "warning_codes": []},
        accepted_pages=2,
        accepted_items=4,
    )
    candidate = SimpleNamespace(candidate_id=uuid4(), change_type="INITIAL", fingerprint="d" * 64)
    session = _Session()
    session.get_values.update({DiscoveryRunRow: discovery, DiscoveryCheckpointRow: checkpoint})
    session.scalar_values.append(candidate)
    workflow = _workflow(session, config)
    result = workflow.get_discovery(run_id)
    assert result["coverage"]["accepted_pages"] == 2 and result["candidate_id"] == str(
        candidate.candidate_id
    )
    discovery.state = "RUNNING"
    assert workflow.cancel_discovery(run_id, "cancel-key")["status"] == "CANCELLED"
    with pytest.raises(M03WorkflowError, match="does not create resumable"):
        workflow.resume_discovery(run_id, "resume-key")


def test_synchronous_manifest_health_candidate_and_reference_queries() -> None:
    now = datetime.now(UTC)
    config = _config()
    source_id = config.source_id
    candidate_id = uuid4()
    candidate = SimpleNamespace(
        candidate_id=candidate_id,
        structure={"items": [{"identity": "public.orders"}]},
        change_type="NON_BREAKING",
        state="READY",
    )
    current = SimpleNamespace(
        content={"manifest_version": 3, "config_version_no": 3}, manifest_version=3
    )
    old = SimpleNamespace(content={"manifest_version": 2}, manifest_version=2)
    health = SimpleNamespace(
        organization_id=config.organization_id,
        source_id=source_id,
        config_version_id=config.config_version_id,
        validation_run_id=uuid4(),
        status="HEALTHY",
        upstream_revision=7,
        observed_at=now,
        safe_detail={"reason_code": None, "warning_codes": []},
    )
    validation = SimpleNamespace(state="SUCCEEDED")
    discovery = SimpleNamespace(state="SUCCEEDED")
    session = _Session()
    workflow = _workflow(session, config)

    session.scalar_values.append(current)
    assert workflow.current_manifest(source_id)["manifest_version"] == 3
    session.scalars_values.append([current, old])
    page = workflow.manifest_history(source_id, None, 1)
    assert len(page["items"]) == 1 and _decode_cursor(page["next_cursor"]) == 3
    session.scalar_values.append(health)
    assert workflow.observed_health(source_id)["status"] == "HEALTHY"
    session.scalar_values.extend([validation, discovery, candidate, current])
    status = workflow.latest_source_status(source_id)
    assert status["can_publish"] is True and status["classification"] == "NON_BREAKING"
    session.get_values[ManifestCandidateRow] = candidate
    assert workflow.candidate_structure(candidate_id) == [{"identity": "public.orders"}]

    reference = SimpleNamespace(
        binding={"capabilities": ["DISCOVER_STRUCTURE", "READ_METADATA"]},
        aggregate_version=1,
        status="ACTIVE",
        expires_at=now + timedelta(hours=1),
        issued_at=now,
        terminal_reason=None,
        organization_id=config.organization_id,
        source_id=source_id,
        config_version_id=config.config_version_id,
        manifest_id=uuid4(),
    )
    session.get_values[ReadReferenceRow] = reference
    assert (
        workflow.resolve_reference(reference.manifest_id, ("READ_METADATA",), "layer2-ingestion")[
            "status"
        ]
        == "ACTIVE"
    )
    with pytest.raises(M03WorkflowError, match="not allowed"):
        workflow.resolve_reference(reference.manifest_id, ("READ_CONTENT",), "layer2-ingestion")
    with pytest.raises(M03WorkflowError, match="not found"):
        workflow.resolve_reference(reference.manifest_id, (), "wrong-audience")
    renewed = workflow.renew_reference(reference.manifest_id, "renew-key")
    assert renewed["status"] == "ACTIVE" and session.added
    assert reference.status == "REVOKED"


def test_synchronous_error_paths_and_internal_receipts() -> None:
    session = _Session()
    workflow = _workflow(session, None)
    with pytest.raises(M03WorkflowError, match="source configuration was not found"):
        workflow._config(uuid4(), uuid4())
    assert workflow._receipt("org", "KIND", "key") is None
    workflow._add_receipt(session, "org", "KIND", "key", {"ok": True}, datetime.now(UTC))
    assert session.added[-1].result == {"ok": True}

    for model, call, message in (
        (
            ValidationRunRow,
            lambda: workflow.get_validation(uuid4()),
            "validation run was not found",
        ),
        (DiscoveryRunRow, lambda: workflow.get_discovery(uuid4()), "discovery run was not found"),
        (
            ManifestCandidateRow,
            lambda: workflow.candidate_structure(uuid4()),
            "manifest candidate was not found",
        ),
        (
            ReadReferenceRow,
            lambda: workflow.reference_status(uuid4()),
            "connector read reference was not found",
        ),
    ):
        session.get_values[model] = None
        with pytest.raises(M03WorkflowError, match=message):
            call()
    session.scalar_values.extend([None, None])
    with pytest.raises(M03WorkflowError, match="current manifest was not found"):
        workflow.current_manifest(uuid4())
    with pytest.raises(M03WorkflowError, match="observed health was not found"):
        workflow.observed_health(uuid4())


def test_reference_projection_marks_revocation_metadata() -> None:
    now = datetime.now(UTC)
    row = SimpleNamespace(
        binding={"capabilities": []},
        aggregate_version=4,
        status="REVOKED",
        expires_at=now,
        issued_at=now,
        terminal_reason="REPLACED",
    )
    projection = _reference_projection(row)
    assert projection["status"] == "REVOKED"
    assert projection["revoke_reason"] == "REPLACED"


def test_synchronous_validation_discovery_and_publication_golden_path() -> None:
    config = _config()
    session = _Session()

    class Item:
        def model_dump(self, **_: Any) -> dict[str, Any]:
            return {
                "kind": "RELATION",
                "identity": "public.orders",
                "parent_identity": "public",
                "ordinal": 0,
                "attributes": {"schema": "public", "table": "orders"},
            }

    class Coverage:
        completed_scopes = ("public",)
        warning_codes: tuple[str, ...] = ()

        def model_dump(self, **_: Any) -> dict[str, Any]:
            return {
                "completed_scopes": ["public"],
                "unresolved_scopes": [],
                "warning_codes": [],
            }

    page = SimpleNamespace(
        items=(Item(),),
        page_byte_size=100,
        coverage_delta=Coverage(),
        page_id="page-1",
        page_sequence=1,
        page_fingerprint="e" * 64,
        is_last_page=True,
        next_cursor=None,
    )

    class Connector:
        def __init__(self) -> None:
            self.closed: list[str] = []

        def validate(self, operation: Any) -> Any:
            assert operation.operation == "VALIDATE_CONNECTION"
            return SimpleNamespace(
                outcome=SimpleNamespace(value="SUCCEEDED"),
                facts=(SimpleNamespace(name="server_version"),),
                error=None,
            )

        def discover(self, operation: Any) -> Any:
            assert operation.operation == "DISCOVER_STRUCTURE"
            return page

        def close(self, operation_id: str) -> None:
            self.closed.append(operation_id)

    class Publisher:
        def __init__(self) -> None:
            self.prepared: list[Any] = []

        def prepare(self, fact: Any, transaction: Any) -> None:
            self.prepared.append((fact, transaction))

    connector = Connector()
    publisher = Publisher()
    workflow = SynchronousPostgreSQLWorkflow(
        session_factory=_Sessions(session),  # type: ignore[arg-type]
        sources=_Sources(config),  # type: ignore[arg-type]
        publisher=publisher,  # type: ignore[arg-type]
        connector=connector,  # type: ignore[arg-type]
    )

    session.scalar_values.extend([None, None])
    validation_id = workflow.request_validation(
        config.source_id, config.config_version_id, "validation-key"
    )
    validation = session.get_values[ValidationRunRow]
    assert validation.run_id == validation_id and validation.state == "SUCCEEDED"
    assert (
        len([item for item in session.added if type(item).__name__ == "ValidationStepResultRow"])
        == 7
    )

    session.scalar_values.extend([None, validation, None])
    discovery_id = workflow.request_discovery(
        config.source_id, config.config_version_id, "discovery-key"
    )
    discovery = session.get_values[DiscoveryRunRow]
    candidate = session.get_values[ManifestCandidateRow]
    assert discovery.run_id == discovery_id and discovery.state == "SUCCEEDED"
    assert candidate.structure["items"][0]["identity"] == "public.orders"

    session.scalar_values.extend([None, None, None, 0])
    receipt = workflow.publish_candidate(
        candidate.candidate_id,
        config.config_version_id,
        acknowledge_breaking_change=False,
        idempotency_key="publish-key",
    )
    assert receipt["manifest_id"] and receipt["reference_id"]
    assert publisher.prepared and candidate.state == "PUBLISHED"
    assert connector.closed == [str(validation_id), str(discovery_id)]
