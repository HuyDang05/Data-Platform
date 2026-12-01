"""Read, preserve and durably commit exactly one MongoDB page."""

import hashlib
import json
from dataclasses import replace

from data_platform.layer2_processing.m02_ingestion.application.models import (
    IngestionResult,
)
from data_platform.layer2_processing.m02_ingestion.domain import (
    BatchReceipt,
    Checkpoint,
    CompletePage,
    RecordIndex,
)
from data_platform.layer2_processing.m02_ingestion.domain.canonicalization import (
    canonical_value,
)
from data_platform.layer2_processing.m02_ingestion.domain.drift import detect_drift
from data_platform.layer2_processing.m02_ingestion.domain.errors import (
    BindingError,
)
from data_platform.layer2_processing.m02_ingestion.domain.identifiers import (
    batch_id,
    checkpoint_checksum,
    content_key,
    cursor_digest,
    record_checksum,
    record_id,
    semantic_batch_key,
)
from data_platform.layer2_processing.m02_ingestion.domain.observations import (
    ReadObservation,
)
from data_platform.layer2_processing.m02_ingestion.ports import (
    Clock,
    IdGenerator,
    IngestionPolicyResolver,
    PublishedStructuredAssetReader,
    RawContentStore,
    UnitOfWorkFactory,
)


