"""Bounded structural inspection of PDF streams without content extraction."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import BinaryIO

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from data_platform.layer1.domain.metadata import PdfProperties, ValidationStatus

_PDF_HEADER = re.compile(rb"%PDF-([0-9]+\.[0-9]+)")
_MAX_DOCUMENT_PROPERTY = 1024


@dataclass(frozen=True, slots=True)
class PdfInspection:
    validation_status: ValidationStatus
    detected_media_type: str | None
    properties: PdfProperties


def _safe_property(value: object) -> str | None:
    if value is None:
        return None
    rendered = str(value).replace("\x00", "").strip()
    return rendered[:_MAX_DOCUMENT_PROPERTY] or None


def inspect_pdf(stream: BinaryIO) -> PdfInspection:
    """Inspect header, encryption, page tree and safe document properties only."""
    stream.seek(0)
    header = stream.read(1024)
    match = _PDF_HEADER.search(header)
    if match is None:
        stream.seek(0)
        return PdfInspection(
            validation_status=ValidationStatus.INVALID,
            detected_media_type=None,
            properties=PdfProperties(
                format_version=None,
                page_count=None,
                encrypted=False,
                corrupted=False,
            ),
        )
    version = match.group(1).decode("ascii")
    stream.seek(0)
    try:
        reader = PdfReader(stream, strict=False)
        if reader.is_encrypted:
            return PdfInspection(
                validation_status=ValidationStatus.ENCRYPTED,
                detected_media_type="application/pdf",
                properties=PdfProperties(
                    format_version=version,
                    page_count=None,
                    encrypted=True,
                    corrupted=False,
                ),
            )
        metadata = reader.metadata
        return PdfInspection(
            validation_status=ValidationStatus.VALID,
            detected_media_type="application/pdf",
            properties=PdfProperties(
                format_version=version,
                page_count=len(reader.pages),
                encrypted=False,
                corrupted=False,
                title=_safe_property(metadata.title if metadata is not None else None),
                author=_safe_property(metadata.author if metadata is not None else None),
            ),
        )
    except OSError:
        return PdfInspection(
            validation_status=ValidationStatus.UNREADABLE,
            detected_media_type="application/pdf",
            properties=PdfProperties(
                format_version=version,
                page_count=None,
                encrypted=False,
                corrupted=False,
            ),
        )
    except (PdfReadError, EOFError, ValueError, TypeError):
        return PdfInspection(
            validation_status=ValidationStatus.CORRUPTED,
            detected_media_type="application/pdf",
            properties=PdfProperties(
                format_version=version,
                page_count=None,
                encrypted=False,
                corrupted=True,
            ),
        )
    finally:
        stream.seek(0)
