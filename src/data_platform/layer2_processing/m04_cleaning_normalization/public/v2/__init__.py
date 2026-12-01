"""L2-M04 additive V2 public contracts."""

from .evidence import (
    AvailableSourceValueV1,
    DocumentEvidenceLocatorV1,
    EvidenceReadRequestV1,
    EvidenceReadResponseV1,
    EvidenceSliceV1,
    EvidenceSupportRole,
    ProviderSourceMetadataV1,
    RecordEvidenceLocatorV1,
    SourceFieldAvailabilityV1,
)
from .outputs import (
    CuratedOutputBindingV2,
    DocumentLocatorBindingV2,
    FieldClassificationBindingV2,
    NormalizationBatchPageV2,
    NormalizationBatchReferenceV2,
    OutputKindCountV2,
)
from .reader import (
    EvidenceReaderV1,
    NormalizationBatchReaderV2,
    NormalizationBatchReadRequestV2,
    NormalizationBatchReferenceResolverV2,
    NormalizationBatchResolveRequestV2,
)

__all__ = [
    "AvailableSourceValueV1",
    "CuratedOutputBindingV2",
    "DocumentEvidenceLocatorV1",
    "DocumentLocatorBindingV2",
    "EvidenceReadRequestV1",
    "EvidenceReadResponseV1",
    "EvidenceReaderV1",
    "EvidenceSliceV1",
    "EvidenceSupportRole",
    "FieldClassificationBindingV2",
    "NormalizationBatchPageV2",
    "NormalizationBatchReadRequestV2",
    "NormalizationBatchReaderV2",
    "NormalizationBatchReferenceResolverV2",
    "NormalizationBatchReferenceV2",
    "NormalizationBatchResolveRequestV2",
    "OutputKindCountV2",
    "ProviderSourceMetadataV1",
    "RecordEvidenceLocatorV1",
    "SourceFieldAvailabilityV1",
]
