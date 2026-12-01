"""Append-only in-memory and SQL implementations of M04 repositories."""

import json
from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import UTC, datetime
from hashlib import sha256
from threading import RLock
from typing import Any, cast
from uuid import UUID

from pydantic import TypeAdapter
from sqlalchemy import delete, func, insert, select, update
from sqlalchemy.orm import Session

from data_platform.layer2_processing.m04_cleaning_normalization.domain import NormalizationSession
from data_platform.layer2_processing.m04_cleaning_normalization.ports import (
    CommandReceipt,
    DuplicateEvidence,
    NormalizationContentStore,
    NormalizationEvidence,
    OutputVersionReceipt,
    RejectedRecordEvidence,
    UnitReceipt,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    LineageEdgeV1,
    NormalizationBatchPageV1,
    NormalizationBatchReadRequestV1,
    NormalizationBatchReferenceV1,
    NormalizationCheckpointV1,
    TransformationEventV1,
    ValidationObservationV1,
)

from .models import (
    BATCH_PAGES,
    BATCH_RECEIPTS,
    CHECKPOINTS,
    COMMAND_INBOX,
    DUPLICATE_GROUPS,
    DUPLICATE_MEMBERS,
    LINEAGE_EDGES,
    OUTPUTS,
    REJECTED_RECORDS,
    SESSIONS,
    STATUS_OUTBOX,
    TRANSFORMATION_EVENTS,
    UNIT_RECEIPTS,
    VALIDATION_OBSERVATIONS,
)

_COMMAND = TypeAdapter(CommandReceipt)
_SESSION = TypeAdapter(NormalizationSession)
_UNIT = TypeAdapter(UnitReceipt)
_CHECKPOINT = TypeAdapter(NormalizationCheckpointV1)
_BATCH = TypeAdapter(NormalizationBatchReferenceV1)
_PAGE = TypeAdapter(NormalizationBatchPageV1)
_EVENT = TypeAdapter(TransformationEventV1)
_EDGE = TypeAdapter(LineageEdgeV1)
_OBSERVATION = TypeAdapter(ValidationObservationV1)
_OUTPUT_VERSION = TypeAdapter(OutputVersionReceipt)


def duplicate_member_identity(group_id: str, member_id: str) -> str:
    """Bounded (64-char) row identity of one duplicate-group membership."""
    return sha256(f"L2-M04-DUPLICATE-MEMBER-V1:{group_id}:{member_id}".encode()).hexdigest()


def _payload(adapter: TypeAdapter[Any], value: object) -> bytes:
    return adapter.dump_json(value)


def _restore(adapter: TypeAdapter[Any], value: bytes | None) -> Any:
    if value is None:
        raise ValueError("L2-M04-DURABLE-PAYLOAD-MISSING")
    return adapter.validate_json(value)


def _metadata(
    organization_id: str,
    identity: str,
    payload: bytes,
    *,
    session_id: UUID | None = None,
    state: str = "ACTIVE",
    revision: int = 0,
) -> dict[str, object]:
    return {
        "organization_id": organization_id,
        "identity": identity,
        "session_id": str(session_id) if session_id else None,
        "state": state,
        "checksum": sha256(payload).hexdigest(),
        "revision": revision,
        "created_at": datetime.now(UTC),
        "safe_payload": payload,
    }


