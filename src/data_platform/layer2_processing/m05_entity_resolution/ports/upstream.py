from typing import Protocol

from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    NormalizationBatchPageV1,
    NormalizationBatchReadRequestV1,
    NormalizationBatchReferenceV1,
    NormalizationBatchResolveRequestV1,
)


class UpstreamNormalizationPort(Protocol):
    def resolve(
        self, request: NormalizationBatchResolveRequestV1
    ) -> NormalizationBatchReferenceV1: ...
    def read_page(self, request: NormalizationBatchReadRequestV1) -> NormalizationBatchPageV1: ...
