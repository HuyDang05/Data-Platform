"""Repository adapter behavior at the SQLAlchemy session boundary."""

from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from data_platform.layer1_integration.m01_source_registry.application.models import (
    ArchiveConfirmationRecord,
    CommandReceipt,
    CommandResult,
)
from data_platform.layer1_integration.m01_source_registry.domain.enums import ObservedHealth
from data_platform.layer1_integration.m01_source_registry.domain.events import (
    AuditFact,
    HealthProjection,
    OutboxFact,
    RevokeOutcomeProjection,
)
from data_platform.layer1_integration.m01_source_registry.infrastructure.db.archive_confirmations import (
    SqlArchiveConfirmationStore,
)
from data_platform.layer1_integration.m01_source_registry.infrastructure.db.audit_repository import (
    SqlAuditStore,
)
from data_platform.layer1_integration.m01_source_registry.infrastructure.db.command_receipts import (
    SqlCommandReceiptStore,
)
from data_platform.layer1_integration.m01_source_registry.infrastructure.db.external_projections import (
    SqlExternalProjectionStore,
)
from data_platform.layer1_integration.m01_source_registry.infrastructure.db.outbox_repository import (
    SqlOutboxStore,
)
from tests.layer1_integration.m01_source_registry.unit.helpers import NOW, uuid7

pytestmark = pytest.mark.integration


def test_receipt_store_maps_add_hit_and_miss() -> None:
    session = MagicMock()
    store = SqlCommandReceiptStore(session)
    receipt = CommandReceipt(
        "acme-data",
        "REGISTER_SOURCE",
        "key-1",
        "a" * 64,
        CommandResult(201, {"source_id": "safe"}, '"etag"', "/api/v1/sources/id"),
        NOW,
        NOW + timedelta(hours=24),
    )
    store.add(receipt)
    assert session.add.call_args.args[0].response_status == 201

    session.execute.return_value.scalar_one_or_none.return_value = None
    assert store.get("acme-data", "REGISTER_SOURCE", "missing") is None
    row = session.add.call_args.args[0]
    session.execute.return_value.scalar_one_or_none.return_value = row
    restored = store.get("acme-data", "REGISTER_SOURCE", "key-1")
    assert restored is not None
    assert restored.result == receipt.result


def test_confirmation_store_adds_and_atomically_consumes_once() -> None:
    session = MagicMock()
    store = SqlArchiveConfirmationStore(session)
    record = ArchiveConfirmationRecord(
        uuid7(10), "acme-data", uuid7(11), "b" * 64, NOW + timedelta(minutes=15), "admin"
    )
    store.add(record)
    row = session.add.call_args.args[0]
    session.execute.return_value.scalar_one_or_none.return_value = row

    consumed = store.consume("acme-data", record.source_id, record.token_digest, "admin")
    assert consumed is not None
    assert consumed.consumed_by == "admin"

    session.execute.return_value.scalar_one_or_none.return_value = None
    assert store.consume("acme-data", record.source_id, record.token_digest, "admin") is None


def test_projection_store_is_idempotent_and_does_not_change_source_lifecycle() -> None:
    session = MagicMock()
    store = SqlExternalProjectionStore(session)
    health = HealthProjection(uuid7(20), "acme-data", ObservedHealth.HEALTHY, "002", NOW, NOW)
    session.get.return_value = None
    store.upsert_health(health)
    created = session.add.call_args.args[0]
    assert created.observed_health == "HEALTHY"

    existing = SimpleNamespace(
        upstream_revision="001",
        observed_health="UNKNOWN",
        observed_at=NOW,
        received_at=NOW,
        revoke_occurred_at=None,
    )
    session.get.return_value = existing
    store.upsert_health(health)
    assert existing.upstream_revision == "002"

    outcome = RevokeOutcomeProjection(
        uuid7(21), uuid7(22), health.source_id, "REVOKED", uuid7(23), NOW
    )
    store.upsert_revoke_outcome(outcome)
    assert existing.revoke_status == "REVOKED"
    assert existing.revoke_intent_id == outcome.intent_id


def test_audit_and_outbox_rows_are_sanitized_state_records() -> None:
    session = MagicMock()
    audit = AuditFact(
        uuid7(30),
        "acme-data",
        uuid7(31),
        "admin",
        "UPDATE_SOURCE",
        "COMMITTED",
        "a" * 64,
        "b" * 64,
        "approved",
        uuid7(32),
        uuid7(33),
        NOW,
        {"safe": "yes"},
    )
    SqlAuditStore(session).append(audit)
    assert session.add.call_args.args[0].safe_metadata == {"safe": "yes"}

    outbox = SqlOutboxStore(session)
    fact = OutboxFact(
        uuid7(34),
        "acme-data",
        uuid7(31),
        None,
        "SOURCE_UPDATED",
        {"safe": "yes"},
        uuid7(32),
        uuid7(33),
        None,
        NOW,
    )
    outbox.append(fact)
    assert session.add.call_args.args[0].delivery_state == "PENDING"

    row = SimpleNamespace(delivery_state="LEASED", leased_until=NOW, next_attempt_at=NOW)
    session.get.return_value = row
    outbox.acknowledge(fact.event_id)
    assert row.delivery_state == "PUBLISHED"
    outbox.release(fact.event_id, NOW + timedelta(seconds=30))
    assert row.delivery_state == "RETRY"
