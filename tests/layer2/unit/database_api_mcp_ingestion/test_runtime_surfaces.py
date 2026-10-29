from typing import Any, cast
from uuid import UUID, uuid4

import pytest

from data_platform.layer2.database_api_mcp_ingestion.application.authorization import (
    require_organization,
)
from data_platform.layer2.database_api_mcp_ingestion.application.status import status_state
from data_platform.layer2.database_api_mcp_ingestion.domain.errors import IngestionError
from data_platform.layer2.database_api_mcp_ingestion.infrastructure.recovery import (
    OrphanCleanupScanner,
    RecoveryScanner,
)
from data_platform.layer2.database_api_mcp_ingestion.public.v1 import registry
from data_platform.layer2.database_api_mcp_ingestion.workers import (
    DatabaseApiMcpIngestionTasks,
    database_api_mcp_ingestion_registration,
)


class _Composition:
    def __init__(self) -> None:
        self.calls: list[tuple[object, ...]] = []

    def consume_step(self, command: object) -> str:
        self.calls.append(("consume", command))
        return "consumed"

    def ingest_next_batch(self, organization_id: str, session_id: UUID) -> str:
        self.calls.append(("ingest", organization_id, session_id))
        return "ingested"

    def recover_ingestion(self, organization_id: str, session_id: UUID) -> str:
        self.calls.append(("recover", organization_id, session_id))
        return "recovered"


def test_safe_status_and_organization_helpers_are_closed() -> None:
    require_organization("acme", "acme")
    with pytest.raises(IngestionError, match="L2-M02-NOT-FOUND"):
        require_organization("acme", "other")
    assert status_state(IngestionError("x", "RETRYABLE")) == "RETRYABLE_FAILED"
    assert status_state(IngestionError("x", "NON_RETRYABLE")) == "NON_RETRYABLE_FAILED"
    assert status_state(IngestionError("x", "QUARANTINED")) == "QUARANTINED"
    assert status_state(IngestionError("x", "REFERENCE_INACTIVE")) == "REFERENCE_REVOKED"


def test_registration_and_algorithm_registry_are_explicit() -> None:
    assert not database_api_mcp_ingestion_registration(
        contract_bridge_passed=True, runtime_enabled=True, checkpoint_approved=False
    ).enabled
    enabled = database_api_mcp_ingestion_registration(
        contract_bridge_passed=True, runtime_enabled=True, checkpoint_approved=True
    )
    assert enabled.enabled and enabled.queue == "layer2.m02.nosql-ingestion.v1"
    assert registry.HARD_MAX_RECORDS == 1000
    assert "DOCUMENT" in registry.SUPPORTED_BSON_TAGS
    assert "L2-M02-REFERENCE-INACTIVE" in registry.REASON_CODES


def test_recovery_and_cleanup_scanners_are_bounded() -> None:
    recovered: list[tuple[str, object]] = []
    sessions = (("acme", index) for index in range(4))
    assert (
        RecoveryScanner(lambda org, sid: recovered.append((org, sid))).run(sessions, limit=2) == 2
    )
    assert recovered == [("acme", 0), ("acme", 1)]

    removed: list[tuple[str, str]] = []
    cleanup = OrphanCleanupScanner(lambda org, key: not removed.append((org, key)))
    assert cleanup.run((("acme", "a"), ("acme", "b")), limit=1) == 1
    assert removed == [("acme", "a")]
    with pytest.raises(ValueError, match="claim limit"):
        RecoveryScanner(lambda _org, _sid: None).run((), limit=0)
    with pytest.raises(ValueError, match="claim limit"):
        cleanup.run((), limit=201)


def test_module_local_worker_entrypoints_delegate_without_global_mount() -> None:
    composition = _Composition()
    tasks = DatabaseApiMcpIngestionTasks(cast(Any, composition))
    session_id = uuid4()
    marker = cast(Any, object())
    assert tasks.consume_command(marker) == "consumed"
    assert tasks.ingest_next("acme", session_id) == "ingested"
    assert tasks.recover("acme", session_id) == "recovered"

    published: list[bytes] = []
    assert tasks.dispatch_outbox((b"a", b"b"), published.append, limit=1) == 1
    assert published == [b"a"]
    deleted: list[tuple[str, str]] = []
    assert (
        tasks.cleanup_orphans(
            (("acme", "orphan"),),
            lambda org, key: not deleted.append((org, key)),
        )
        == 1
    )
    assert deleted == [("acme", "orphan")]
