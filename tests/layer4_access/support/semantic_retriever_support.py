"""Reusable deterministic fixtures for L4-M04 tests."""

from __future__ import annotations

from dataclasses import dataclass, field

from data_platform.layer4_access.m04_semantic_retriever.application.ports import (
    PreparationCapability,
    PreparedDenseQuery,
    PreparedLexicalQuery,
    SearchStatus,
    VectorSearchOutcome,
    VectorSearchRequest,
)
from data_platform.layer4_access.m04_semantic_retriever.domain.candidates import (
    CandidateIdentity,
    CandidateMetadata,
    ModalityCandidate,
)
from data_platform.layer4_access.m04_semantic_retriever.domain.values import (
    Classification,
    EvidencePointer,
    Modality,
    QueryData,
    SearchPath,
    TermWeight,
)
from data_platform.layer4_access.m04_semantic_retriever.public.v1 import SemanticExecutionRequestV1

A = "a" * 64
B = "b" * 64
C = "c" * 64
D = "d" * 64
E = "e" * 64
F = "f" * 64
P = "1" * 64
ANALYZER = "2" * 64
VOCAB = "3" * 64
PREPROCESSING = "4" * 64
ARTIFACT = "5" * 64
CITATION = "6" * 64
MANIFEST = D
PROFILE = A


def make_request(
    mode: str = "LEXICAL",
    *,
    proof_state: str = "SUPPORTED_PRE_RANK",
    capability_state: str = "AVAILABLE",
    deadline_ms: int = 1200,
    retries: int = 1,
) -> SemanticExecutionRequestV1:
    modalities = ("LEXICAL", "DENSE") if mode == "HYBRID" else (mode,)
    branches = []
    capabilities = []
    for modality in modalities:
        branches.append(
            {
                "step_id": f"step-{modality.lower()}",
                "modality": modality,
                "necessity": "REQUIRED",
                "on_failure": "FAIL_PLAN",
                "profile_root": PROFILE,
            }
        )
        capability = {
            "modality": modality,
            "state": capability_state,
            "producer": {"id": f"{modality.lower()}-prep", "version": "1.0", "checksum": P},
            "profile_root": PROFILE,
        }
        if modality == "LEXICAL":
            capability.update({"analyzer_root": ANALYZER, "vocabulary_root": VOCAB})
        else:
            capability.update(
                {
                    "model_id": "BAAI/bge-m3",
                    "model_revision": "locked-revision",
                    "preprocessing_fingerprint": PREPROCESSING,
                    "dimension": 1024,
                }
            )
        capabilities.append(capability)
    return SemanticExecutionRequestV1.model_validate(
        {
            "request_id": "request-001",
            "correlation_id": "correlation-001",
            "organization_id": "org-acme",
            "plan_id": "plan-001",
            "selected_mode": mode,
            "branches": branches,
            "query": {"text": "return policy", "query_checksum": B},
            "authorization": {
                "principal_id": "principal-001",
                "organization_id": "org-acme",
                "roles": ["KNOWLEDGE_READER"],
                "purpose_code": "SUPPORT_CASE",
                "policy": {"id": "policy", "version": "7", "checksum": C},
                "permitted_scope_keys": ["support"],
                "obligation_codes": ["CLASSIFICATION_ALLOWLIST"],
            },
            "binding": {
                "mode": "CURRENT",
                "binding_ref": "binding-001",
                "organization_id": "org-acme",
                "scope_key": "support",
                "manifest_id": "manifest-001",
                "manifest_version": 4,
                "manifest_checksum": MANIFEST,
                "receipt_id": "receipt-001",
                "receipt_checksum": E,
                "projection_version": 12,
            },
            "effective_filter": {
                "document_types": ["POLICY"],
                "classifications": ["INTERNAL"],
            },
            "filter_proofs": [
                {
                    "dimension": "DOCUMENT_TYPE",
                    "state": proof_state,
                    "producer_contract_checksum": F,
                },
                {
                    "dimension": "CLASSIFICATION",
                    "state": proof_state,
                    "producer_contract_checksum": F,
                },
            ],
            "preparation_capabilities": capabilities,
            "budget": {
                "candidate_depth": 50,
                "top_k": 10,
                "remaining_deadline_ms": deadline_ms,
                "max_transient_retries": retries,
                "requested_path": "EXACT",
            },
            "planner_warning_codes": [],
        }
    )


