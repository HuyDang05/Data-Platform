"""M01-owned read and atomic publication adapters consumed by M03 public ports."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from data_platform.layer1_integration.m01_source_registry.application.ports.publication import (
    SourcePublicationResult,
)
from data_platform.layer1_integration.m01_source_registry.domain.enums import ConfigLifecycle
from data_platform.layer1_integration.m03_validation_discovery.contracts.v1 import (
    M03PublicationFactV1,
    OperationalSourceConfigV1,
)

from .models import ConfigVersionRow, SourceRow
from .source_repository import SqlSourceRepository


class SqlM03SourceRegistryGateway:
    """Expose only reviewed source/config facts; secret material never crosses this port."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def operational_config(
        self, source_id: UUID, config_version_id: UUID
    ) -> OperationalSourceConfigV1:
        with self._session_factory() as session:
            row = session.scalar(
                select(ConfigVersionRow).where(
                    ConfigVersionRow.source_id == source_id,
                    ConfigVersionRow.config_version_id == config_version_id,
                )
            )
            source = session.get(SourceRow, source_id)
            if row is None or source is None or source.organization_id != row.organization_id:
                raise LookupError("source configuration was not found")
            if (
                row.source_type not in {"POSTGRESQL", "MONGODB", "GOOGLE_DRIVE"}
                or row.adapter_pin is None
            ):
                raise ValueError("the source configuration has no supported exact adapter pin")
            return OperationalSourceConfigV1(
                organization_id=row.organization_id,
                source_id=row.source_id,
                config_version_id=row.config_version_id,
                config_version_no=row.version_no,
                config_hash=row.canonical_hash,
                source_type=row.source_type,
                source_lifecycle=source.lifecycle,
                endpoint=dict(row.endpoint),
                scope=dict(row.scope),
                credential_ref_id=row.credential_ref_id,
                tls_profile_ref=row.tls_profile_ref,
                adapter_pin=dict(row.adapter_pin),
                upstream_revision=source.row_version,
            )


class SqlM03SourcePublicationParticipant:
    """Apply the M01 half of publication inside the coordinator's SQL transaction."""

    def prepare(self, fact: M03PublicationFactV1, transaction: object) -> SourcePublicationResult:
        if not isinstance(transaction, Session):
            raise TypeError("publication transaction must be a SQLAlchemy session")
        repository = SqlSourceRepository(transaction)
        source = repository.get(fact.organization_id, fact.source_id, for_update=True)
        if source is None:
            raise LookupError("source was not found")
        target = next(
            (
                config
                for config in source.versions.values()
                if config.config_version_id == fact.config_version_id
            ),
            None,
        )
        if target is None or target.canonical_hash != fact.config_hash:
            raise ValueError("publication fact no longer matches the M01 configuration")
        pin = target.configuration.adapter_pin
        if pin is None or (pin.key, pin.version, pin.checksum) != (
            fact.adapter_pin.key,
            fact.adapter_pin.version,
            fact.adapter_pin.checksum,
        ):
            raise ValueError("publication adapter pin mismatch")
        changed = target.status is not ConfigLifecycle.PUBLISHED
        if changed:
            if target.status is ConfigLifecycle.DRAFT:
                source.versions[target.version_no] = target.validate(
                    validation_fact_id=fact.validation_run_id,
                    discovery_fact_id=fact.discovery_run_id,
                    occurred_at=fact.candidate_observed_at,
                )
            source.publish(target.version_no, fact.candidate_observed_at)
            repository.save(source)
        transaction.flush()
        return SourcePublicationResult(
            source_id=fact.source_id,
            config_version_id=fact.config_version_id,
            upstream_revision=source.row_version,
            changed=changed,
        )
