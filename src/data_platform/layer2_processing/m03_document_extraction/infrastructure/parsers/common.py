"""Shared deterministic parser element construction."""

from __future__ import annotations

import hashlib
from dataclasses import asdict

from data_platform.layer2_processing.m03_document_extraction.domain import (
    Citation,
    DocumentElement,
    canonical_json,
)
from data_platform.layer2_processing.m03_document_extraction.domain.citations import (
    CitationLocation,
)
from data_platform.layer2_processing.m03_document_extraction.domain.identifiers import (
    element_id,
    locator_id,
)


def make_element(
    *,
    document_version_id: str,
    raw_file_sha256: str,
    provider_version: str,
    kind: str,
    reading_order: int,
    format_ordinal: int,
    text: str | None,
    location: CitationLocation,
    parent_element_id: str | None = None,
) -> DocumentElement:
    element_material = {
        "document_version_id": document_version_id,
        "kind": kind,
        "reading_order": reading_order,
        "format_ordinal": format_ordinal,
        "text": text,
        "parent_element_id": parent_element_id,
    }
    identity = element_id(element_material)
    locator = locator_id(
        {
            "document_version_id": document_version_id,
            "element_id": identity,
            "raw_file_sha256": raw_file_sha256,
            "provider_version": provider_version,
            "location": asdict(location),
        }
    )
    citation = Citation(
        locator_id=locator,
        document_version_id=document_version_id,
        element_id=identity,
        raw_file_sha256=raw_file_sha256,
        provider_version=provider_version,
        location=location,
    )
    checksum = hashlib.sha256(
        canonical_json({**element_material, "citation": asdict(citation)})
    ).hexdigest()
    return DocumentElement(
        document_version_id=document_version_id,
        element_id=identity,
        kind=kind,  # type: ignore[arg-type]
        reading_order=reading_order,
        format_ordinal=format_ordinal,
        citation=citation,
        element_checksum=checksum,
        text=text,
        parent_element_id=parent_element_id,
    )


__all__ = ["make_element"]
