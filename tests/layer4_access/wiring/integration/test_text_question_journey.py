"""Governed text questions through L4-M01 with the real M02/M04/M07/M08 wiring over scripted ports.

L3-M02 (profile catalog + search) and the L2-M07 query-preparation port are scripted at their
public contracts; everything in Layer 4 is real.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import math
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest

from data_platform.layer2_processing.m07_chunking_embedding.public.v2 import (
    PreparedQueryV2,
    PreparedTermWeightV2,
    QueryPreparationRequestV2,
)
from data_platform.layer3_storage.m02_vector_index.public.v1 import (
    ChunkContentRequestV1,
    ChunkContentResultV1,
    ChunkContentV1,
    ServingProfilesRequestV1,
    ServingProfilesResultV1,
    ServingProfileV1,
    SourceSegmentV1,
    VectorSearchHitV1,
    VectorSearchRequestV1,
    VectorSearchResponseV1,
)
from data_platform.layer3_storage.m04_metadata_lineage.public.v1.head import (
    HeadReadRequestV1,
    HeadReadResultV1,
)
from data_platform.layer4_access.m01_unified_access.application import ExecuteKnowledgeQuery
from data_platform.layer4_access.m01_unified_access.domain.errors import (
    AccessDenied,
    DependencyUnavailable,
)
from data_platform.layer4_access.m01_unified_access.public.v1 import KnowledgeQueryV1
from data_platform.layer4_access.wiring import build_layer4_dependencies

pytestmark = pytest.mark.integration
ORG = "thesis-org"
POLICY_FILE = Path("src/config/layer4/access-policy.json")
# The two scopes the repository policy grants right now (sync_layer4_policy_scopes.py rewrites
# them after a fresh run); which one plays the file run here only matters to the scripted ports.
FILE, MONGO = json.loads(POLICY_FILE.read_text(encoding="utf-8"))["organizations"][0]["grants"][
    "scopes"
]
LEXICAL, DENSE = "1" * 64, "2" * 64
ANALYZER, VOCABULARY = "3" * 64, "4" * 64
MANIFEST_SHA, RECEIPT_SHA = "5" * 64, "6" * 64


def _sha(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


class Heads:
    def execute(self, request: HeadReadRequestV1) -> HeadReadResultV1:
        versions = {"L3-M01": 1, "L3-M02": 1} if request.scope_key == FILE else {"L3-M01": 1}
        return HeadReadResultV1(
            organization_id=ORG,
            scope_key=request.scope_key,
            status="CURRENT",
            manifest_id=f"manifest:{request.scope_key[-4:]}",
            manifest_version=1,
            manifest_checksum=MANIFEST_SHA,
            receipt_id="receipt-1",
            receipt_checksum=RECEIPT_SHA,
            head_token="head-1",  # noqa: S106 - opaque head token fixture
            store_projection_versions=versions,
        )


class Vector:
    def __init__(self) -> None:
        self.searches: list[VectorSearchRequestV1] = []

    def describe(self, request: ServingProfilesRequestV1) -> ServingProfilesResultV1:
        visibility = request.visibility
        return ServingProfilesResultV1(
            organization_id=ORG,
            correlation_id=request.correlation_id,
            status="OK",
            scope_key=visibility.scope_key,
            manifest_id=visibility.manifest_id,
            manifest_version=visibility.manifest_version,
            profiles=(
                ServingProfileV1(
                    kind="LEXICAL",
                    profile_root=LEXICAL,
                    profile_id="lexical-bm25:v1",
                    profile_checksum="7" * 64,
                    dimension=100,
                    vector_count=3,
                    analyzer_root=ANALYZER,
                    vocabulary_root=VOCABULARY,
                ),
                ServingProfileV1(
                    kind="DENSE",
                    profile_root=DENSE,
                    profile_id="dense-bge-m3:v1",
                    profile_checksum="8" * 64,
                    dimension=1024,
                    vector_count=3,
                    model_id="dense-bge-m3:v1",
                ),
            ),
        )

    def search(self, request: VectorSearchRequestV1) -> VectorSearchResponseV1:
        self.searches.append(request)
        chunks = ("chunk-a", "chunk-b") if request.query.mode == "LEXICAL" else ("chunk-a",)
        visibility = request.visibility
        return VectorSearchResponseV1(
            organization_id=ORG,
            correlation_id=request.correlation_id,
            status="OK",
            mode=request.query.mode,
            profile_root=request.profile_root,
            search_path="EXACT",
            eligible_count=len(chunks),
            hits=tuple(
                VectorSearchHitV1(
                    rank=rank,
                    score=1.0 / rank,
                    chunk_id=chunk,
                    chunk_version=1,
                    artifact_id="artifact-chunks",
                    artifact_version=1,
                    artifact_checksum="9" * 64,
                    manifest_id=visibility.manifest_id,
                    manifest_version=visibility.manifest_version,
                    profile_root=request.profile_root,
                    classification="INTERNAL",
                    document_type="CASE_NOTE",
                    citation={
                        "citation_map_id": f"citation:{chunk}",
                        "citation_map_version": 1,
                        "citation_checksum": _sha(chunk),
                        "evidence_reference_ids": [f"evidence:{chunk}"],
                    },
                )
                for rank, chunk in enumerate(chunks, start=1)
            ),
        )


class Preparation:
    def __init__(self, dense_root: str | None = DENSE) -> None:
        self._dense_root = dense_root
        self.requests: list[QueryPreparationRequestV2] = []

    def dense_profile_root(self) -> str | None:
        return self._dense_root

    def prepare(self, request: QueryPreparationRequestV2) -> PreparedQueryV2:
        self.requests.append(request)
        base: dict[str, Any] = {
            "organization_id": request.organization_id,
            "correlation_id": request.correlation_id,
            "modality": request.modality,
            "profile_root": request.expected_profile_root,
        }
        if request.modality == "DENSE":
            value = 1 / math.sqrt(1024)
            return PreparedQueryV2(
                **base, status="PREPARED", model_id="dense-bge-m3:v1", values=(value,) * 1024
            )
        known = "zzqx" not in request.text
        return PreparedQueryV2(
            **base,
            status="PREPARED" if known else "NO_KNOWN_TERMS",
            analyzer_root=request.expected_analyzer_root,
            vocabulary_root=request.expected_vocabulary_root,
            weights=(PreparedTermWeightV2(term_id=7, weight=1.0),) if known else (),
            matched_term_count=1 if known else 0,
        )


def _wiring(preparation: Preparation | None = None) -> tuple[Any, Vector, Preparation]:
    vector, prep = Vector(), preparation or Preparation()
    composition = SimpleNamespace(
        metadata_lineage=SimpleNamespace(
            resolve_serving_head=Heads(), read_lineage=SimpleNamespace(execute=None)
        ),
        curated_store=SimpleNamespace(read=SimpleNamespace(read=None)),
        vector_index=SimpleNamespace(search=vector),
    )
    return build_layer4_dependencies(composition, POLICY_FILE, query_preparation=prep), vector, prep


def _query(text: str, mode: str, scopes: tuple[str, ...] = (FILE,), top_k: int = 5) -> Any:
    return KnowledgeQueryV1.model_validate(
        {
            "request_id": str(uuid4()),
            "organization_id": ORG,
            "purpose": "COMPLAINT_HANDLING",
            "query_mode": mode,
            "text_query": text,
            "scope_keys": list(scopes),
            "snapshot_selector": {"mode": "CURRENT"},
            "top_k": top_k,
            "page_size": 20,
            "deadline": (datetime.now(UTC) + timedelta(seconds=20)).isoformat(),
        }
    )


def _run(query: Any, *roles: str, preparation: Preparation | None = None) -> Any:
    wiring, vector, prep = _wiring(preparation)
    principal = SimpleNamespace(principal_id="agent-1", organization_id=ORG, roles=roles, scopes=())
    credential = SimpleNamespace(state=SimpleNamespace(verified_principal=principal))
    response = asyncio.run(ExecuteKnowledgeQuery(wiring.dependencies).execute(query, credential))
    return response, vector, prep


def test_hybrid_question_fuses_once_and_stays_relevance_only() -> None:
    response, vector, _ = _run(_query("hoàn tiền", "HYBRID"), "support_agent")
    # Similarity proves relevance only (M07 matrix): no factual answer without hydration.
    assert response.status == "INSUFFICIENT_EVIDENCE"
    chunks = [item.payload["chunk_id"] for item in response.results]
    assert sorted(chunks) == ["chunk-a", "chunk-b"]  # chunk-a found by both, fused once
    fused = next(item for item in response.results if item.payload["chunk_id"] == "chunk-a")
    ranking = fused.payload["ranking"]
    assert (
        ranking["lexical_rank"] == 1 and ranking["dense_rank"] == 1 and ranking["fused_rank"] == 1
    )
    assert {item.result_type for item in response.results} == {"CHUNK"}
    assert {item.kind for item in response.evidence} == {"VECTOR"}
    assert sorted(request.query.mode for request in vector.searches) == ["DENSE", "LEXICAL"]
    # Store roles/purpose come from the policy file mapping, never the caller.
    sent = vector.searches[0].authorization
    assert sent.roles == ("retrieval-reader",) and sent.purpose_code == "ANALYTICS_READ"


def test_lexical_question_respects_top_k_and_never_tokenizes_in_layer4() -> None:
    response, vector, prep = _run(_query("hoàn tiền", "LEXICAL", top_k=1), "support_agent")
    assert [item.payload["chunk_id"] for item in response.results] == ["chunk-a"]
    assert [request.modality for request in prep.requests] == ["LEXICAL"]  # prepared once
    assert vector.searches[0].query.weights[0].term_id == 7


def test_unknown_words_are_an_honest_no_match_without_a_store_call() -> None:
    response, vector, _ = _run(_query("zzqx wkpl", "LEXICAL"), "support_agent")
    assert response.status == "NO_MATCH" and not response.results
    assert "L4_M04_LEXICAL_NO_INDEXED_TERMS" in response.warnings
    assert not vector.searches


def test_scope_without_a_text_index_is_reported_not_silently_dropped() -> None:
    response, vector, _ = _run(_query("hoàn tiền", "LEXICAL", (FILE, MONGO)), "support_agent")
    assert "L4_TEXT_INDEX_UNAVAILABLE_FOR_SCOPE" in response.warnings
    assert {request.visibility.scope_key for request in vector.searches} == {FILE}
    with pytest.raises(DependencyUnavailable):
        _run(_query("hoàn tiền", "LEXICAL", (MONGO,)), "support_agent")


def test_dense_is_offered_only_for_the_encoder_composed_here() -> None:
    other_encoder = Preparation(dense_root="f" * 64)
    with pytest.raises(DependencyUnavailable):
        _run(_query("hoàn tiền", "DENSE"), "support_agent", preparation=other_encoder)
    response, vector, _ = _run(
        _query("hoàn tiền", "AUTO"), "support_agent", preparation=other_encoder
    )
    # AUTO with discovery semantics degrades to lexical with the planner's warning.
    assert [request.query.mode for request in vector.searches] == ["LEXICAL"]
    assert response.results


def test_policy_still_fails_closed_for_text() -> None:
    with pytest.raises(AccessDenied):
        _run(_query("hoàn tiền", "LEXICAL"), "guest")


class HydratingVector(Vector):
    """Vector store that also publishes chunk content (L3-M02 ``ChunkContentPortV1``)."""

    QUOTE = "Khách yêu cầu hoàn tiền vì giao sai cỡ"

    def read_content(self, request: ChunkContentRequestV1) -> ChunkContentResultV1:
        items = []
        for key in request.chunks:
            # chunk-b answers with another citation map: it must stay pointer-only.
            checksum = key.citation_checksum if key.chunk_id == "chunk-a" else "0" * 64
            items.append(
                ChunkContentV1(
                    chunk_id=key.chunk_id,
                    chunk_version=key.chunk_version,
                    artifact_id="artifact-chunks",
                    artifact_version=1,
                    classification="INTERNAL",
                    text_checksum="a" * 64,
                    rendered_length_cp=200,
                    citation_map_id=f"citation:{key.chunk_id}",
                    citation_map_version=1,
                    citation_checksum=checksum,
                    segments=(
                        SourceSegmentV1(
                            start_cp=40,
                            end_cp_exclusive=40 + len(self.QUOTE),
                            kind="SOURCE",
                            source_span_ref="element-7",
                            text=self.QUOTE,
                        ),
                    ),
                )
            )
        return ChunkContentResultV1(
            organization_id=ORG,
            correlation_id=request.correlation_id,
            status="OK",
            items=tuple(items),
        )


def test_hydrated_chunk_is_quoted_verbatim_with_span_citations() -> None:
    vector = HydratingVector()
    composition = SimpleNamespace(
        metadata_lineage=SimpleNamespace(
            resolve_serving_head=Heads(), read_lineage=SimpleNamespace(execute=None)
        ),
        curated_store=SimpleNamespace(read=SimpleNamespace(read=None)),
        vector_index=SimpleNamespace(search=vector),
    )
    wiring = build_layer4_dependencies(composition, POLICY_FILE, query_preparation=Preparation())
    principal = SimpleNamespace(
        principal_id="agent-1", organization_id=ORG, roles=("support_agent",), scopes=()
    )
    credential = SimpleNamespace(state=SimpleNamespace(verified_principal=principal))
    response = asyncio.run(
        ExecuteKnowledgeQuery(wiring.dependencies).execute(
            _query("hoàn tiền", "LEXICAL"), credential
        )
    )
    # A quotation is supported, but its page locator is not published: a narrower answer.
    assert response.status == "PARTIAL"
    by_chunk = {item.payload["chunk_id"]: item for item in response.results}
    quoted = by_chunk["chunk-a"]
    assert quoted.payload["claim_kind"] == "DOCUMENT_STATEMENT"
    assert quoted.payload["statement"] == HydratingVector.QUOTE
    assert quoted.payload["hydration_status"] == "HYDRATED"
    assert quoted.payload["gap_codes"] == ["SOURCE_PAGE_LOCATOR_UNAVAILABLE"]
    citation = next(item for item in response.citations if item.citation_id in quoted.citation_ids)
    assert citation.locator_type == "SPAN"
    assert citation.locator == {
        "document_id": "chunk:chunk-a@1",
        "start": 40,
        "end": 40 + len(HydratingVector.QUOTE),
        "offset_unit": "UNICODE_CODE_POINT",
    }
    # Content bound to another citation map is never attached.
    assert by_chunk["chunk-b"].payload["claim_kind"] == "SEMANTIC_RELEVANCE"
    assert by_chunk["chunk-b"].payload["hydration_status"] == "POINTER_ONLY"
    assert not by_chunk["chunk-b"].citation_ids
