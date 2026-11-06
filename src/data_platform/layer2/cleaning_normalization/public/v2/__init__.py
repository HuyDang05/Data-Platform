"""L2-M04 additive V2 public contracts."""

from .evidence import (
    DocumentEvidenceLocatorV1,
    EvidenceReadRequestV1,
    EvidenceReadResponseV1,
    EvidenceSliceV1,
    EvidenceSupportRole,
    RecordEvidenceLocatorV1,
)
from .outputs import NormalizationBatchPageV2, NormalizationBatchReferenceV2, OutputKindCountV2
from .reader import (
    EvidenceReaderV1,
    NormalizationBatchReaderV2,
    NormalizationBatchReadRequestV2,
    NormalizationBatchReferenceResolverV2,
    NormalizationBatchResolveRequestV2,
)

__all__ = [
    "DocumentEvidenceLocatorV1",
    "EvidenceReadRequestV1",
    "EvidenceReadResponseV1",
    "EvidenceReaderV1",
    "EvidenceSliceV1",
    "EvidenceSupportRole",
    "NormalizationBatchPageV2",
    "NormalizationBatchReadRequestV2",
    "NormalizationBatchReaderV2",
    "NormalizationBatchReferenceResolverV2",
    "NormalizationBatchReferenceV2",
    "NormalizationBatchResolveRequestV2",
    "OutputKindCountV2",
    "RecordEvidenceLocatorV1",
]
