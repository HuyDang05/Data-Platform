"""Public-only upstream resolver and reader ports."""

from typing import Protocol

from data_platform.layer2_processing.m02_ingestion.public.v1 import (
    RawEnvelopeBatchReaderV1,
    RawEnvelopeBatchReferenceResolverV1,
)
from data_platform.layer2_processing.m03_document_extraction.public.v1 import (
    DocumentExtractionBatchReaderV1,
    DocumentExtractionBatchReferenceResolverV1,
)


class UpstreamNormalizationInputs(Protocol):
    raw_resolver: RawEnvelopeBatchReferenceResolverV1
    raw_reader: RawEnvelopeBatchReaderV1
    document_resolver: DocumentExtractionBatchReferenceResolverV1
    document_reader: DocumentExtractionBatchReaderV1


__all__ = ["UpstreamNormalizationInputs"]
