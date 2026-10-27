"""Explicit M03 worker surface without registration side effects."""

from .registration import DocumentExtractionRegistration, document_extraction_registration
from .tasks import DocumentExtractionTasks

__all__ = [
    "DocumentExtractionRegistration",
    "DocumentExtractionTasks",
    "document_extraction_registration",
]
