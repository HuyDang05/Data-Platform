"""Durable complete-only M03 artifact projection used by downstream modules."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from pydantic import TypeAdapter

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


class LocalDocumentArtifactStore:
    """Atomic local projection; bodies never pass through M01 messages or logs."""

    def __init__(self, root: Path) -> None:
        self._root = root.resolve()
        self._root.mkdir(parents=True, exist_ok=True)

    def _path(self, organization_id: str, artifact_id: object) -> Path:
        if not organization_id or any(value in organization_id for value in ("..", "/", "\\")):
            raise ValueError("L2-M03-ORGANIZATION-INVALID")
        return self._root / organization_id / f"{artifact_id}.json"

    def _unit_path(self, organization_id: str, unit_id: str) -> Path:
        return self._path(organization_id, f"unit-{unit_id}")

    def stage_unit(
        self, organization_id: str, unit_id: str, elements: tuple[DocumentElement, ...]
    ) -> None:
        path = self._unit_path(organization_id, unit_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        encoded = canonical_json(elements)
        if path.exists():
            if path.read_bytes() != encoded:
                raise ValueError("L2-M03-UNIT-CONTENT-CONFLICT")
            return
        temporary = path.with_suffix(f".{os.getpid()}.tmp")
        with temporary.open("wb") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(path)

    def read_unit(self, organization_id: str, unit_id: str) -> tuple[DocumentElement, ...]:
        path = self._unit_path(organization_id, unit_id)
        if not path.is_file():
            raise ValueError("L2-M03-UNIT-CONTENT-NOT-FOUND")
        return TypeAdapter(tuple[DocumentElement, ...]).validate_json(path.read_bytes())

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
        path = self._path(reference.organization_id, reference.artifact.artifact_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "reference": reference.model_dump(mode="json"),
            "document": document.model_dump(mode="json"),
            "elements": [item.model_dump(mode="json") for item in elements],
        }
        encoded = canonical_json(payload)
        temporary = path.with_suffix(f".{os.getpid()}.tmp")
        with temporary.open("wb") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        if path.exists():
            if hashlib.sha256(path.read_bytes()).digest() != hashlib.sha256(encoded).digest():
                temporary.unlink(missing_ok=True)
                raise ValueError("L2-M03-ARTIFACT-CONFLICT")
            temporary.unlink(missing_ok=True)
            return
        temporary.replace(path)

    def _load(
        self, organization_id: str, artifact_id: object
    ) -> tuple[
        DocumentExtractionBatchReferenceV1,
        DocumentVersionV1,
        tuple[DocumentElementV1, ...],
    ]:
        path = self._path(organization_id, artifact_id)
        if not path.is_file():
            raise ValueError("L2-M03-NOT-FOUND")
        payload = json.loads(path.read_bytes())
        return (
            DocumentExtractionBatchReferenceV1.model_validate(payload["reference"]),
            DocumentVersionV1.model_validate(payload["document"]),
            tuple(DocumentElementV1.model_validate(item) for item in payload["elements"]),
        )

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
            selected = selected[:-1]
            rendered = rendered[:-1]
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
            page_checksum=hashlib.sha256(canonical_json(material)).hexdigest(),
        )


__all__ = ["LocalDocumentArtifactStore"]
