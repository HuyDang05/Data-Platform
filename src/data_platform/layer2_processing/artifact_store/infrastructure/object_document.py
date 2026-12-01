"""Encrypted M03 complete-artifact projection for production-like runtimes."""

from __future__ import annotations

import json
from hashlib import sha256

from pydantic import TypeAdapter

from data_platform.layer2_processing.artifact_store.infrastructure.encryption import EnvelopeCipher
from data_platform.layer2_processing.artifact_store.infrastructure.module_content import (
    _EncryptedBlobs,
)
from data_platform.layer2_processing.artifact_store.infrastructure.storage import ObjectStore
from data_platform.layer2_processing.m03_document_extraction.domain import (
    DocumentElement,
    canonical_json,
)
from data_platform.layer2_processing.m03_document_extraction.public.v1 import (
    DocumentElementV1,
    DocumentExtractionBatchReadRequestV1,
    DocumentExtractionBatchReferenceV1,
    DocumentExtractionBatchResolveRequestV1,
    DocumentExtractionPageV1,
    DocumentVersionV1,
)


class ObjectDocumentArtifactStore:
    """Stores complete M03 projections encrypted in the configured object store."""

    def __init__(self, objects: ObjectStore, cipher: EnvelopeCipher) -> None:
        self.blobs = _EncryptedBlobs(objects, cipher, "m03-public")

    def stage_unit(
        self, organization_id: str, unit_id: str, elements: tuple[DocumentElement, ...]
    ) -> None:
        self._write_once(organization_id, f"unit-{unit_id}", canonical_json(elements))

    def read_unit(self, organization_id: str, unit_id: str) -> tuple[DocumentElement, ...]:
        return TypeAdapter(tuple[DocumentElement, ...]).validate_json(
            self.blobs.get(organization_id, f"unit-{unit_id}")
        )

    def get_reference(
        self, organization_id: str, artifact_id: object
    ) -> DocumentExtractionBatchReferenceV1:
        reference, _, _ = self._load(organization_id, artifact_id)
        return reference

    def seal(
        self,
        reference: DocumentExtractionBatchReferenceV1,
        document: DocumentVersionV1,
        elements: tuple[DocumentElementV1, ...],
    ) -> None:
        payload = canonical_json(
            {
                "reference": reference.model_dump(mode="json"),
                "document": document.model_dump(mode="json"),
                "elements": [item.model_dump(mode="json") for item in elements],
            }
        )
        self._write_once(reference.organization_id, str(reference.artifact.artifact_id), payload)

    def resolve(
        self, request: DocumentExtractionBatchResolveRequestV1
    ) -> DocumentExtractionBatchReferenceV1:
        reference, _, _ = self._load(request.organization_id, request.artifact.artifact_id)
        if reference.artifact != request.artifact:
            raise ValueError("L2-M03-NOT-FOUND")
        return reference

    def read_page(self, request: DocumentExtractionBatchReadRequestV1) -> DocumentExtractionPageV1:
        reference, document, elements = self._load(request.organization_id, request.artifact_id)
        if (
            reference.root_checksum != request.artifact_checksum
            or reference.manifest_id != request.manifest_id
            or reference.manifest_version != request.manifest_version
            or reference.asset_id != request.asset_id
            or reference.document_version_id != request.document_version_id
        ):
            raise ValueError("L2-M03-NOT-FOUND")
        start = int(request.cursor or "0")
        if start < 0 or start >= len(elements):
            raise ValueError("L2-M03-CURSOR-INVALID")
        selected = elements[start : start + request.max_elements]
        rendered = tuple(item.model_dump(mode="json") for item in selected)
        while len(canonical_json(rendered)) > request.max_canonical_bytes and len(selected) > 1:
            selected, rendered = selected[:-1], rendered[:-1]
        size = len(canonical_json(rendered))
        if size > request.max_canonical_bytes:
            raise ValueError("L2-M03-LIMIT-EXCEEDED")
        next_offset = start + len(selected)
        material = {
            "artifact": str(request.artifact_id),
            "root": reference.root_checksum,
            "start": start,
            "elements": [item.element_checksum for item in selected],
        }
        return DocumentExtractionPageV1(
            organization_id=request.organization_id,
            artifact_id=request.artifact_id,
            artifact_checksum=reference.root_checksum,
            document_version_id=document.document_version_id,
            document=document,
            page_sequence=(start // request.max_elements) + 1,
            elements=tuple(selected),
            canonical_size_bytes=size,
            next_cursor=str(next_offset) if next_offset < len(elements) else None,
            page_checksum=sha256(canonical_json(material)).hexdigest(),
        )

    def _write_once(self, organization_id: str, key: str, payload: bytes) -> None:
        if self.blobs.exists(organization_id, key):
            if self.blobs.get(organization_id, key) != payload:
                raise ValueError("L2-M03-ARTIFACT-CONFLICT")
            return
        self.blobs.put(organization_id, key, payload)

    def _load(
        self, organization_id: str, artifact_id: object
    ) -> tuple[
        DocumentExtractionBatchReferenceV1,
        DocumentVersionV1,
        tuple[DocumentElementV1, ...],
    ]:
        try:
            payload = json.loads(self.blobs.get(organization_id, str(artifact_id)))
        except (ValueError, KeyError) as error:
            raise ValueError("L2-M03-NOT-FOUND") from error
        return (
            DocumentExtractionBatchReferenceV1.model_validate(payload["reference"]),
            DocumentVersionV1.model_validate(payload["document"]),
            tuple(DocumentElementV1.model_validate(item) for item in payload["elements"]),
        )


__all__ = ["ObjectDocumentArtifactStore"]
