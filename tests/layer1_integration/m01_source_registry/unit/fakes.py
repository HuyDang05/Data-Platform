"""Deterministic public-port fakes for M01 application and CP01 tests."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from types import TracebackType
from uuid import UUID

from data_platform.layer1_integration.m01_source_registry.application.commands._support import (
    project_source,
)
from data_platform.layer1_integration.m01_source_registry.application.models import (
    AccessContext,
    ArchiveConfirmationRecord,
    CommandReceipt,
)
from data_platform.layer1_integration.m01_source_registry.application.ports.facts import (
    AdapterDescriptorFact,
    AdapterDescriptorStatus,
    ConnectorActionDecisionFact,
    CredentialFact,
    OwnerFact,
    PublishFact,
)
from data_platform.layer1_integration.m01_source_registry.application.projections import (
    AuditProjection,
    SourceFilter,
    SourcePage,
    SourceProjection,
)
from data_platform.layer1_integration.m01_source_registry.domain.configuration import AdapterPin
from data_platform.layer1_integration.m01_source_registry.domain.enums import (
    CredentialType,
    SourceType,
)
from data_platform.layer1_integration.m01_source_registry.domain.events import (
    AuditFact,
    HealthProjection,
    OutboxFact,
    RevokeOutcomeProjection,
)
from data_platform.layer1_integration.m01_source_registry.domain.source import LogicalSource


class UuidSequence:
    def __init__(self, start: int = 100) -> None:
        self.value = start

    def __call__(self) -> UUID:
        self.value += 1
        return UUID(int=(7 << 76) | (2 << 62) | self.value)


@dataclass(slots=True)
class MemoryState:
    sources: dict[tuple[str, UUID], LogicalSource] = field(default_factory=dict)
    receipts: dict[tuple[str, str, str], CommandReceipt] = field(default_factory=dict)
    audits: list[AuditFact] = field(default_factory=list)
    outbox: list[OutboxFact] = field(default_factory=list)
    confirmations: list[ArchiveConfirmationRecord] = field(default_factory=list)
    health: dict[UUID, HealthProjection] = field(default_factory=dict)
    revoke_outcomes: dict[UUID, RevokeOutcomeProjection] = field(default_factory=dict)


class MemorySources:
    def __init__(self, state: MemoryState) -> None:
        self.state = state

    def key_exists(self, organization_id: str, source_key: str) -> bool:
        return any(
            org == organization_id and source.source_key.value == source_key
            for (org, _), source in self.state.sources.items()
        )

    def add(self, source: LogicalSource) -> None:
        self.state.sources[(source.organization_id.value, source.source_id.value)] = source

    def get(
        self, organization_id: str, source_id: UUID, *, for_update: bool = False
    ) -> LogicalSource | None:
        return self.state.sources.get((organization_id, source_id))

    def save(self, source: LogicalSource) -> None:
        self.add(source)


class MemoryQueries:
    def __init__(self, state: MemoryState) -> None:
        self.state = state

    def get_projection(self, organization_id: str, source_id: UUID) -> SourceProjection | None:
        source = self.state.sources.get((organization_id, source_id))
        if source is None:
            return None
        context = AccessContext(organization_id, "query", frozenset(), UUID(int=0), UUID(int=0))
        health = self.state.health.get(source_id)
        return project_source(
            source, context, observed_health=health.observed_health if health else None
        )

    def list_sources(self, filters: SourceFilter) -> SourcePage:
        items = []
        for (organization_id, _), source in self.state.sources.items():
            if organization_id != filters.organization_id:
                continue
            projection = self.get_projection(organization_id, source.source_id.value)
            if projection is None:
                continue
            if filters.source_type and projection.source_type is not filters.source_type:
                continue
            if filters.lifecycle and projection.lifecycle is not filters.lifecycle:
                continue
            if filters.owner_id and filters.owner_id not in {
                projection.technical_owner_id,
                projection.business_owner_id,
            }:
                continue
            if (
                filters.display_name
                and filters.display_name.lower() not in projection.display_name.lower()
            ):
                continue
            if (
                filters.observed_health
                and projection.observed_health is not filters.observed_health
            ):
                continue
            items.append(projection)
        items.sort(key=lambda item: (item.created_at, item.source_id))
        return SourcePage(tuple(items[: filters.page_size]), None)

    def config_history(self, organization_id: str, source_id: UUID) -> Sequence[dict[str, object]]:
        source = self.state.sources.get((organization_id, source_id))
        if source is None:
            return ()
        return tuple(
            {
                "config_version_id": str(item.config_version_id),
                "version_no": item.version_no,
                "status": item.status.value,
            }
            for item in source.versions.values()
        )

    def audit_history(self, organization_id: str, source_id: UUID) -> Sequence[AuditProjection]:
        return tuple(
            AuditProjection(
                item.event_id,
                item.principal_id,
                item.action,
                item.result,
                item.reason,
                item.request_id,
                item.correlation_id,
                item.occurred_at,
            )
            for item in self.state.audits
            if item.organization_id == organization_id and item.source_id == source_id
        )


class MemoryReceipts:
    def __init__(self, state: MemoryState) -> None:
        self.state = state

    def get(self, organization_id: str, command_kind: str, key: str) -> CommandReceipt | None:
        return self.state.receipts.get((organization_id, command_kind, key))

    def add(self, receipt: CommandReceipt) -> None:
        self.state.receipts[
            (receipt.organization_id, receipt.command_kind, receipt.idempotency_key)
        ] = receipt


class MemoryAudit:
    def __init__(self, state: MemoryState) -> None:
        self.state = state

    def append(self, fact: AuditFact) -> None:
        self.state.audits.append(fact)


class MemoryOutbox:
    def __init__(self, state: MemoryState) -> None:
        self.state = state

    def append(self, fact: OutboxFact) -> None:
        self.state.outbox.append(fact)


class MemoryConfirmations:
    def __init__(self, state: MemoryState) -> None:
        self.state = state

    def add(self, record: ArchiveConfirmationRecord) -> None:
        self.state.confirmations.append(record)

    def consume(
        self,
        organization_id: str,
        source_id: UUID,
        token_digest: str,
        principal_id: str,
    ) -> ArchiveConfirmationRecord | None:
        for index, record in enumerate(self.state.confirmations):
            if (
                record.organization_id == organization_id
                and record.source_id == source_id
                and record.token_digest == token_digest
                and record.consumed_at is None
            ):
                consumed = ArchiveConfirmationRecord(
                    record.confirmation_id,
                    record.organization_id,
                    record.source_id,
                    record.token_digest,
                    record.expires_at,
                    record.issued_by,
                    datetime.now(UTC),
                    principal_id,
                )
                self.state.confirmations[index] = consumed
                return consumed
        return None


class MemoryProjections:
    def __init__(self, state: MemoryState) -> None:
        self.state = state

    def upsert_health(self, projection: HealthProjection) -> None:
        self.state.health[projection.source_id] = projection

    def upsert_revoke_outcome(self, projection: RevokeOutcomeProjection) -> None:
        self.state.revoke_outcomes[projection.intent_id] = projection


class MemoryUoW:
    def __init__(self, state: MemoryState) -> None:
        self.state = state
        self.sources = MemorySources(state)
        self.queries = MemoryQueries(state)
        self.receipts = MemoryReceipts(state)
        self.audit = MemoryAudit(state)
        self.outbox = MemoryOutbox(state)
        self.confirmations = MemoryConfirmations(state)
        self.projections = MemoryProjections(state)
        self.commits = 0

    def __enter__(self) -> MemoryUoW:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        return None

    def commit(self) -> None:
        self.commits += 1

    def rollback(self) -> None:
        return None


class MemoryUoWFactory:
    def __init__(self, state: MemoryState) -> None:
        self.state = state

    def __call__(self) -> MemoryUoW:
        return MemoryUoW(self.state)


class OwnerDirectoryFake:
    def __init__(self, organization_id: str = "acme-data") -> None:
        self.organization_id = organization_id

    def get_owner(self, owner_id: str) -> OwnerFact | None:
        return OwnerFact(owner_id, self.organization_id, True)


class CredentialDirectoryFake:
    def __init__(
        self,
        credential_type: CredentialType = CredentialType.USERNAME_PASSWORD,
        organization_id: str = "acme-data",
    ) -> None:
        self.credential_type = credential_type
        self.organization_id = organization_id

    def get_credential(self, reference_id: UUID) -> CredentialFact | None:
        return CredentialFact(
            reference_id, self.organization_id, self.credential_type, "rev-1", True
        )


class AdapterDescriptorFake:
    def __init__(
        self,
        status: AdapterDescriptorStatus = AdapterDescriptorStatus.ENABLED,
        *,
        policy_allowed: bool = True,
        policy_code: str = "L1-CONNECTOR-ACTION-ALLOWED",
    ) -> None:
        self.status = status
        self.policy_allowed = policy_allowed
        self.policy_code = policy_code
        self.selection_calls = 0
        self.exact_calls = 0
        self.factory_calls = 0

    def select_for_new_config(
        self, source_type: SourceType, required_major: int
    ) -> AdapterDescriptorFact | None:
        self.selection_calls += 1
        return self._fact(source_type) if required_major == 1 else None

    def get_exact(
        self, source_type: SourceType, adapter_pin: AdapterPin
    ) -> AdapterDescriptorFact | None:
        self.exact_calls += 1
        fact = self._fact(source_type)
        identity = (fact.key, fact.version, fact.checksum)
        return (
            fact
            if identity == (adapter_pin.key, adapter_pin.version, adapter_pin.checksum)
            else None
        )

    def _fact(self, source_type: SourceType) -> AdapterDescriptorFact:
        return AdapterDescriptorFact(
            source_type,
            "builtin",
            "1.0.0",
            "a" * 64,
            self.status,
            frozenset({"VALIDATE_CONNECTION", "DISCOVER_STRUCTURE", "READ_RECORDS"}),
        )

    def evaluate_connector_action(
        self, source_type: SourceType, action: str
    ) -> ConnectorActionDecisionFact:
        return ConnectorActionDecisionFact(
            source_type.value.lower(),
            action,
            self.policy_allowed,
            self.policy_code,
            "action is allowed" if self.policy_allowed else "connector action is denied",
            frozenset({action}) if self.policy_allowed else frozenset(),
        )


class PublishFactReaderFake:
    def __init__(self, fact: PublishFact | None = None) -> None:
        self.fact = fact

    def get_publish_fact(self, source_id: UUID, config_version_id: UUID) -> PublishFact | None:
        return self.fact
