"""Long-term boundary and executable capability matrix for L2-M03."""

from __future__ import annotations

from enum import StrEnum

from data_platform.layer2_processing.contracts.v1.common import StrictContract

OCR_NOT_AVAILABLE = "L2-M03-OCR-NOT-AVAILABLE"
EXTRACTION_ROUTE_NOT_IMPLEMENTED = "L2-M03-EXTRACTION-ROUTE-NOT-IMPLEMENTED"


class CapabilityStatus(StrEnum):
    IMPLEMENTED = "IMPLEMENTED"
    PLANNED_NOT_IMPLEMENTED = "PLANNED_NOT_IMPLEMENTED"
    UNSUPPORTED = "UNSUPPORTED"


class DocumentCapabilityV1(StrictContract):
    capability: str
    status: CapabilityStatus
    reason_code: str | None = None


CAPABILITIES: tuple[DocumentCapabilityV1, ...] = (
    DocumentCapabilityV1(
        capability="GOOGLE_DRIVE_PUBLISHED_PDF_TEXT", status=CapabilityStatus.IMPLEMENTED
    ),
    DocumentCapabilityV1(
        capability="GOOGLE_DRIVE_PUBLISHED_DOCX", status=CapabilityStatus.IMPLEMENTED
    ),
    DocumentCapabilityV1(
        capability="GOOGLE_DRIVE_PUBLISHED_TXT_UTF8", status=CapabilityStatus.IMPLEMENTED
    ),
    DocumentCapabilityV1(
        capability="PDF_SCANNED_OR_IMAGE_ONLY_OCR",
        status=CapabilityStatus.PLANNED_NOT_IMPLEMENTED,
        reason_code=OCR_NOT_AVAILABLE,
    ),
    DocumentCapabilityV1(
        capability="PDF_MIXED_TEXT_AND_OCR",
        status=CapabilityStatus.PLANNED_NOT_IMPLEMENTED,
        reason_code=OCR_NOT_AVAILABLE,
    ),
    DocumentCapabilityV1(
        capability="IMAGE_EXTRACTION",
        status=CapabilityStatus.PLANNED_NOT_IMPLEMENTED,
        reason_code=EXTRACTION_ROUTE_NOT_IMPLEMENTED,
    ),
    DocumentCapabilityV1(
        capability="GOOGLE_NATIVE_DOCUMENT",
        status=CapabilityStatus.PLANNED_NOT_IMPLEMENTED,
        reason_code=EXTRACTION_ROUTE_NOT_IMPLEMENTED,
    ),
    DocumentCapabilityV1(
        capability="CSV",
        status=CapabilityStatus.PLANNED_NOT_IMPLEMENTED,
        reason_code=EXTRACTION_ROUTE_NOT_IMPLEMENTED,
    ),
    DocumentCapabilityV1(
        capability="SHAREPOINT",
        status=CapabilityStatus.PLANNED_NOT_IMPLEMENTED,
        reason_code=EXTRACTION_ROUTE_NOT_IMPLEMENTED,
    ),
    DocumentCapabilityV1(
        capability="S3",
        status=CapabilityStatus.PLANNED_NOT_IMPLEMENTED,
        reason_code=EXTRACTION_ROUTE_NOT_IMPLEMENTED,
    ),
    DocumentCapabilityV1(
        capability="UNKNOWN_BINARY",
        status=CapabilityStatus.UNSUPPORTED,
        reason_code="L2-M03-UNSUPPORTED-FILE",
    ),
)

__all__ = [
    "CAPABILITIES",
    "EXTRACTION_ROUTE_NOT_IMPLEMENTED",
    "OCR_NOT_AVAILABLE",
    "CapabilityStatus",
    "DocumentCapabilityV1",
]
