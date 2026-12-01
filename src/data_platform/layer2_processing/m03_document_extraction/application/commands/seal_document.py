"""Verify counts/checksums before making a complete document externally visible."""

from __future__ import annotations

import hashlib
from uuid import UUID

from data_platform.layer2_processing.m03_document_extraction.application.models import SealResult
from data_platform.layer2_processing.m03_document_extraction.domain import (
    CompleteDocument,
    canonical_json,
)


def seal_document(document: CompleteDocument, batch_reference_id: UUID) -> SealResult:
    output = hashlib.sha256(canonical_json(document.elements)).hexdigest()
    if output != document.output_checksum:
        raise ValueError("document output checksum mismatch")
    root = hashlib.sha256(
        b"L2-M03-SEALED-ROOT-V1\0"
        + canonical_json(
            {
                "document_version_id": document.document_version_id,
                "output_checksum": document.output_checksum,
                "units": document.units,
            }
        )
    ).hexdigest()
    if root != document.root_checksum:
        raise ValueError("document root checksum mismatch")
    return SealResult(document=document, batch_reference_id=batch_reference_id)


__all__ = ["seal_document"]
