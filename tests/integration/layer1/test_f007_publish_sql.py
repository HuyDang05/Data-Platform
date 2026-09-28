"""Enqueue + fake catalog upsert for Fixture A tbl_24."""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from uuid import UUID, uuid4

import pytest

from data_platform.layer1.application.ports.operation_publisher import DispatchOutcome
from data_platform.layer1.application.use_cases.enqueue_publication import EnqueuePublication
from data_platform.layer1.application.use_cases.execute_publication import ExecutePublication
from data_platform.layer1.application.use_cases.get_publication import GetPublication
from data_platform.layer1.contracts.errors import ConflictError
from data_platform.layer1.contracts.v7.publication import CatalogPublicationTaskV7
from data_platform.layer1.domain.metadata import DataAsset, MetadataVersion
from data_platform.layer1.domain.processing_plan import ProcessingPlan
from data_platform.layer1.domain.publication import Publication, PublicationAttempt
from data_platform.layer1.domain.publication_outbox import PublicationOutboxEvent
from data_platform.layer1.domain.publication_states import OutboxState, PublicationStatus
from data_platform.layer1.infrastructure.catalog.fake import FakeCatalog
from data_platform.layer1.infrastructure.publication.file_policy import (
    FileCatalogMapping,
    FilePublicationPolicy,
)
from data_platform.layer1.workers.catalog_publish_task import CatalogPublishTaskHandler
from data_platform.layer1.workers.operation_task import Layer1OperationTaskHandler
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.test_f005_rule_only import NOW, TENANT, _asset, _version

CORRELATION = UUID("33333333-3333-4333-8333-333333333333")


def _outbox_event(item: Mapping[str, object]) -> PublicationOutboxEvent:
    return PublicationOutboxEvent(
        event_id=UUID(str(item["event_id"])),
        event_type=str(item["event_type"]),
        tenant_id=str(item["tenant_id"]),
        publication_id=UUID(str(item["publication_id"])),
        payload=dict(item["payload"]),  # type: ignore[arg-type]
        correlation_id=UUID(str(item["correlation_id"])),
        occurred_at=item["occurred_at"],  # type: ignore[arg-type]
        state=OutboxState(str(item["state"])),
        schema_version=str(item["schema_version"]),
    )


@dataclass
class _AllowPublishers:
    def can_publish(self, actor_id: str, tenant_id: str) -> bool:
        del actor_id, tenant_id
        return True

    def can_retry_failed(self, actor_id: str, tenant_id: str) -> bool:
        del actor_id, tenant_id
        return True


@dataclass
class _MemoryPublisher:
    messages: list[CatalogPublicationTaskV7] = field(default_factory=list)

    def publish(self, message: CatalogPublicationTaskV7) -> DispatchOutcome:
        self.messages.append(message)
        return DispatchOutcome(confirmed=True, attempts=1)


