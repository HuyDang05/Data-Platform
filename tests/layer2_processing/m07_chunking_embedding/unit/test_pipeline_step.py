from __future__ import annotations

import math
from collections.abc import Sequence

import pytest

from data_platform.layer2_processing.m07_chunking_embedding.public.v1.chunks import (
    ChunkCitationMapV1,
    DocumentChunkV1,
)
from data_platform.layer2_processing.m07_chunking_embedding.public.v1.pipeline import (
    ChunkSearchRequestV1,
)
from tests.layer2_processing.m07_chunking_embedding.unit.pipeline_fixtures import (
    ORG,
    FakeDocument,
    runtime_for,
    step_command,
)

SIZE_NOTE = [
    "Tiếp nhận hồ sơ QH-TKT-2026-000026 của khách QH-CUST-000026.",
    "Khách muốn đổi sang cỡ khác vì cỡ hiện tại không phù hợp.",
    "Đơn liên quan QH-ORD-2026-000097, liên hệ 0912 345 678 hoặc linh.mai@example.com.",
    "-----",
    "Hai nguồn chưa thống nhất về ngày giao hàng.",
]
COD_NOTE = [
    "Tiếp nhận hồ sơ QH-TKT-2026-000040.",
    "Kế toán đối soát tiền thu hộ với đối tác vận chuyển.",
    "Số tiền COD thực nhận thấp hơn số tiền trên đơn QH-ORD-2026-000140.",
]


def _documents() -> list[FakeDocument]:
    return [
        FakeDocument(
            1,
            SIZE_NOTE,
            "asset-size",
            topics=[("SIZE_EXCHANGE", "ACCEPTED"), ("REFUND", "REVIEW_REQUIRED")],
        ),
        FakeDocument(2, COD_NOTE, "asset-cod", topics=[("COD_RECONCILIATION", "ACCEPTED")]),
    ]


def _chunks(uow: object, organization_id: str = ORG) -> dict[str, dict]:
    store = uow.store  # type: ignore[attr-defined]
    return store.list_prefixed("chunks", organization_id, "")


@pytest.mark.unit
def test_step_builds_semantic_text_chunks_with_exact_citations() -> None:
    documents = _documents()
    runtime, _, uow = runtime_for(documents)

    result = runtime.execute(step_command(runtime, documents[0]))

    assert result.created and result.chunk_count == 1 and result.excluded_count == 1
    (row,) = _chunks(uow).values()
    text = row["text"]
    # Context header from accepted M06 results only; review-required never leaks.
    assert text.startswith("[Ngữ cảnh đã kiểm chứng]\nLoại tài liệu: Ghi chú hồ sơ xử lý")
    assert "Chủ đề: Đổi cỡ sản phẩm" in text
    assert "Nhận định: Hai nguồn chưa thống nhất" in text
    assert "Hoàn tiền" not in text
    # Sensitive values are masked in the chunk text; the codes stay searchable.
    assert "0912 345 678" not in text and "linh.mai@example.com" not in text
    assert "[ẨN]" in text and "QH-ORD-2026-000097" in text
    # Contracts validate and every non-generated character is cited.
    chunk = DocumentChunkV1.model_validate(row["chunk"])
    citations = ChunkCitationMapV1.model_validate(row["citation_map"])
    assert chunk.chunk_set_id == str(result.chunk_set_id)
    assert chunk.under_min_reason == "DOCUMENT_TOO_SHORT"
    assert len(chunk.semantic_dependency_refs) == 3
    assert {segment.kind.value for segment in citations.segments} == {
        "GENERATED_LABEL",
        "GENERATED_SEPARATOR",
        "SOURCE",
        "MASK_TOKEN",
    }
    assert row["stats"]["source_coverage_bp"] == 10_000
    for segment in citations.segments:
        if segment.kind.value == "SOURCE":
            assert segment.source_span_ref is not None
    lines = row["lines"]
    assert [line["line_number"] for line in lines] == [1, 2, 3, 5]
    for line in lines:
        assert text[line["render_start"] : line["render_end"]] == line["text"]


@pytest.mark.unit
def test_low_value_line_is_excluded_with_reason() -> None:
    documents = _documents()
    runtime, _, _ = runtime_for(documents)
    result = runtime.execute(step_command(runtime, documents[0]))

    exclusions = runtime.results.exclusions(ORG, str(result.chunk_set_id))
    assert exclusions == [
        {
            "line_number": 4,
            "reason_code": "PUNCTUATION_ONLY",
            "element_id": exclusions[0]["element_id"],
            "character_count": 5,
        }
    ]


@pytest.mark.unit
def test_redelivery_is_idempotent_and_rerun_reproduces_the_same_chunk_set() -> None:
    documents = _documents()
    runtime, upstream, uow = runtime_for(documents)
    first = runtime.execute(step_command(runtime, documents[0], effect="a"))
    reads = upstream.reads

    again = runtime.execute(step_command(runtime, documents[0], effect="a"))
    assert not again.created and again.chunk_set_id == first.chunk_set_id
    assert upstream.reads == reads  # recorded effect: nothing is re-read

    rerun = runtime.execute(step_command(runtime, documents[0], effect="b"))
    assert rerun.created
    assert (rerun.chunk_set_id, rerun.collection_root) == (
        first.chunk_set_id,
        first.collection_root,
    )
    assert len(_chunks(uow)) == 1


