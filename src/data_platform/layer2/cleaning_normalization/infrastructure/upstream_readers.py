"""Adapters over M02/M03 owner-public resolvers and strict readers."""

from data_platform.layer2.document_extraction.public.v1 import (
    DocumentExtractionBatchReaderV1,
    DocumentExtractionBatchReadRequestV1,
    DocumentExtractionBatchReferenceResolverV1,
    DocumentExtractionBatchReferenceV1,
    DocumentExtractionBatchResolveRequestV1,
    DocumentExtractionPageV1,
)
from data_platform.layer2.nosql_ingestion.public.v1 import (
    RawEnvelopeBatchReaderV1,
    RawEnvelopeBatchReadRequestV1,
    RawEnvelopeBatchReferenceResolverV1,
    RawEnvelopeBatchReferenceV1,
    RawEnvelopeBatchResolveRequestV1,
    RawEnvelopeBatchV1,
)


class PublicUpstreamReaders:
    def __init__(
        self,
        *,
        raw_resolver: RawEnvelopeBatchReferenceResolverV1,
        raw_reader: RawEnvelopeBatchReaderV1,
        document_resolver: DocumentExtractionBatchReferenceResolverV1,
        document_reader: DocumentExtractionBatchReaderV1,
    ) -> None:
        self.raw_resolver = raw_resolver
        self.raw_reader = raw_reader
        self.document_resolver = document_resolver
        self.document_reader = document_reader

    def resolve_raw(self, request: RawEnvelopeBatchResolveRequestV1) -> RawEnvelopeBatchReferenceV1:
        return self.raw_resolver.resolve_reference(request)

    def read_raw(self, request: RawEnvelopeBatchReadRequestV1) -> RawEnvelopeBatchV1:
        return self.raw_reader.read_batch(request)

    def resolve_document(
        self, request: DocumentExtractionBatchResolveRequestV1
    ) -> DocumentExtractionBatchReferenceV1:
        return self.document_resolver.resolve_reference(request)

    def read_document(
        self, request: DocumentExtractionBatchReadRequestV1
    ) -> DocumentExtractionPageV1:
        return self.document_reader.read_page(request)


__all__ = ["PublicUpstreamReaders"]