@dataclass
class _PubUnit:
    assets: dict[UUID, DataAsset]
    versions: dict[tuple[UUID, int], MetadataVersion]
    verified: list[Mapping[str, object]] = field(default_factory=list)
    publications: dict[UUID, Publication] = field(default_factory=dict)
    attempts: list[PublicationAttempt] = field(default_factory=list)
    projections: list[object] = field(default_factory=list)
    references: list[dict[str, object]] = field(default_factory=list)
    reports: list[dict[str, object]] = field(default_factory=list)
    plans: dict[UUID, ProcessingPlan] = field(default_factory=dict)
    outbox: list[dict[str, object]] = field(default_factory=list)

    def get_asset(self, tenant_id: str, asset_id: UUID) -> DataAsset | None:
        asset = self.assets.get(asset_id)
        if asset is None or asset.tenant_id != tenant_id:
            return None
        return asset

    def load_asset_version_number(
        self, tenant_id: str, asset_id: UUID, version_number: int
    ) -> MetadataVersion | None:
        del tenant_id
        return self.versions.get((asset_id, version_number))

    def list_verified_annotations(
        self, tenant_id: str, asset_id: UUID, asset_version: int
    ) -> Sequence[Mapping[str, object]]:
        del tenant_id, asset_id, asset_version
        return tuple(self.verified)

    def insert_pending_publication(self, publication: Publication) -> None:
        for existing in self.publications.values():
            if (
                existing.tenant_id == publication.tenant_id
                and existing.idempotency_key == publication.idempotency_key
            ):
                raise ConflictError("Publication already exists")
        self.publications[publication.id] = publication

    def get_publication(self, tenant_id: str, publication_id: UUID) -> Publication | None:
        publication = self.publications.get(publication_id)
        if publication is None or publication.tenant_id != tenant_id:
            return None
        return publication

    def find_publication_by_idempotency(
        self, tenant_id: str, idempotency_key: str
    ) -> Publication | None:
        for publication in self.publications.values():
            if (
                publication.tenant_id == tenant_id
                and publication.idempotency_key == idempotency_key
            ):
                return publication
        return None

    def persist_publication(self, publication: Publication) -> None:
        self.publications[publication.id] = publication

    def list_publications_for_asset(
        self,
        tenant_id: str,
        asset_id: UUID,
        asset_version: int | None = None,
    ) -> Sequence[Publication]:
        rows = [
            item
            for item in self.publications.values()
            if item.tenant_id == tenant_id and item.asset_id == asset_id
        ]
        if asset_version is not None:
            rows = [item for item in rows if item.asset_version == asset_version]
        return tuple(rows)

    def persist_catalog_projection(self, *, publication_id: UUID, projection: object) -> None:
        del publication_id
        self.projections.append(projection)

    def persist_catalog_reference(self, **payload: object) -> None:
        self.references.append(dict(payload))

    def get_catalog_reference_by_fqn(
        self, tenant_id: str, catalog_fqn: str
    ) -> Mapping[str, object] | None:
        for item in reversed(self.references):
            if item.get("tenant_id") == tenant_id and item.get("catalog_fqn") == catalog_fqn:
                return item
        return None

    def persist_reconciliation_report(self, **payload: object) -> None:
        self.reports.append(dict(payload))

    def append_publication_attempt(
        self, tenant_id: str, publication_id: UUID, attempt: PublicationAttempt
    ) -> None:
        del tenant_id, publication_id
        self.attempts.append(attempt)

    def persist_processing_plan(self, plan: ProcessingPlan, *, publication_id: UUID) -> None:
        del publication_id
        self.plans[plan.processing_plan_id] = plan

    def get_processing_plan(
        self, tenant_id: str, plan_id: UUID, version: int | None = None
    ) -> ProcessingPlan | None:
        plan = self.plans.get(plan_id)
        if plan is None or plan.tenant_id != tenant_id:
            return None
        if version is not None and plan.processing_plan_version != version:
            return None
        return plan

    def list_processing_plans_for_asset(
        self, tenant_id: str, asset_id: UUID
    ) -> Sequence[ProcessingPlan]:
        return tuple(
            item
            for item in self.plans.values()
            if item.tenant_id == tenant_id and item.asset_id == asset_id
        )

    def append_publication_outbox(
        self,
        *,
        event_type: str,
        tenant_id: str,
        publication_id: UUID,
        payload: Mapping[str, object],
        correlation_id: UUID,
        occurred_at: object,
    ) -> None:
        body = dict(payload)
        raw_event_id = body.get("event_id")
        event_id = UUID(str(raw_event_id)) if raw_event_id is not None else uuid4()
        self.outbox.append(
            {
                "event_id": event_id,
                "event_type": event_type,
                "tenant_id": tenant_id,
                "publication_id": publication_id,
                "payload": body,
                "correlation_id": correlation_id,
                "occurred_at": occurred_at,
                "state": OutboxState.PENDING.value,
                "schema_version": str(body.get("schema_version") or "1.0"),
            }
        )

    def list_publication_outbox(
        self,
        tenant_id: str,
        publication_id: UUID,
        *,
        states: Sequence[OutboxState] | None = None,
    ) -> Sequence[PublicationOutboxEvent]:
        allowed = {item.value for item in states} if states is not None else None
        rows = [
            item
            for item in self.outbox
            if item["tenant_id"] == tenant_id
            and item["publication_id"] == publication_id
            and (allowed is None or item["state"] in allowed)
        ]
        return tuple(_outbox_event(item) for item in rows)

    def claim_publication_outbox(self, event_id: UUID) -> PublicationOutboxEvent:
        return self._transition_outbox(event_id, OutboxState.CLAIMED)

    def mark_publication_outbox_sent(self, event_id: UUID) -> PublicationOutboxEvent:
        return self._transition_outbox(event_id, OutboxState.SENT)

    def mark_publication_outbox_failed(self, event_id: UUID) -> PublicationOutboxEvent:
        return self._transition_outbox(event_id, OutboxState.FAILED)

    def _transition_outbox(self, event_id: UUID, target: OutboxState) -> PublicationOutboxEvent:
        for item in self.outbox:
            if item["event_id"] == event_id:
                current = _outbox_event(item)
                if target is OutboxState.CLAIMED:
                    updated = current.claim()
                elif target is OutboxState.SENT:
                    updated = current.mark_sent()
                else:
                    updated = current.mark_failed()
                item["state"] = updated.state.value
                return updated
        raise ConflictError("Publication outbox event was not found")