@pytest.mark.unit
def test_long_document_is_split_within_budget_with_overlap() -> None:
    lines = [
        f"Dòng {index}: nhân viên ghi nhận trao đổi với khách về đơn hàng số {index} "
        "và trạng thái giao hàng hiện tại của đối tác vận chuyển."
        for index in range(120)
    ]
    document = FakeDocument(3, lines, "asset-long", topics=[("WRONG_ITEM", "ACCEPTED")])
    runtime, _, uow = runtime_for([document])

    result = runtime.execute(step_command(runtime, document))

    rows = sorted(_chunks(uow).values(), key=lambda row: row["chunk"]["ordinal"])
    assert result.chunk_count == len(rows) > 3
    for row in rows:
        assert row["chunk"]["token_count"] <= 700
        assert row["text"].startswith("[Ngữ cảnh đã kiểm chứng]")
    for row in rows[1:]:
        assert row["lines"][0]["role"] == "OVERLAP"
    primary = [
        line["line_number"] for row in rows for line in row["lines"] if line["role"] == "PRIMARY"
    ]
    assert primary == list(range(1, 121))  # every line exactly once as primary content
    assert all(row["chunk"]["under_min_reason"] is None for row in rows[:-1])


@pytest.mark.unit
def test_lexical_embedding_set_is_pinned_and_reproducible() -> None:
    documents = _documents()
    runtime, _, uow = runtime_for(documents)
    for document in documents:
        runtime.execute(step_command(runtime, document))

    built = runtime.build_embedding_sets(ORG)
    again = runtime.build_embedding_sets(ORG)

    lexical = built["lexical"]
    assert lexical["execution_kind"] == "LEXICAL"
    assert lexical["representation"] == "SPARSE_BM25"
    assert lexical["vector_count"] == 2
    assert again["lexical"]["embedding_set_id"] == lexical["embedding_set_id"]
    assert again["lexical"]["profile_fingerprint"] == lexical["profile_fingerprint"]
    store = uow.store
    profile = store.get("descriptors", ORG, f"lexical-profile:{lexical['profile_fingerprint']}")
    assert profile["document_count"] == 2 and profile["terms"] == sorted(profile["terms"])


@pytest.mark.unit
def test_lexical_search_uses_synonyms_aliases_and_accent_free_queries() -> None:
    documents = _documents()
    runtime, _, _ = runtime_for(documents)
    for document in documents:
        runtime.execute(step_command(runtime, document))
    runtime.build_embedding_sets(ORG)

    def top(query: str) -> str:
        result = runtime.search(ChunkSearchRequestV1(organization_id=ORG, query=query))
        assert result.hits, query
        chunk = runtime.results.chunks(ORG, [result.hits[0].chunk_id])[result.hits[0].chunk_id]
        return str(chunk["document"]["asset_id"])

    assert top("khách muốn đổi size") == "asset-size"  # synonym: đổi size = đổi cỡ
    assert top("doi co") == "asset-size"  # no diacritics
    assert top("QH-ORD-0000097") == "asset-size"  # alias of QH-ORD-2026-000097
    assert top("tiền thu hộ COD") == "asset-cod"
    unavailable = runtime.search(ChunkSearchRequestV1(organization_id=ORG, query="x", mode="DENSE"))
    assert unavailable.reason == "DENSE_PROFILE_NOT_CONFIGURED" and not unavailable.hits


class _FakeDense:
    profile_id = "test-dense"
    fingerprint = "d" * 64
    dimension = 8
    execution_kind = "TEST_FAKE"

    def _vector(self, text: str) -> list[float]:
        values = [0.0] * self.dimension
        for word in text.lower().split():
            values[sum(map(ord, word)) % self.dimension] += 1.0
        norm = math.sqrt(sum(value * value for value in values)) or 1.0
        return [value / norm + 1e-6 for value in values]

    def encode_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._vector(text) for text in texts]

    def encode_query(self, text: str) -> list[float]:
        return self._vector(text)


@pytest.mark.unit
def test_dense_and_hybrid_modes_when_a_dense_profile_is_composed() -> None:
    documents = _documents()
    runtime, _, uow = runtime_for(documents, dense=_FakeDense())
    for document in documents:
        runtime.execute(step_command(runtime, document))
    built = runtime.build_embedding_sets(ORG)

    assert built["dense"]["representation"] == "DENSE_FLOAT32_L2"
    assert built["dense"]["vector_count"] == 2
    hybrid = runtime.search(
        ChunkSearchRequestV1(organization_id=ORG, query="tiền thu hộ COD", mode="HYBRID")
    )
    assert set(hybrid.available_modes) == {"LEXICAL", "DENSE", "HYBRID"}
    assert hybrid.hits and hybrid.hits[0].lexical_score is not None
    assert all(hit.dense_score is not None for hit in hybrid.hits)
    # Cached document vectors are reused for identical chunk text.
    assert uow.store.count("cache", ORG) == 2