class InMemoryNormalizationStore:
    def __init__(self) -> None:
        self._lock = RLock()
        self.commands: dict[tuple[str, UUID], CommandReceipt] = {}
        self.sessions: dict[tuple[str, UUID], NormalizationSession] = {}
        self.effect_sessions: dict[tuple[str, str], UUID] = {}
        self.units: dict[tuple[str, str], UnitReceipt] = {}
        self.checkpoints: dict[tuple[str, UUID], NormalizationCheckpointV1] = {}
        self.batches: dict[tuple[str, UUID], NormalizationBatchReferenceV1] = {}
        self.pages: dict[tuple[str, UUID, str | None], NormalizationBatchPageV1] = {}
        self.status_outbox: list[bytes] = []
        self.events: dict[tuple[str, str], TransformationEventV1] = {}
        self.edges: dict[tuple[str, str], LineageEdgeV1] = {}
        self.observations: dict[tuple[str, str], ValidationObservationV1] = {}
        self.duplicate_groups: dict[tuple[str, str], DuplicateEvidence] = {}
        self.output_versions: dict[tuple[str, str, int], OutputVersionReceipt] = {}
        self.rejected_records: dict[tuple[str, str], RejectedRecordEvidence] = {}

    def get_command(self, organization_id: str, command_id: UUID) -> CommandReceipt | None:
        return self.commands.get((organization_id, command_id))

    def add_command(self, receipt: CommandReceipt) -> None:
        with self._lock:
            key = (receipt.organization_id, receipt.command_id)
            if key in self.commands:
                raise ValueError("command already exists")
            self.commands[key] = receipt

    def record_redelivery(self, receipt: CommandReceipt) -> CommandReceipt:
        with self._lock:
            updated = replace(receipt, delivery_count=receipt.delivery_count + 1)
            self.commands[(receipt.organization_id, receipt.command_id)] = updated
            return updated

    def get_session(self, organization_id: str, session_id: UUID) -> NormalizationSession | None:
        return self.sessions.get((organization_id, session_id))

    def get_session_by_effect(
        self, organization_id: str, effect_key: str
    ) -> NormalizationSession | None:
        session_id = self.effect_sessions.get((organization_id, effect_key))
        return None if session_id is None else self.get_session(organization_id, session_id)

    def add_session(self, session: NormalizationSession) -> None:
        with self._lock:
            effect_key = (session.organization_id, session.semantic_effect_key)
            if effect_key in self.effect_sessions:
                raise ValueError("semantic effect already exists")
            self.sessions[(session.organization_id, session.session_id)] = session
            self.effect_sessions[effect_key] = session.session_id

    def save_session(self, session: NormalizationSession, *, expected_revision: int) -> None:
        with self._lock:
            current = self.get_session(session.organization_id, session.session_id)
            if current is None or current.revision != expected_revision:
                raise ValueError("stale session revision")
            self.sessions[(session.organization_id, session.session_id)] = session

    def commit_unit(
        self,
        receipt: UnitReceipt,
        checkpoint: NormalizationCheckpointV1,
        session: NormalizationSession,
        *,
        expected_revision: int,
    ) -> None:
        with self._lock:
            current = self.get_session(session.organization_id, session.session_id)
            if current is None or current.revision != expected_revision:
                raise ValueError("stale session revision")
            unit_key = (receipt.organization_id, receipt.unit_id)
            existing = self.units.get(unit_key)
            if existing is not None:
                if existing != receipt:
                    raise ValueError("unit receipt collision")
                # Replaying an already committed unit after a retry is a no-op.
                return
            self.units[unit_key] = receipt
            self.checkpoints[(checkpoint.organization_id, checkpoint.checkpoint_id)] = checkpoint
            self.sessions[(session.organization_id, session.session_id)] = session

    def seal_batch(
        self,
        reference: NormalizationBatchReferenceV1,
        checkpoint: NormalizationCheckpointV1,
        session: NormalizationSession,
        status: bytes,
        *,
        expected_revision: int,
    ) -> None:
        with self._lock:
            current = self.get_session(session.organization_id, session.session_id)
            if current is None or current.revision != expected_revision:
                raise ValueError("stale session revision")
            key = (reference.organization_id, reference.batch_id)
            existing = self.batches.get(key)
            if existing is not None and existing != reference:
                raise ValueError("batch identity collision")
            self.batches[key] = reference
            self.checkpoints[(checkpoint.organization_id, checkpoint.checkpoint_id)] = checkpoint
            self.sessions[(session.organization_id, session.session_id)] = session
            self.status_outbox.append(status)

    def put_page(self, page: NormalizationBatchPageV1, *, cursor: str | None = None) -> None:
        if (page.organization_id, page.batch_id) not in self.batches:
            raise ValueError("cannot expose page before terminal batch seal")
        self.pages[(page.organization_id, page.batch_id, cursor)] = page

    def count_batch_pages(self, organization_id: str, batch_id: UUID) -> int:
        return sum(
            1 for org, batch, _cursor in self.pages if org == organization_id and batch == batch_id
        )

    def get_batch(
        self, organization_id: str, batch_id: UUID
    ) -> NormalizationBatchReferenceV1 | None:
        return self.batches.get((organization_id, batch_id))

    def get_batches(
        self, organization_id: str, batch_ids: tuple[UUID, ...]
    ) -> dict[UUID, NormalizationBatchReferenceV1]:
        return {
            batch_id: self.batches[(organization_id, batch_id)]
            for batch_id in batch_ids
            if (organization_id, batch_id) in self.batches
        }

    def read_page(
        self, request: NormalizationBatchReadRequestV1
    ) -> NormalizationBatchPageV1 | None:
        batch = self.batches.get((request.organization_id, request.batch_id))
        if batch is None or batch.root_checksum != request.root_checksum:
            return None
        return self.pages.get((request.organization_id, request.batch_id, request.cursor))

    def put_evidence(self, evidence: NormalizationEvidence) -> None:
        with self._lock:
            for event in evidence.events:
                self.events[(evidence.organization_id, event.event_id)] = event
            for edge in evidence.edges:
                identity = sha256(_payload(_EDGE, edge)).hexdigest()
                self.edges[(evidence.organization_id, identity)] = edge
            for observation in evidence.observations:
                self.observations[(evidence.organization_id, observation.observation_id)] = (
                    observation
                )
            for group in evidence.duplicate_groups:
                self.duplicate_groups[(evidence.organization_id, group.group_id)] = group
            for rejected in evidence.rejected_records:
                self.rejected_records[(evidence.organization_id, rejected.record_id)] = rejected

    def resolve_output_version(
        self, organization_id: str, lineage_key: str, policy_binding_digest: str
    ) -> tuple[int, str | None]:
        return self.resolve_output_versions(
            organization_id, {lineage_key: lineage_key}, policy_binding_digest
        )[lineage_key]

    def resolve_output_versions(
        self,
        organization_id: str,
        lineage_keys: Mapping[str, str],
        policy_binding_digest: str,
    ) -> dict[str, tuple[int, str | None]]:
        histories: dict[str, list[OutputVersionReceipt]] = {
            lineage_key: [] for lineage_key in lineage_keys.values()
        }
        for (org, candidate_key, _), item in self.output_versions.items():
            if org == organization_id and candidate_key in histories:
                histories[candidate_key].append(item)
        resolved: dict[str, tuple[int, str | None]] = {}
        for record_id, lineage_key in lineage_keys.items():
            history = sorted(histories[lineage_key], key=lambda item: item.output_version)
            matching = next(
                (
                    item
                    for item in reversed(history)
                    if item.policy_binding_digest == policy_binding_digest
                ),
                None,
            )
            resolved[record_id] = (
                (matching.output_version, matching.predecessor_output_id)
                if matching is not None
                else (
                    (1, None)
                    if not history
                    else (history[-1].output_version + 1, history[-1].output_id)
                )
            )
        return resolved

    def put_output_version(self, receipt: OutputVersionReceipt) -> None:
        key = (receipt.organization_id, receipt.lineage_key, receipt.output_version)
        existing = self.output_versions.get(key)
        if existing is not None and existing != receipt:
            raise ValueError("output version identity collision")
        self.output_versions[key] = receipt

    def put_output_versions(self, receipts: Sequence[OutputVersionReceipt]) -> None:
        for receipt in receipts:
            self.put_output_version(receipt)


