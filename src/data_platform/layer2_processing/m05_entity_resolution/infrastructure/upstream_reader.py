from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    NormalizationBatchPageV1,
    NormalizationBatchReaderV1,
    NormalizationBatchReadRequestV1,
    NormalizationBatchReferenceResolverV1,
    NormalizationBatchReferenceV1,
    NormalizationBatchResolveRequestV1,
)


class M04UpstreamAdapter:
    def __init__(
        self,
        resolver: NormalizationBatchReferenceResolverV1,
        reader: NormalizationBatchReaderV1,
    ) -> None:
        self.resolver, self.reader = resolver, reader

    def resolve(self, request: NormalizationBatchResolveRequestV1) -> NormalizationBatchReferenceV1:
        return self.resolver.resolve(request)

    def read_page(self, request: NormalizationBatchReadRequestV1) -> NormalizationBatchPageV1:
        return self.reader.read_page(request)
