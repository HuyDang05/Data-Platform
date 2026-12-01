"""Seal the complete ordered result of one ingestion session exactly once."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from uuid import NAMESPACE_URL, UUID, uuid5

from data_platform.layer2_processing.m02_ingestion.domain import CollectionRoot
from data_platform.layer2_processing.m02_ingestion.domain.errors import (
    BindingError,
)
from data_platform.layer2_processing.m02_ingestion.ports import UnitOfWorkFactory


class TerminalizeCollection:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    def __call__(self, organization_id: str, session_id: UUID, *, now: datetime) -> CollectionRoot:
        with self._uow_factory() as uow:
            prior = uow.store.get_collection_by_session(organization_id, session_id)
            if prior is not None:
                if not prior.visible:
                    raise BindingError("L2-M02-COLLECTION-NOT-SEALED")
                return prior
            session = uow.store.get_session(organization_id, session_id)
            binding = uow.store.get_binding(organization_id, session_id)
            checkpoint = uow.store.get_checkpoint(organization_id, session_id)
            pages = uow.store.list_batches(organization_id, session_id)
            if session is None or binding is None or checkpoint is None:
                raise BindingError("L2-M02-NOT-FOUND")
            if session.state != "SUCCEEDED" or not checkpoint.is_terminal:
                raise BindingError("L2-M02-COLLECTION-INCOMPLETE")
            expected = tuple(range(1, len(pages) + 1))
            if tuple(page.sequence for page in pages) != expected:
                raise BindingError("L2-M02-COLLECTION-SEQUENCE-GAP")
            if any(not page.visible for page in pages):
                raise BindingError("L2-M02-COLLECTION-PAGE-NOT-VISIBLE")
            material = {
                "format_version": "M02-RAW-COLLECTION-1",
                "binding": {
                    "organization_id": organization_id,
                    "run_id": str(session.run_id),
                    "step_run_id": str(session.step_run_id),
                    "source_id": str(binding.source_id),
                    "config_version_id": str(binding.config_version_id),
                    "manifest_id": str(binding.manifest_id),
                    "manifest_version": binding.manifest_version,
                    "reference_id": str(binding.reference_id),
                    "asset_id": binding.asset_id,
                    "session_id": str(session_id),
                },
                "pages": [
                    {
                        "sequence": page.sequence,
                        "artifact_id": str(page.batch_reference_id),
                        "checksum": page.content_checksum,
                        "record_count": page.record_count,
                        "canonical_size_bytes": page.canonical_bytes,
                    }
                    for page in pages
                ],
                "total_record_count": sum(page.record_count for page in pages),
                "total_canonical_size_bytes": sum(page.canonical_bytes for page in pages),
            }
            encoded = json.dumps(
                material, sort_keys=True, separators=(",", ":"), ensure_ascii=False
            ).encode()
            checksum = hashlib.sha256(b"L2-M02-COLLECTION-ROOT-V1\0" + encoded).hexdigest()
            root = CollectionRoot(
                organization_id=organization_id,
                root_reference_id=uuid5(NAMESPACE_URL, f"m02-collection:{checksum}"),
                session_id=session_id,
                root_checksum=checksum,
                page_count=len(pages),
                total_record_count=material["total_record_count"],  # type: ignore[arg-type]
                total_canonical_size_bytes=material[  # type: ignore[arg-type]
                    "total_canonical_size_bytes"
                ],
                first_page_sequence=pages[0].sequence if pages else None,
                last_page_sequence=pages[-1].sequence if pages else None,
                source_observed_from=pages[0].source_observed_from if pages else None,
                source_observed_to=pages[-1].source_observed_to if pages else None,
                terminal_checkpoint_reference_id=checkpoint.checkpoint_reference_id,
                sealed_at=now,
            )
            uow.store.seal_collection(root, pages)
            uow.commit()
            return root


__all__ = ["TerminalizeCollection"]