class IngestNextBatch:
    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        reader: PublishedStructuredAssetReader,
        content: RawContentStore,
        policies: IngestionPolicyResolver,
        clock: Clock,
        ids: IdGenerator,
    ) -> None:
        self._uow_factory = uow_factory
        self._reader = reader
        self._content = content
        self._policies = policies
        self._clock = clock
        self._ids = ids

    def __call__(self, organization_id: str, session_id: object) -> IngestionResult:
        with self._uow_factory() as uow:
            session = uow.store.get_session(organization_id, session_id)  # type: ignore[arg-type]
            if session is None:
                raise BindingError("L2-M02-NOT-FOUND")
            binding = uow.store.get_binding(organization_id, session.session_id)
            if binding is None:
                raise BindingError("L2-M02-NOT-FOUND")
            checkpoint = uow.store.get_checkpoint(organization_id, session.session_id)
        now = self._clock.now()
        if now >= session.deadline_at:
            raise BindingError("L2-M02-DEADLINE-EXCEEDED")
        policy = self._policies.resolve("m02", session.read_policy_version)
        cursor = checkpoint.cursor if checkpoint is not None else None
        input_digest = cursor_digest(cursor)
        semantic_key = semantic_batch_key(
            session.semantic_effect_key,
            session.source_binding_digest,
            policy.version,
            policy.ordering_version,
            input_digest,
        )
        with self._uow_factory() as uow:
            prior = uow.store.get_batch_by_semantic_key(organization_id, semantic_key)
            if prior is not None:
                if prior.session_id != session.session_id:
                    raise BindingError("L2-M02-CROSS-SESSION-BATCH-CONFLICT")
                prior_checkpoint = uow.store.get_checkpoint(organization_id, prior.session_id)
                if prior_checkpoint is None:
                    raise BindingError("L2-M02-CHECKPOINT-NOT-FOUND")
                return IngestionResult(
                    session.session_id,
                    prior.batch_reference_id,
                    prior_checkpoint.checkpoint_reference_id,
                    prior.batch_reference_id,
                    True,
                    prior.next_cursor_digest == cursor_digest(None),
                )
        page = self._reader.read_page(binding, policy, cursor=cursor)
        CompletePage(
            page.batch_id,
            page.raw_bson_bytes,
            len(page.records),
            page.next_cursor,
            page.provider_checksum,
            page.source_observed_at,
            page.complete,
        ).validate(max_records=policy.max_records, max_raw_bytes=policy.max_raw_bytes)
        checkpoint_reference_id = self._ids.new()
        batch_reference_id = self._ids.new()
        observed_identity = f"{page.observation_mode}:{page.observation_boundary}"
        record_pairs: list[tuple[str, str]] = []
        encoded_records: list[dict[str, object]] = []
        indexes: list[RecordIndex] = []
        for item in page.records:
            typed_id = item.document.field("_id")
            identity = record_id(session.source_binding_digest, typed_id)
            checksum = record_checksum(
                session.source_binding_digest,
                item.document,
                observed_identity,
            )
            record_pairs.append((identity, checksum))
            body: dict[str, object] = {
                "schema_version": "1.0",
                "message_type": "RAW_ENVELOPE",
                "organization_id": organization_id,
                "run_id": str(session.run_id),
                "step_run_id": str(session.step_run_id),
                "snapshot_id": str(session.snapshot_id),
                "command_id": str(session.command_id),
                "semantic_effect_key": session.semantic_effect_key,
                "fencing_token": session.current_fencing_token,
                "source_binding": {
                    "source_id": str(binding.source_id),
                    "config_version_id": str(binding.config_version_id),
                    "manifest_id": str(binding.manifest_id),
                    "manifest_version": binding.manifest_version,
                    "reference_id": str(binding.reference_id),
                    "asset_id": binding.asset_id,
                    "adapter_pin": {
                        "adapter_key": binding.adapter.key,
                        "adapter_version": binding.adapter.version,
                        "adapter_checksum": binding.adapter.checksum,
                    },
                },
                "provider": {
                    "provider": "MONGODB_ATLAS",
                    "provider_asset_id": binding.provider_asset_id,
                    "provider_version": binding.provider_version,
                    "observation_mode": page.observation_mode,
                    "observation_boundary": page.observation_boundary,
                },
                "record_id": identity,
                "typed_id": canonical_value(typed_id),
                "raw_document": canonical_value(item.document),
                "record_checksum": checksum,
                "checksum_algorithm": "L2-M02-RAW-RECORD-SHA256-V1",
                "batch_sequence": session.current_checkpoint_sequence + 1,
                "input_cursor_digest": input_digest,
                "source_checkpoint_reference_id": str(checkpoint_reference_id),
                "source_observed_at": page.source_observed_at.isoformat(),
                "ingested_at": now.isoformat(),
            }
            encoded_records.append(body)
        next_digest = cursor_digest(page.next_cursor)
        identity = batch_id(semantic_key, record_pairs, next_digest)
        for body in encoded_records:
            body["batch_id"] = identity
        offset = 0
        for item, body, (record_identity, checksum) in zip(
            page.records, encoded_records, record_pairs, strict=True
        ):
            encoded = json.dumps(
                body, sort_keys=True, separators=(",", ":"), ensure_ascii=False
            ).encode()
            indexes.append(
                RecordIndex(
                    item.ordinal,
                    record_identity,
                    checksum,
                    hashlib.sha256(
                        json.dumps(
                            canonical_value(item.document.field("_id")), sort_keys=True
                        ).encode()
                    ).hexdigest(),
                    offset,
                    len(encoded),
                )
            )
            offset += len(encoded)
        payload = json.dumps(
            {
                "format_version": "M02-RAW-BATCH-1",
                "batch_id": identity,
                "records": encoded_records,
            },
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        ).encode()
        if len(payload) > policy.max_batch_bytes:
            raise BindingError("L2-M02-PAYLOAD-LIMIT")
        checksum = hashlib.sha256(payload).hexdigest()
        key = content_key(payload)
        staged = self._content.stage(organization_id, key, payload)
        if staged.checksum != checksum:
            raise BindingError("L2-M02-CONTENT-CHECKSUM-MISMATCH")
        sequence = session.current_checkpoint_sequence + 1
        receipt = BatchReceipt(
            organization_id,
            batch_reference_id,
            session.session_id,
            sequence,
            semantic_key,
            identity,
            input_digest,
            next_digest,
            key,
            checksum,
            "M02-RAW-BATCH-1",
            len(page.records),
            page.raw_bson_bytes,
            len(payload),
            page.source_observed_at,
            page.source_observed_at,
            now,
        ).commit(at=now)
        next_checkpoint = Checkpoint(
            organization_id,
            checkpoint_reference_id,
            session.session_id,
            sequence,
            checkpoint.checkpoint_reference_id if checkpoint else None,
            page.next_cursor,
            next_digest,
            session.source_binding_digest,
            batch_reference_id,
            page.next_cursor is None,
            checkpoint_checksum(
                session.source_binding_digest, sequence, page.next_cursor, identity
            ),
            now,
        )
        read = ReadObservation(
            organization_id,
            batch_reference_id,
            binding.provider_version,
            session.source_binding_digest,
            page.observation_mode,
            page.observation_boundary,
            page.source_observed_at,
            len(page.records),
            page.raw_bson_bytes,
            policy.version,
        )
        drifts = detect_drift(
            tuple(item.document for item in page.records),
            None,
            limit=policy.max_drift_observations,
        )
        next_state = "SUCCEEDED" if page.next_cursor is None else "READING"
        changed = replace(
            session,
            state=next_state,
            current_checkpoint_sequence=sequence,
            revision=session.revision + 1,
            terminal_at=now if next_state == "SUCCEEDED" else None,
        )
        status_payload = json.dumps(
            {
                "batch_reference_id": str(batch_reference_id),
                "checkpoint_reference_id": str(checkpoint_reference_id),
                "artifact_checksum": checksum,
                "terminal": page.next_cursor is None,
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
        with self._uow_factory() as uow:
            uow.store.commit_batch(
                changed,
                receipt,
                tuple(indexes),
                next_checkpoint,
                read,
                drifts,
                status_payload,
                expected_revision=session.revision,
            )
            uow.commit()
        return IngestionResult(
            session.session_id,
            batch_reference_id,
            checkpoint_reference_id,
            batch_reference_id,
            False,
            page.next_cursor is None,
        )


__all__ = ["IngestNextBatch"]
