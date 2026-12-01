"""Owner-scoped M08 publication repositories."""

from datetime import UTC, datetime
from typing import Any, cast

from sqlalchemy import and_, insert, or_, select, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from data_platform.layer2_processing.m08_quality_review.domain.errors import ConflictError
from data_platform.layer2_processing.m08_quality_review.domain.lifecycle import ManifestHead
from data_platform.layer2_processing.m08_quality_review.domain.manifests import ArtifactManifest
from data_platform.layer2_processing.m08_quality_review.domain.publication import (
    DurableReceipt,
    PublicationIntent,
)
from data_platform.layer2_processing.m08_quality_review.domain.retention import RetentionPin

from .codec import decode, encode, values
from .models import (
    ARTIFACT_RECEIPTS,
    MANIFEST_HEADS,
    MANIFESTS,
    PUBLICATION_INTENTS,
    RETENTION_PINS,
)


def _position(created_at: datetime) -> str:
    """Canonical keyset position (SQLite returns naive datetimes; they are stored as UTC)."""
    value = created_at if created_at.tzinfo is not None else created_at.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat()


class InMemoryPublicationRepository:
    def __init__(self) -> None:
        self.manifests: dict[tuple[str, str], ArtifactManifest] = {}
        self.positions: dict[tuple[str, str], str] = {}
        self.intents: dict[tuple[str, str], PublicationIntent] = {}
        self.heads: dict[tuple[str, str], ManifestHead] = {}
        self.receipts: dict[tuple[str, str, str, int], DurableReceipt] = {}
        self.pins: dict[tuple[str, str], RetentionPin] = {}

    def save_manifest(self, manifest: ArtifactManifest) -> None:
        key = (manifest.organization_id, manifest.manifest_id)
        if key not in self.manifests:
            self.positions[key] = f"{len(self.positions):012d}"
        self.manifests[key] = manifest

    def get_manifest(self, organization_id: str, manifest_id: str) -> ArtifactManifest | None:
        return self.manifests.get((organization_id, manifest_id))

    def list_manifest_page(
        self,
        organization_id: str,
        *,
        after: tuple[str, str] | None,
        states: tuple[str, ...],
        limit: int,
    ) -> tuple[tuple[str, ArtifactManifest], ...]:
        rows = sorted(
            (self.positions[key], key[1], manifest)
            for key, manifest in self.manifests.items()
            if key[0] == organization_id and manifest.lifecycle.value in states
        )
        return tuple(
            (position, manifest)
            for position, identity, manifest in rows
            if after is None or (position, identity) > after
        )[:limit]

    def manifest_states(
        self, organization_id: str, manifest_ids: tuple[str, ...]
    ) -> dict[str, tuple[int, str]]:
        return {
            manifest_id: (manifest.version, manifest.lifecycle.value)
            for manifest_id in manifest_ids
            if (manifest := self.manifests.get((organization_id, manifest_id))) is not None
        }

    def get_intent(self, organization_id: str, publication_key: str) -> PublicationIntent | None:
        return self.intents.get((organization_id, publication_key))

    def save_intent(self, organization_id: str, intent: PublicationIntent) -> None:
        self.intents[(organization_id, intent.publication_key)] = intent

    def get_head(self, organization_id: str, scope_key: str) -> ManifestHead | None:
        return self.heads.get((organization_id, scope_key))

    def save_head(self, head: ManifestHead, *, expected_revision: int | None = None) -> None:
        prior = self.get_head(head.organization_id, head.scope_key)
        if expected_revision is not None and (prior is None or prior.revision != expected_revision):
            raise ConflictError("manifest head revision conflict")
        self.heads[(head.organization_id, head.scope_key)] = head

    def add_receipt(self, receipt: DurableReceipt) -> None:
        key = (
            receipt.organization_id,
            receipt.publication_key,
            receipt.artifact_id,
            receipt.version,
        )
        prior = self.receipts.get(key)
        if prior is not None and prior != receipt:
            raise ConflictError("publication receipt identity conflict")
        self.receipts[key] = receipt

    def list_receipts(
        self, organization_id: str, publication_key: str, *, limit: int = 500
    ) -> tuple[DurableReceipt, ...]:
        return tuple(
            value
            for key, value in sorted(self.receipts.items())
            if key[0] == organization_id and key[1] == publication_key
        )[:limit]

    def save_retention_pin(self, organization_id: str, pin: RetentionPin) -> None:
        self.pins[(organization_id, pin.reference_id)] = pin

    def list_retention_pins(
        self, organization_id: str, *, limit: int = 500
    ) -> tuple[RetentionPin, ...]:
        return tuple(
            value for (owner, _), value in sorted(self.pins.items()) if owner == organization_id
        )[:limit]


class SqlPublicationRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def _get(self, table: Any, organization_id: str, identity: str) -> Any | None:
        payload = self._session.execute(
            select(table.c.safe_payload).where(
                table.c.organization_id == organization_id,
                table.c.identity == identity,
            )
        ).scalar_one_or_none()
        return None if payload is None else decode(payload)

    def _insert(
        self,
        table: Any,
        organization_id: str,
        identity: str,
        value: Any,
        aggregate: str | None = None,
    ) -> None:
        try:
            with self._session.begin_nested():
                self._session.execute(
                    insert(table).values(
                        **values(organization_id, identity, value, aggregate_id=aggregate)
                    )
                )
        except IntegrityError:
            prior = self._get(table, organization_id, identity)
            if prior is None or encode(prior) != encode(value):
                raise ConflictError("publication identity conflict") from None

    def save_manifest(self, manifest: ArtifactManifest) -> None:
        prior = self.get_manifest(manifest.organization_id, manifest.manifest_id)
        if prior is None:
            self._insert(
                MANIFESTS,
                manifest.organization_id,
                manifest.manifest_id,
                manifest,
                manifest.logical_id,
            )
            return
        self._session.execute(
            update(MANIFESTS)
            .where(
                MANIFESTS.c.organization_id == manifest.organization_id,
                MANIFESTS.c.identity == manifest.manifest_id,
            )
            .values(
                safe_payload=encode(manifest),
                state=manifest.lifecycle.value,
                checksum=manifest.content_checksum,
                revision=manifest.version,
            )
        )

    def get_manifest(self, organization_id: str, manifest_id: str) -> ArtifactManifest | None:
        return cast(ArtifactManifest | None, self._get(MANIFESTS, organization_id, manifest_id))

    def list_manifest_page(
        self,
        organization_id: str,
        *,
        after: tuple[str, str] | None,
        states: tuple[str, ...],
        limit: int,
    ) -> tuple[tuple[str, ArtifactManifest], ...]:
        """Keyset scan by (created_at, identity); the position is created_at in ISO form."""
        table = MANIFESTS.c
        query = select(table.created_at, table.identity, table.safe_payload).where(
            table.organization_id == organization_id, table.state.in_(states)
        )
        if after is not None:
            position = datetime.fromisoformat(after[0])
            query = query.where(
                or_(
                    table.created_at > position,
                    and_(table.created_at == position, table.identity > after[1]),
                )
            )
        rows = self._session.execute(
            query.order_by(table.created_at, table.identity).limit(limit)
        ).all()
        return tuple(
            (_position(created_at), cast(ArtifactManifest, decode(payload)))
            for created_at, _identity, payload in rows
        )

    def manifest_states(
        self, organization_id: str, manifest_ids: tuple[str, ...]
    ) -> dict[str, tuple[int, str]]:
        if not manifest_ids:
            return {}
        table = MANIFESTS.c
        rows = self._session.execute(
            select(table.identity, table.revision, table.state).where(
                table.organization_id == organization_id,
                table.identity.in_(sorted(set(manifest_ids))),
            )
        ).all()
        return {str(identity): (int(revision), str(state)) for identity, revision, state in rows}

    def get_intent(self, organization_id: str, publication_key: str) -> PublicationIntent | None:
        return cast(
            PublicationIntent | None,
            self._get(PUBLICATION_INTENTS, organization_id, publication_key),
        )

    def save_intent(self, organization_id: str, intent: PublicationIntent) -> None:
        prior = self.get_intent(organization_id, intent.publication_key)
        if prior is None:
            self._insert(
                PUBLICATION_INTENTS,
                organization_id,
                intent.publication_key,
                intent,
                intent.manifest_id,
            )
            return
        self._session.execute(
            update(PUBLICATION_INTENTS)
            .where(
                PUBLICATION_INTENTS.c.organization_id == organization_id,
                PUBLICATION_INTENTS.c.identity == intent.publication_key,
            )
            .values(
                safe_payload=encode(intent),
                state=intent.state,
                revision=PUBLICATION_INTENTS.c.revision + 1,
                next_attempt_at=intent.deadline_at,
            )
        )

    def get_head(self, organization_id: str, scope_key: str) -> ManifestHead | None:
        return cast(ManifestHead | None, self._get(MANIFEST_HEADS, organization_id, scope_key))

    def save_head(self, head: ManifestHead, *, expected_revision: int | None = None) -> None:
        if expected_revision is None:
            self._insert(MANIFEST_HEADS, head.organization_id, head.scope_key, head, head.scope_key)
            self._session.execute(
                update(MANIFEST_HEADS)
                .where(
                    MANIFEST_HEADS.c.organization_id == head.organization_id,
                    MANIFEST_HEADS.c.identity == head.scope_key,
                )
                .values(revision=head.revision, state="ACTIVE")
            )
            return
        result = cast(
            CursorResult[Any],
            self._session.execute(
                update(MANIFEST_HEADS)
                .where(
                    MANIFEST_HEADS.c.organization_id == head.organization_id,
                    MANIFEST_HEADS.c.identity == head.scope_key,
                    MANIFEST_HEADS.c.revision == expected_revision,
                )
                .values(
                    safe_payload=encode(head),
                    revision=head.revision,
                    state="ACTIVE",
                )
            ),
        )
        if result.rowcount != 1:
            raise ConflictError("manifest head revision conflict")

    def add_receipt(self, receipt: DurableReceipt) -> None:
        identity = f"{receipt.publication_key}:{receipt.artifact_id}:{receipt.version}"
        self._insert(
            ARTIFACT_RECEIPTS,
            receipt.organization_id,
            identity,
            receipt,
            receipt.publication_key,
        )

    def list_receipts(
        self, organization_id: str, publication_key: str, *, limit: int = 500
    ) -> tuple[DurableReceipt, ...]:
        payloads = self._session.execute(
            select(ARTIFACT_RECEIPTS.c.safe_payload)
            .where(
                ARTIFACT_RECEIPTS.c.organization_id == organization_id,
                ARTIFACT_RECEIPTS.c.aggregate_id == publication_key,
            )
            .order_by(ARTIFACT_RECEIPTS.c.identity)
            .limit(min(limit, 500))
        ).scalars()
        return tuple(cast(DurableReceipt, decode(payload)) for payload in payloads)

    def save_retention_pin(self, organization_id: str, pin: RetentionPin) -> None:
        prior = self._get(RETENTION_PINS, organization_id, pin.reference_id)
        if prior is None:
            self._insert(RETENTION_PINS, organization_id, pin.reference_id, pin)
            return
        self._session.execute(
            update(RETENTION_PINS)
            .where(
                RETENTION_PINS.c.organization_id == organization_id,
                RETENTION_PINS.c.identity == pin.reference_id,
            )
            .values(safe_payload=encode(pin), state="ACTIVE" if pin.active else "RELEASED")
        )

    def list_retention_pins(
        self, organization_id: str, *, limit: int = 500
    ) -> tuple[RetentionPin, ...]:
        payloads = self._session.execute(
            select(RETENTION_PINS.c.safe_payload)
            .where(RETENTION_PINS.c.organization_id == organization_id)
            .order_by(RETENTION_PINS.c.identity)
            .limit(min(limit, 500))
        ).scalars()
        return tuple(cast(RetentionPin, decode(payload)) for payload in payloads)


__all__ = ["InMemoryPublicationRepository", "SqlPublicationRepository"]
