"""Internal application commands and results."""

from dataclasses import dataclass

from data_platform.layer2_processing.m04_cleaning_normalization.public.v2 import (
    EvidenceSliceV1,
    NormalizationBatchReferenceV2,
)
from data_platform.layer2_processing.m05_entity_resolution.public.v2 import (
    EntityResolutionBatchReferenceV2,
)
from data_platform.layer2_processing.m06_semantic_enrichment.domain.confidence import (
    Confidence,
    Disposition,
)
from data_platform.layer2_processing.m06_semantic_enrichment.domain.subjects import (
    ExactSubject,
    SemanticValue,
)
from data_platform.layer2_processing.m06_semantic_enrichment.ports.policies import (
    ModelProfile,
    RegistryBinding,
)
from data_platform.layer2_processing.m06_semantic_enrichment.public.v1 import SemanticExecutionMode


@dataclass(frozen=True, slots=True)
class ResolvedSemanticInput:
    organization_id: str
    run_id: str
    step_id: str
    generation: int
    input_root: str
    normalization: NormalizationBatchReferenceV2
    entity_resolution: EntityResolutionBatchReferenceV2 | None
    context: RegistryBinding
    policy: RegistryBinding
    schema: RegistryBinding
    mode: SemanticExecutionMode
    model_profile: ModelProfile | None


@dataclass(frozen=True, slots=True)
class CandidateProposal:
    candidate_id: str
    subject: ExactSubject
    semantic_key: str
    schema_code: str
    taxonomy_code: str
    value: SemanticValue
    evidence: tuple[EvidenceSliceV1, ...]
    confidence: Confidence
    generator_kind: str
    protected_payload_ref: str | None = None


@dataclass(frozen=True, slots=True)
class CandidateDecision:
    candidate: CandidateProposal
    disposition: Disposition
    reason_codes: tuple[str, ...]
    support_coverage_bp: int


@dataclass(frozen=True, slots=True)
class WorkResult:
    state: str
    object_id: str | None = None
    root: str | None = None
    reason_code: str | None = None


__all__ = [
    "CandidateDecision",
    "CandidateProposal",
    "ResolvedSemanticInput",
    "WorkResult",
]