def make_candidate(
    modality: Modality,
    *,
    rank: int = 1,
    score: float = 0.9,
    chunk_id: str = "chunk-001",
    profile_root: str = PROFILE,
) -> ModalityCandidate:
    return ModalityCandidate(
        CandidateIdentity("org-acme", "support", "manifest-001", 4, profile_root, chunk_id, 1),
        CandidateMetadata(
            MANIFEST,
            "artifact-001",
            3,
            ARTIFACT,
            "CURRENT",
            Classification.INTERNAL,
            EvidencePointer("citation-001", 2, CITATION, ("evidence-001",)),
            "asset-policy",
            "document-policy",
            "POLICY",
        ),
        modality,
        rank,
        score,
        SearchPath.EXACT,
    )


@dataclass(slots=True)
class FakePreparation:
    calls: list[tuple[QueryData, PreparationCapability]] = field(default_factory=list)
    fail: Exception | None = None

    def prepare(
        self, query: QueryData, capability: PreparationCapability
    ) -> PreparedLexicalQuery | PreparedDenseQuery:
        self.calls.append((query, capability))
        if self.fail is not None:
            raise self.fail
        if capability.modality is Modality.LEXICAL:
            return PreparedLexicalQuery(
                capability.producer,
                str(capability.analyzer_root),
                str(capability.vocabulary_root),
                capability.profile_root,
                query.checksum,
                (TermWeight(1, 1.5), TermWeight(7, 0.5)),
            )
        values = (1.0,) + (0.0,) * 1023
        return PreparedDenseQuery(
            capability.producer,
            str(capability.model_id),
            str(capability.model_revision),
            str(capability.preprocessing_fingerprint),
            capability.profile_root,
            query.checksum,
            values,
        )


@dataclass(slots=True)
class FakeSearch:
    calls: list[VectorSearchRequest] = field(default_factory=list)
    status: SearchStatus = SearchStatus.OK
    empty: bool = False

    def search(self, request: VectorSearchRequest) -> VectorSearchOutcome:
        self.calls.append(request)
        modality = (
            Modality.LEXICAL if isinstance(request.query, PreparedLexicalQuery) else Modality.DENSE
        )
        candidates = (
            () if self.empty or self.status is not SearchStatus.OK else (make_candidate(modality),)
        )
        return VectorSearchOutcome(
            self.status,
            modality,
            request.profile_root,
            SearchPath.EXACT,
            candidates,
            None if self.status is SearchStatus.OK else "L3-M02-NOT-READY",
            False,
        )


@dataclass(slots=True)
class FakeClock:
    value: int = 0

    def now_ms(self) -> int:
        return self.value


@dataclass(slots=True)
class FakeCancellation:
    value: bool = False

    def cancelled(self) -> bool:
        return self.value


@dataclass(slots=True)
class CaptureTelemetry:
    events: list[dict[str, str | int | bool]] = field(default_factory=list)

    def record(self, values: dict[str, str | int | bool]) -> None:
        self.events.append(dict(values))


__all__ = [
    "ANALYZER",
    "ARTIFACT",
    "CITATION",
    "MANIFEST",
    "PREPROCESSING",
    "PROFILE",
    "VOCAB",
    "A",
    "B",
    "C",
    "CaptureTelemetry",
    "D",
    "E",
    "F",
    "FakeCancellation",
    "FakeClock",
    "FakePreparation",
    "FakeSearch",
    "P",
    "make_candidate",
    "make_request",
]
