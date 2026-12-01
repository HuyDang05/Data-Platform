"""Attach the upstream (pre-M04) source values to projected M04 outputs.

The M04 viewer shows what normalization produced; to judge the transformation
an operator must see the same record *before* M04.  Each normalized record
keeps ``source_record_id`` (the M02 envelope ``record_id``) and the source
JSON pointer of every field; each normalized document element keeps
``source_document_element_id`` (the M03 element id).  This module reads the
upstream artifacts through the M02/M03 public readers only and pairs values
by those identities, never by guessing.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Iterable, Sequence
from typing import Any

from data_platform.layer2_processing.m02_ingestion.public.v1 import (
    BsonValueV1,
    RawEnvelopeBatchReadRequestV1,
    RawEnvelopeBatchResolveRequestV1,
    RawEnvelopeCollectionPageRequestV1,
    RawEnvelopeCollectionResolveRequestV1,
)
from data_platform.layer2_processing.m03_document_extraction.public.v1 import (
    DocumentExtractionBatchReadRequestV1,
    DocumentExtractionBatchResolveRequestV1,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    NormalizedArtifactV1,
    NormalizedOutputV1,
    NormalizedRecordV1,
)

_NUMERIC = {"INT32", "INT64"}


def bson_to_json(value: BsonValueV1 | None) -> Any:
    """Render a typed M02 BSON value as plain JSON for display."""
    if value is None:
        return None
    kind = value.type
    if kind == "DOCUMENT":
        return {entry.key: bson_to_json(entry.value) for entry in value.entries or ()}
    if kind == "ARRAY":
        return [bson_to_json(item) for item in value.values or ()]
    if kind == "NULL":
        return None
    raw = value.value
    if kind == "BOOLEAN":
        return raw if isinstance(raw, bool) else str(raw).lower() == "true"
    if kind in _NUMERIC:
        try:
            return int(str(raw))
        except ValueError:
            return raw
    if kind == "DOUBLE":
        try:
            return float(str(raw))
        except ValueError:
            return raw
    return raw


def bson_pointer(root: BsonValueV1, pointer: str) -> BsonValueV1 | None:
    """Resolve a JSON pointer (``/a/b/0``) inside a typed BSON document."""
    if pointer in {"", "/"}:
        return root
    current: BsonValueV1 | None = root
    for raw_token in pointer.lstrip("/").split("/"):
        token = raw_token.replace("~1", "/").replace("~0", "~")
        if current is None:
            return None
        if current.type == "DOCUMENT":
            current = next(
                (entry.value for entry in current.entries or () if entry.key == token), None
            )
        elif current.type == "ARRAY" and token.isdigit():
            values = current.values or ()
            current = values[int(token)] if int(token) < len(values) else None
        else:
            return None
    return current


def _render(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return value
    if isinstance(value, int | float):
        return str(value)
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _attach(field: dict[str, Any], source: BsonValueV1 | None, available: bool) -> None:
    field["source_present"] = source is not None
    field["source_type"] = None if source is None else source.type
    field["source_value"] = bson_to_json(source)
    if not available:
        field["change"] = None
    elif source is None:
        field["change"] = "ABSENT_IN_SOURCE"
    elif field["state"] != "VALID":
        field["change"] = field["state"]
    elif _render(field["source_value"]) == _render(field["display_value"]):
        field["change"] = "UNCHANGED"
    else:
        field["change"] = "TRANSFORMED"


class UpstreamSourcePreview:
    """Reads M02 raw envelopes and M03 document elements for the M04 viewer."""

    def __init__(self, ingestion: Any | None, documents: Any | None) -> None:
        self._ingestion = ingestion
        self._documents = documents

    def _collection_batches(self, organization_id: str, artifact: Any) -> Iterable[tuple[int, Any]]:
        """Yield (first position, M02 batch descriptor) in collection order."""
        ingestion: Any = self._ingestion
        reference = ingestion.resolve_raw_collection_reference(
            RawEnvelopeCollectionResolveRequestV1(
                organization_id=organization_id, artifact=artifact
            )
        )
        cursor: str | None = None
        offset = 0
        while True:
            page = ingestion.read_raw_collection_page(
                RawEnvelopeCollectionPageRequestV1(
                    organization_id=organization_id,
                    root_reference_id=reference.root_reference_id,
                    root_checksum=reference.ordered_page_root_checksum,
                    cursor=cursor,
                )
            )
            for descriptor in page.pages:
                yield offset, descriptor
                offset += descriptor.record_count
            cursor = page.next_cursor
            if cursor is None:
                return

    def raw_records(
        self,
        organization_id: str,
        artifact: Any,
        record_ids: Sequence[str],
        first_position: int,
    ) -> dict[str, BsonValueV1]:
        """Return raw documents for ``record_ids`` (a window starting at a position)."""
        if self._ingestion is None or not record_ids:
            return {}
        wanted = set(record_ids)
        if artifact.artifact_kind == "RAW_ENVELOPE_BATCH":
            reference = self._ingestion.resolve_raw_batch_reference(
                RawEnvelopeBatchResolveRequestV1(organization_id=organization_id, artifact=artifact)
            )
            batch = self._ingestion.read_raw_batch(
                RawEnvelopeBatchReadRequestV1(
                    organization_id=organization_id,
                    artifact_id=artifact.artifact_id,
                    artifact_checksum=artifact.checksum_sha256,
                    manifest_id=reference.manifest_id,
                    manifest_version=reference.manifest_version,
                    asset_id=reference.asset_id,
                )
            )
            return {
                envelope.record_id: envelope.raw_document
                for envelope in batch.envelopes
                if envelope.record_id in wanted
            }
        # M04 emits outputs in M02 collection order, so only the M02 batches
        # overlapping the requested window are read first; identities are still
        # matched exactly by record id.
        found: dict[str, BsonValueV1] = {}
        last_position = first_position + len(record_ids)
        for start, descriptor in self._collection_batches(organization_id, artifact):
            if start + descriptor.record_count <= first_position and start < last_position:
                continue
            batch = self._ingestion.read_raw_batch(
                RawEnvelopeBatchReadRequestV1(
                    organization_id=organization_id,
                    artifact_id=descriptor.artifact.artifact_id,
                    artifact_checksum=descriptor.batch_checksum,
                    manifest_id=descriptor.manifest_id,
                    manifest_version=descriptor.manifest_version,
                    asset_id=descriptor.asset_id,
                )
            )
            for envelope in batch.envelopes:
                if envelope.record_id in wanted:
                    found[envelope.record_id] = envelope.raw_document
            if len(found) == len(wanted):
                break
        return found

    def document_elements(self, organization_id: str, artifact: Any) -> dict[str, tuple[str, str]]:
        """Return ``element_id -> (kind, extracted text)`` for one M03 batch."""
        if self._documents is None:
            return {}
        reference = self._documents.resolve(
            DocumentExtractionBatchResolveRequestV1(
                organization_id=organization_id, artifact=artifact
            )
        )
        elements: dict[str, tuple[str, str]] = {}
        cursor: str | None = None
        while True:
            page = self._documents.read_page(
                DocumentExtractionBatchReadRequestV1(
                    organization_id=organization_id,
                    artifact_id=artifact.artifact_id,
                    artifact_checksum=artifact.checksum_sha256,
                    manifest_id=reference.manifest_id,
                    manifest_version=reference.manifest_version,
                    asset_id=reference.asset_id,
                    document_version_id=reference.document_version_id,
                    cursor=cursor,
                )
            )
            for element in page.elements:
                elements[element.element_id] = (element.kind, element.text or "")
            cursor = page.next_cursor
            if cursor is None:
                return elements

    def enrich(
        self,
        organization_id: str,
        outputs: Sequence[NormalizedOutputV1],
        projected: list[dict[str, Any]],
        first_position: int,
    ) -> None:
        """Add pre-M04 source values next to every projected field/element."""
        records = [item for item in outputs if isinstance(item, NormalizedRecordV1)]
        raw: dict[str, BsonValueV1] = {}
        if records:
            raw = self.raw_records(
                organization_id,
                records[0].input_binding.artifact,
                [item.source_record_id for item in records],
                first_position,
            )
        for output, view in zip(outputs, projected, strict=True):
            if isinstance(output, NormalizedRecordV1):
                document = raw.get(output.source_record_id)
                view["source_available"] = document is not None
                view["source_document"] = bson_to_json(document)
                for field in view["fields"]:
                    source = (
                        None
                        if document is None or not field["source_paths"]
                        else bson_pointer(document, field["source_paths"][0])
                    )
                    _attach(field, source, document is not None)
            elif isinstance(output, NormalizedArtifactV1):
                elements = self.document_elements(organization_id, output.input_binding.artifact)
                view["source_available"] = bool(elements)
                for element, element_view in zip(output.elements, view["elements"], strict=True):
                    kind, text = elements.get(element.source_document_element_id or "", ("", ""))
                    element_view["source_kind"] = kind or None
                    element_view["source_text"] = text if kind else None
                    element_view["text_changed"] = bool(kind) and text != element_view["text"]
                    element_view["text_change_kind"] = (
                        text_change_kind(text, element_view["text"]) if kind else None
                    )


def text_change_kind(before: str, after: str) -> str | None:
    """Classify how M04 changed a text: whitespace, Unicode form, or content."""
    if before == after:
        return None
    collapsed = re.sub(r"\s+", " ", before).strip()
    if collapsed == after:
        return "WHITESPACE"
    if unicodedata.normalize("NFC", before) == after:
        return "UNICODE"
    if unicodedata.normalize("NFC", collapsed) == after:
        return "UNICODE_AND_WHITESPACE"
    return "CONTENT"


__all__ = ["UpstreamSourcePreview", "bson_pointer", "bson_to_json", "text_change_kind"]