class _Repo:
    def __init__(self, unit: _PubUnit) -> None:
        self.unit = unit

    @contextmanager
    def transaction(self) -> Iterator[_PubUnit]:
        yield self.unit


def _context() -> AccessContext:
    return AccessContext(
        environment_id="f001-test",
        tenant_id=TENANT,
        actor_id="steward-hr",
        correlation_id=CORRELATION,
    )


def _tbl24(asset_id: UUID) -> tuple[DataAsset, MetadataVersion]:
    asset = _asset(asset_id)
    object.__setattr__(asset, "display_name", "Friendly Employees")
    version = _version(
        asset_id,
        ("employee_id", "full_name"),
        database="ERP_DB",
        object_name="tbl_24",
    )
    object.__setattr__(asset, "external_identity", version.canonical_metadata.identity)
    return asset, version


@pytest.mark.integration
def test_enqueue_then_fake_table_upsert_for_fixture_a() -> None:
    asset_id = uuid4()
    asset, version = _tbl24(asset_id)
    unit = _PubUnit(
        {asset_id: asset},
        {(asset_id, 1): version},
        verified=[
            {
                "status": "VERIFIED",
                "effective": True,
                "annotation_type": "OWNER",
                "verified_value": "hr",
            },
            {
                "status": "VERIFIED",
                "effective": True,
                "annotation_type": "DOMAIN",
                "verified_value": "HR",
            },
        ],
    )
    repo = _Repo(unit)
    clock = FixedClock(NOW)
    mapping = FileCatalogMapping()
    policy = FilePublicationPolicy().load()
    dispatcher = _MemoryPublisher()
    catalog = FakeCatalog()
    enqueue = EnqueuePublication(repo, mapping, policy, _AllowPublishers(), dispatcher, clock)
    result = enqueue.execute(
        asset_id,
        asset_version=1,
        expected_catalog_version=1,
        idempotency_key="f007-sql-a-0001",
        context=_context(),
    )
    assert result.created
    assert result.publication.status is PublicationStatus.PENDING
    assert dispatcher.messages
    assert catalog.get_by_fqn(TENANT, result.publication.projection_fingerprint) is None
    execute = ExecutePublication(repo, catalog, mapping, policy, clock)
    CatalogPublishTaskHandler(execute).execute(dispatcher.messages[0])
    loaded = GetPublication(repo).execute(result.publication.id, _context())
    assert loaded.status is PublicationStatus.SUCCEEDED
    assert loaded.catalog_ref is not None
    assert "tbl_24" in loaded.catalog_ref
    assert "Friendly" not in loaded.catalog_ref
    entity = catalog.get_by_fqn(TENANT, loaded.catalog_ref)
    assert entity is not None
    assert entity.catalog_kind == "TABLE"
    assert unit.references


@pytest.mark.integration
def test_operation_handler_routes_catalog_publish_without_task_v1() -> None:
    asset_id = uuid4()
    asset, version = _tbl24(asset_id)
    unit = _PubUnit(
        {asset_id: asset},
        {(asset_id, 1): version},
        verified=[{"status": "VERIFIED", "effective": True}],
    )
    repo = _Repo(unit)
    mapping = FileCatalogMapping()
    policy = FilePublicationPolicy().load()
    catalog = FakeCatalog()
    clock = FixedClock(NOW)
    enqueue = EnqueuePublication(
        repo, mapping, policy, _AllowPublishers(), _MemoryPublisher(), clock
    )
    result = enqueue.execute(
        asset_id,
        asset_version=1,
        expected_catalog_version=None,
        idempotency_key="f007-sql-a-0002",
        context=_context(),
    )
    message = CatalogPublicationTaskV7(
        publication_id=result.publication.id,
        tenant_id=TENANT,
        asset_id=asset_id,
        asset_version=1,
        environment_id="f001-test",
        correlation_id=CORRELATION,
        idempotency_key="f007-sql-a-0002",
        published_at=NOW,
    )
    handler = Layer1OperationTaskHandler(
        repo,
        type("Credentials", (), {})(),
        type("Connectors", (), {})(),
        clock,
        catalog_publish_executor=CatalogPublishTaskHandler(
            ExecutePublication(repo, catalog, mapping, policy, clock)
        ),
    )
    outcome = handler.execute(
        message.model_dump(mode="json"),
        execution_token=result.publication.id,
    )
    assert outcome.status == "succeeded"
    assert outcome.run_id == result.publication.id