#: Marker for a batch-page row whose normalized outputs live in the M04 content
#: store.  Legacy rows hold the serialized page inline and never start with it.
PAGE_CONTENT_REFERENCE_PREFIX = b"L2-M04-PAGE-REF-V1:"


def encode_page_reference(content_key: str, content_checksum: str) -> bytes:
    return (
        PAGE_CONTENT_REFERENCE_PREFIX
        + json.dumps(
            {"content_key": content_key, "sha256": content_checksum},
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    )


def decode_page_reference(payload: bytes) -> tuple[str, str] | None:
    if not payload.startswith(PAGE_CONTENT_REFERENCE_PREFIX):
        return None
    reference = json.loads(payload[len(PAGE_CONTENT_REFERENCE_PREFIX) :])
    return str(reference["content_key"]), str(reference["sha256"])


class SqlNormalizationStore:
    """Organization-scoped durable metadata; large normalized content stays in content storage."""

    def __init__(
        self, session: Session, page_content: NormalizationContentStore | None = None
    ) -> None:
        self._session = session
        # Batch pages carry every normalized record (~3.5 MB per 500 records).
        # Keeping them inline filled the operational database on large NoSQL
        # collections; when a content store is bound the row keeps only a
        # checksum-verified pointer.
        self._page_content = page_content

    def _row(self, table: Any, organization_id: str, identity: str) -> Any | None:
        return (
            self._session.execute(
                select(table).where(
                    table.c.organization_id == organization_id,
                    table.c.identity == identity,
                )
            )
            .mappings()
            .one_or_none()
        )

    def _insert_immutable_rows(self, table: Any, values: list[dict[str, Any]]) -> None:
        """Insert immutable safe-payload rows without one round-trip per item."""
        by_identity: dict[str, dict[str, Any]] = {}
        for item in values:
            identity = str(item["identity"])
            prior = by_identity.get(identity)
            if prior is not None and prior["checksum"] != item["checksum"]:
                raise ValueError("normalization evidence identity collision")
            by_identity[identity] = item
        pending = tuple(by_identity.values())
        # Eight bound columns per row keeps 5,000-row inserts below PostgreSQL's
        # parameter limit while avoiding hundreds of WAN round-trips for large
        # normalization evidence batches.
        chunk_size = 5_000
        for start in range(0, len(pending), chunk_size):
            chunk = pending[start : start + chunk_size]
            identities = tuple(str(item["identity"]) for item in chunk)
            organization_id = str(chunk[0]["organization_id"])
            existing: dict[str, str] = {
                str(row.identity): str(row.checksum)
                for row in self._session.execute(
                    select(table.c.identity, table.c.checksum).where(
                        table.c.organization_id == organization_id,
                        table.c.identity.in_(identities),
                    )
                )
            }
            missing: list[dict[str, Any]] = []
            for item in chunk:
                identity = str(item["identity"])
                checksum = existing.get(identity)
                if checksum is None:
                    missing.append(item)
                elif checksum != item["checksum"]:
                    raise ValueError("normalization evidence identity collision")
            if missing:
                self._session.execute(insert(table), missing)

    def get_command(self, organization_id: str, command_id: UUID) -> CommandReceipt | None:
        row = self._row(COMMAND_INBOX, organization_id, str(command_id))
        return None if row is None else cast(CommandReceipt, _restore(_COMMAND, row.safe_payload))

    def add_command(self, receipt: CommandReceipt) -> None:
        if self.get_command(receipt.organization_id, receipt.command_id) is not None:
            raise ValueError("command already exists")
        body = _payload(_COMMAND, receipt)
        self._session.execute(
            insert(COMMAND_INBOX).values(
                **_metadata(
                    receipt.organization_id,
                    str(receipt.command_id),
                    body,
                    session_id=receipt.session_id,
                    revision=receipt.delivery_count,
                )
            )
        )

    def record_redelivery(self, receipt: CommandReceipt) -> CommandReceipt:
        changed = replace(receipt, delivery_count=receipt.delivery_count + 1)
        body = _payload(_COMMAND, changed)
        result: Any = self._session.execute(
            update(COMMAND_INBOX)
            .where(
                COMMAND_INBOX.c.organization_id == receipt.organization_id,
                COMMAND_INBOX.c.identity == str(receipt.command_id),
            )
            .values(
                safe_payload=body,
                checksum=sha256(body).hexdigest(),
                revision=changed.delivery_count,
            )
        )
        if result.rowcount != 1:
            raise ValueError("command receipt is missing")
        return changed

    def get_session(self, organization_id: str, session_id: UUID) -> NormalizationSession | None:
        row = self._row(SESSIONS, organization_id, str(session_id))
        return (
            None
            if row is None
            else cast(NormalizationSession, _restore(_SESSION, row.safe_payload))
        )

    def get_session_by_effect(
        self, organization_id: str, effect_key: str
    ) -> NormalizationSession | None:
        row = (
            self._session.execute(
                select(SESSIONS).where(
                    SESSIONS.c.organization_id == organization_id,
                    SESSIONS.c.semantic_effect_key == effect_key,
                )
            )
            .mappings()
            .one_or_none()
        )
        return (
            None
            if row is None
            else cast(NormalizationSession, _restore(_SESSION, row.safe_payload))
        )

    def add_session(self, session: NormalizationSession) -> None:
        if self.get_session_by_effect(session.organization_id, session.semantic_effect_key):
            raise ValueError("semantic effect already exists")
        body = _payload(_SESSION, session)
        values = _metadata(
            session.organization_id,
            str(session.session_id),
            body,
            session_id=session.session_id,
            state=session.state.value,
            revision=session.revision,
        )
        values["semantic_effect_key"] = session.semantic_effect_key
        self._session.execute(insert(SESSIONS).values(**values))

    def save_session(self, session: NormalizationSession, *, expected_revision: int) -> None:
        body = _payload(_SESSION, session)
        result: Any = self._session.execute(
            update(SESSIONS)
            .where(
                SESSIONS.c.organization_id == session.organization_id,
                SESSIONS.c.identity == str(session.session_id),
                SESSIONS.c.revision == expected_revision,
            )
            .values(
                state=session.state.value,
                revision=session.revision,
                checksum=sha256(body).hexdigest(),
                safe_payload=body,
            )
        )
        if result.rowcount != 1:
            raise ValueError("stale session revision")

    def commit_unit(
        self,
        receipt: UnitReceipt,
        checkpoint: NormalizationCheckpointV1,
        session: NormalizationSession,
        *,
        expected_revision: int,
    ) -> None:
        existing = self._row(UNIT_RECEIPTS, receipt.organization_id, receipt.unit_id)
        if existing is not None:
            prior = cast(UnitReceipt, _restore(_UNIT, existing.safe_payload))
            if prior != receipt:
                raise ValueError("unit receipt collision")
            # The unit id binds session, position and content checksum.  A
            # retried step replays committed units; advancing the checkpoint
            # again would derive a different revision for the same checkpoint
            # id and fail the whole step with an identity collision.
            return
        body = _payload(_UNIT, receipt)
        self._session.execute(
            insert(UNIT_RECEIPTS).values(
                **_metadata(
                    receipt.organization_id,
                    receipt.unit_id,
                    body,
                    session_id=receipt.session_id,
                )
            )
        )
        self._put_checkpoint(checkpoint, session.session_id)
        self.save_session(session, expected_revision=expected_revision)

    def _put_checkpoint(self, checkpoint: NormalizationCheckpointV1, session_id: UUID) -> None:
        body = _payload(_CHECKPOINT, checkpoint)
        existing = self._row(CHECKPOINTS, checkpoint.organization_id, str(checkpoint.checkpoint_id))
        if existing is None:
            self._session.execute(
                insert(CHECKPOINTS).values(
                    **_metadata(
                        checkpoint.organization_id,
                        str(checkpoint.checkpoint_id),
                        body,
                        session_id=session_id,
                        state=checkpoint.checkpoint_kind.value,
                        revision=checkpoint.revision,
                    )
                )
            )
        elif existing.checksum != sha256(body).hexdigest():
            raise ValueError("checkpoint identity collision")

    def seal_batch(
        self,
        reference: NormalizationBatchReferenceV1,
        checkpoint: NormalizationCheckpointV1,
        session: NormalizationSession,
        status: bytes,
        *,
        expected_revision: int,
    ) -> None:
        existing = self.get_batch(reference.organization_id, reference.batch_id)
        if existing is not None and existing != reference:
            raise ValueError("batch identity collision")
        if existing is None:
            body = _payload(_BATCH, reference)
            self._session.execute(
                insert(BATCH_RECEIPTS).values(
                    **_metadata(
                        reference.organization_id,
                        str(reference.batch_id),
                        body,
                        session_id=session.session_id,
                        state="SEALED",
                    )
                )
            )
        self._put_checkpoint(checkpoint, session.session_id)
        self.save_session(session, expected_revision=expected_revision)
        self._session.execute(
            insert(STATUS_OUTBOX).values(
                **_metadata(
                    reference.organization_id,
                    f"{reference.batch_id}:status",
                    status,
                    session_id=session.session_id,
                    state="PENDING",
                )
            )
        )

    def put_page(self, page: NormalizationBatchPageV1, *, cursor: str | None = None) -> None:
        if self.get_batch(page.organization_id, page.batch_id) is None:
            raise ValueError("cannot expose page before terminal batch seal")
        identity = f"{page.batch_id}:{cursor or 'ROOT'}"
        body = _payload(_PAGE, page)
        values = _metadata(page.organization_id, identity, body, state="SEALED")
        if self._page_content is not None:
            # Content is checksum-addressed, so a rolled-back transaction only
            # leaves an unreferenced immutable blob behind.
            staging_key, content_checksum, _ = self._page_content.stage(page.organization_id, body)
            content_key = self._page_content.seal(
                page.organization_id, staging_key, content_checksum
            )
            values["safe_payload"] = encode_page_reference(content_key, content_checksum)
        self._session.execute(
            delete(BATCH_PAGES).where(
                BATCH_PAGES.c.organization_id == page.organization_id,
                BATCH_PAGES.c.identity == identity,
            )
        )
        self._session.execute(insert(BATCH_PAGES).values(**values))

    def _page_body(self, organization_id: str, row: Any) -> bytes:
        payload = cast(bytes | None, row.safe_payload)
        if payload is None:
            raise ValueError("L2-M04-DURABLE-PAYLOAD-MISSING")
        reference = decode_page_reference(bytes(payload))
        if reference is None:
            return bytes(payload)
        if self._page_content is None:
            raise ValueError("L2-M04-PAGE-CONTENT-STORE-UNAVAILABLE")
        content_key, content_checksum = reference
        with self._page_content.open(organization_id, content_key) as stream:
            body = stream.read()
        digest = sha256(body).hexdigest()
        if digest != content_checksum or digest != row.checksum:
            raise ValueError("L2-M04-CONTENT-CHECKSUM-MISMATCH")
        return body

    def count_batch_pages(self, organization_id: str, batch_id: UUID) -> int:
        prefix = f"{batch_id}:"
        return int(
            self._session.execute(
                select(func.count())
                .select_from(BATCH_PAGES)
                .where(
                    BATCH_PAGES.c.organization_id == organization_id,
                    BATCH_PAGES.c.identity.startswith(prefix, autoescape=True),
                )
            ).scalar_one()
        )

    def get_batch(
        self, organization_id: str, batch_id: UUID
    ) -> NormalizationBatchReferenceV1 | None:
        row = self._row(BATCH_RECEIPTS, organization_id, str(batch_id))
        return (
            None
            if row is None
            else cast(NormalizationBatchReferenceV1, _restore(_BATCH, row.safe_payload))
        )

    def get_batches(
        self, organization_id: str, batch_ids: tuple[UUID, ...]
    ) -> dict[UUID, NormalizationBatchReferenceV1]:
        """Sealed batch references of several artifacts in one round trip."""
        if not batch_ids:
            return {}
        rows = self._session.execute(
            select(BATCH_RECEIPTS).where(
                BATCH_RECEIPTS.c.organization_id == organization_id,
                BATCH_RECEIPTS.c.identity.in_([str(batch_id) for batch_id in batch_ids]),
            )
        ).mappings()
        return {
            UUID(str(row["identity"])): cast(
                NormalizationBatchReferenceV1, _restore(_BATCH, row["safe_payload"])
            )
            for row in rows
        }

    def read_page(
        self, request: NormalizationBatchReadRequestV1
    ) -> NormalizationBatchPageV1 | None:
        batch = self.get_batch(request.organization_id, request.batch_id)
        if batch is None or batch.root_checksum != request.root_checksum:
            return None
        identity = f"{request.batch_id}:{request.cursor or 'ROOT'}"
        row = self._row(BATCH_PAGES, request.organization_id, identity)
        return (
            None
            if row is None
            else cast(
                NormalizationBatchPageV1,
                _restore(_PAGE, self._page_body(request.organization_id, row)),
            )
        )

    def put_evidence(self, evidence: NormalizationEvidence) -> None:
        rows: tuple[tuple[Any, TypeAdapter[Any], str, object], ...] = (
            tuple((TRANSFORMATION_EVENTS, _EVENT, item.event_id, item) for item in evidence.events)
            + tuple(
                (LINEAGE_EDGES, _EDGE, sha256(_payload(_EDGE, item)).hexdigest(), item)
                for item in evidence.edges
            )
            + tuple(
                (VALIDATION_OBSERVATIONS, _OBSERVATION, item.observation_id, item)
                for item in evidence.observations
            )
        )
        grouped: dict[Any, list[dict[str, Any]]] = {}
        for table, adapter, identity, item in rows:
            body = _payload(adapter, item)
            metadata = _metadata(
                evidence.organization_id,
                identity,
                body,
                session_id=evidence.session_id,
            )
            if table is VALIDATION_OBSERVATIONS:
                metadata.update(
                    run_id=str(evidence.run_id),
                    source_id=evidence.source_id,
                    asset_id=evidence.asset_id,
                    severity=str(cast(ValidationObservationV1, item).severity),
                )
            grouped.setdefault(table, []).append(metadata)
        for table, values in grouped.items():
            self._insert_immutable_rows(table, values)
        for group in evidence.duplicate_groups:
            body = TypeAdapter(DuplicateEvidence).dump_json(group)
            existing = self._row(DUPLICATE_GROUPS, evidence.organization_id, group.group_id)
            if existing is None:
                self._session.execute(
                    insert(DUPLICATE_GROUPS).values(
                        **_metadata(
                            evidence.organization_id,
                            group.group_id,
                            body,
                            session_id=evidence.session_id,
                            state="CANDIDATE",
                        )
                    )
                )
            elif existing.checksum != sha256(body).hexdigest():
                raise ValueError("duplicate group identity collision")
            for member_id in group.member_ids:
                # group and member ids are both SHA-256 hex; joined they exceed
                # the 128-character identity column, so the row identity is the
                # digest of the pair and the pair itself is the payload.
                member_body = f"{group.group_id}:{member_id}".encode()
                member_identity = duplicate_member_identity(group.group_id, member_id)
                if self._row(DUPLICATE_MEMBERS, evidence.organization_id, member_identity) is None:
                    self._session.execute(
                        insert(DUPLICATE_MEMBERS).values(
                            **_metadata(
                                evidence.organization_id,
                                member_identity,
                                member_body,
                                session_id=evidence.session_id,
                                state="CANDIDATE",
                            )
                        )
                    )
        for rejected in evidence.rejected_records:
            body = TypeAdapter(RejectedRecordEvidence).dump_json(rejected)
            existing = self._row(REJECTED_RECORDS, evidence.organization_id, rejected.record_id)
            if existing is None:
                self._session.execute(
                    insert(REJECTED_RECORDS).values(
                        **_metadata(
                            evidence.organization_id,
                            rejected.record_id,
                            body,
                            session_id=evidence.session_id,
                            state="REJECTED",
                        )
                    )
                )
            elif existing.checksum != sha256(body).hexdigest():
                raise ValueError("rejected record identity collision")

    def resolve_output_version(
        self, organization_id: str, lineage_key: str, policy_binding_digest: str
    ) -> tuple[int, str | None]:
        return self.resolve_output_versions(
            organization_id, {lineage_key: lineage_key}, policy_binding_digest
        )[lineage_key]

    def resolve_output_versions(
        self,
        organization_id: str,
        lineage_keys: Mapping[str, str],
        policy_binding_digest: str,
    ) -> dict[str, tuple[int, str | None]]:
        requested = frozenset(lineage_keys.values())
        rows = (
            self._session.execute(
                select(OUTPUTS).where(
                    OUTPUTS.c.organization_id == organization_id,
                    OUTPUTS.c.lineage_key.in_(requested),
                )
            )
            .mappings()
            .all()
        )
        histories: dict[str, list[OutputVersionReceipt]] = {
            lineage_key: [] for lineage_key in requested
        }
        for row in rows:
            item = cast(OutputVersionReceipt, _restore(_OUTPUT_VERSION, row.safe_payload))
            if item.lineage_key in requested:
                histories[item.lineage_key].append(item)
        resolved: dict[str, tuple[int, str | None]] = {}
        for record_id, lineage_key in lineage_keys.items():
            history = sorted(histories[lineage_key], key=lambda item: item.output_version)
            matching = next(
                (
                    item
                    for item in reversed(history)
                    if item.policy_binding_digest == policy_binding_digest
                ),
                None,
            )
            resolved[record_id] = (
                (matching.output_version, matching.predecessor_output_id)
                if matching is not None
                else (
                    (1, None)
                    if not history
                    else (history[-1].output_version + 1, history[-1].output_id)
                )
            )
        return resolved

    def put_output_version(self, receipt: OutputVersionReceipt) -> None:
        self.put_output_versions((receipt,))

    def put_output_versions(self, receipts: Sequence[OutputVersionReceipt]) -> None:
        values: list[dict[str, Any]] = []
        for receipt in receipts:
            body = _payload(_OUTPUT_VERSION, receipt)
            values.append(
                {
                    **_metadata(
                        receipt.organization_id,
                        f"{receipt.output_id}:{receipt.output_version}",
                        body,
                        state="CURRENT",
                        revision=receipt.output_version,
                    ),
                    "lineage_key": receipt.lineage_key,
                    "policy_binding_digest": receipt.policy_binding_digest,
                    "output_id": receipt.output_id,
                    "output_version": receipt.output_version,
                }
            )
        self._insert_immutable_rows(OUTPUTS, values)


__all__ = [
    "PAGE_CONTENT_REFERENCE_PREFIX",
    "InMemoryNormalizationStore",
    "SqlNormalizationStore",
    "decode_page_reference",
    "encode_page_reference",
]
