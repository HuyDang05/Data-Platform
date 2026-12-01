from dataclasses import dataclass, field
from pathlib import Path

from data_platform.layer3_storage.m02_vector_index.public.v1 import (
    EvidencePointerV1,
    VectorSearchHitV1,
    VectorSearchRequestV1,
    VectorSearchResponseV1,
)
from data_platform.layer4_access.m04_semantic_retriever.application.ports import VectorSearchRequest
from data_platform.layer4_access.m04_semantic_retriever.domain.values import Modality
from data_platform.layer4_access.m04_semantic_retriever.infrastructure.l3_vector import (
    L3VectorSearchAdapter,
)
from data_platform.layer4_access.m04_semantic_retriever.infrastructure.m02_plan import (
    to_execution_context,
)
from tests.layer4_access.support.semantic_retriever_support import (
    ARTIFACT,
    CITATION,
    MANIFEST,
    B,
    FakePreparation,
    make_request,
)


@dataclass(slots=True)
class FakeL3Port:
    requests: list[VectorSearchRequestV1] = field(default_factory=list)

    def search(self, request: VectorSearchRequestV1) -> VectorSearchResponseV1:
        self.requests.append(request)
        return VectorSearchResponseV1(
            organization_id=request.organization_id,
            correlation_id=request.correlation_id,
            status="OK",
            mode=request.query.mode,
            profile_root=request.profile_root,
            search_path="EXACT",
            hits=(
                VectorSearchHitV1(
                    rank=1,
                    score=0.9,
                    chunk_id="chunk-001",
                    chunk_version=1,
                    artifact_id="artifact-001",
                    artifact_version=3,
                    artifact_checksum=ARTIFACT,
                    manifest_id="manifest-001",
                    manifest_version=4,
                    profile_root=request.profile_root,
                    membership_state="CURRENT",
                    classification="INTERNAL",
                    asset_id="asset-policy",
                    document_id="document-policy",
                    document_type="POLICY",
                    citation=EvidencePointerV1(
                        citation_map_id="citation-001",
                        citation_map_version=2,
                        citation_checksum=CITATION,
                        evidence_reference_ids=("evidence-001",),
                    ),
                ),
            ),
        )


def test_l3_adapter_maps_exact_current_lexical_request_and_hit() -> None:
    public = make_request()
    context, capabilities = to_execution_context(public)
    capability = capabilities[Modality.LEXICAL]
    prepared = FakePreparation().prepare(context.query, capability)
    fake = FakeL3Port()
    outcome = L3VectorSearchAdapter(fake).search(
        VectorSearchRequest(
            context.organization_id,
            context.correlation_id,
            context.authorization,
            context.binding,
            capability.profile_root,
            prepared,
            context.effective_filter,
            50,
            "EXACT",
        )
    )
    sent = fake.requests[0]
    assert sent.visibility.mode == "CURRENT"
    assert sent.visibility.projection_version == 12
    assert sent.query.mode == "LEXICAL"
    assert sent.limit == 50
    assert outcome.candidates[0].metadata.manifest_checksum == MANIFEST
    assert outcome.candidates[0].metadata.citation.citation_checksum == CITATION


def test_l3_adapter_never_sends_raw_query_text() -> None:
    source = Path(
        "src/data_platform/layer4_access/m04_semantic_retriever/infrastructure/l3_vector.py"
    ).read_text(encoding="utf-8")
    assert "query.text" not in source
    assert B not in source
