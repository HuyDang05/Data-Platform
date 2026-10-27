"""Framework-free L2-M03 domain surface."""

from .bindings import ExtractionBinding
from .canonicalization import (
    CANONICALIZATION_VERSION,
    canonical_json,
    canonical_utc,
    fixed_coordinate,
)
from .checkpoints import CheckpointPosition, ExtractionCheckpoint
from .citations import Citation, DocxCitation, PdfCitation, TxtCitation
from .documents import CompleteDocument, DocumentElement, ParserUnitReceipt
from .errors import ExtractionError
from .observations import ExtractionObservation
from .parser_units import ParserUnitInput, ParserUnitResult, inert_text
from .policy import ExtractionPolicy, route, signature_format
from .raw_files import RawFileReceipt
from .sessions import ExtractionSession

__all__ = [
    "CANONICALIZATION_VERSION",
    "CheckpointPosition",
    "Citation",
    "CompleteDocument",
    "DocumentElement",
    "DocxCitation",
    "ExtractionBinding",
    "ExtractionCheckpoint",
    "ExtractionError",
    "ExtractionObservation",
    "ExtractionPolicy",
    "ExtractionSession",
    "ParserUnitInput",
    "ParserUnitReceipt",
    "ParserUnitResult",
    "PdfCitation",
    "RawFileReceipt",
    "TxtCitation",
    "canonical_json",
    "canonical_utc",
    "fixed_coordinate",
    "inert_text",
    "route",
    "signature_format",
]
