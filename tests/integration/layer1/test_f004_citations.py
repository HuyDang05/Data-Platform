"""Resolve gold citations for PDF, DOCX, Markdown and duplicate provenance."""

from __future__ import annotations

from hashlib import sha256
from uuid import UUID, uuid4

import pytest

from data_platform.layer1.application.ports.document_content import DocumentContent
from data_platform.layer1.application.ports.embedding_index import DisabledEmbeddingIndex
from data_platform.layer1.application.use_cases.retrieve_context import RetrieveContext
from data_platform.layer1.contracts.v4.context import EvidenceReference, RetrieveContextRequest
from data_platform.layer1.domain.citation import (
    CitationInvalidReason,
    LocationKind,
    resolve_citation,
)
from data_platform.layer1.domain.document_index import DocumentChunk
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.test_f004_indexing import (
    NOW,
    TENANT,
    _asset,
    _executor,
    _metadata,
    _Repo,
    _running,
    _Version,
)
from integration.layer1.test_f004_retrieval import _index_corpus, _RetrieveUnit, _table


def _chunk_for_evidence(unit: _RetrieveUnit, chunk_id: UUID) -> DocumentChunk:
    for item in unit.persisted:
        for chunk in item["chunks"]:
            if chunk.id == chunk_id:
                return chunk
    raise AssertionError("chunk missing")


def _resolve(unit: _RetrieveUnit, evidence: EvidenceReference) -> None:
    chunk = _chunk_for_evidence(unit, evidence.chunk_id)
    resolved = resolve_citation(
        document_version_id=chunk.document_version_id,
        expected_document_version_id=evidence.document_version_id,
        location_payload=dict(chunk.location),
        parser_profile=chunk.parser_profile,
        source_text=chunk.text,
        content_checksum_value=evidence.content_checksum,
        excerpt=evidence.excerpt,
    )
    assert resolved.valid is True
    assert resolved.location is not None
    assert resolved.location.kind.value == evidence.location.location_kind


@pytest.mark.integration
def test_citations_resolve_pdf_docx_markdown_and_duplicates() -> None:
    table, metadata = _table("tbl_24", "public", "ERP_DB", "ma_nv")
    unit = _RetrieveUnit({table.id: table}, {table.id: (_Version(1, metadata),)})
    _index_corpus(unit)
    retrieve = RetrieveContext(_Repo(unit), DisabledEmbeddingIndex(), FixedClock(NOW))
    context = AccessContext("f001-test", TENANT, "local-developer", uuid4())

    docx = retrieve.execute(
        RetrieveContextRequest(target_asset_id=table.id, target_asset_version=1, query="ma_nv"),
        context=context,
    )
    hit = next(item for item in docx.evidence if "ma_nv" in item.excerpt)
    assert hit.location.location_kind == "HEADING_BLOCK"
    assert getattr(hit.location, "page_start", None) is None
    _resolve(unit, hit)

    returns_asset, returns_meta = _table("returns", "public", "ERP_DB", "return_id")
    unit.assets[returns_asset.id] = returns_asset
    unit.versions[returns_asset.id] = (_Version(1, returns_meta),)
    pdf = retrieve.execute(
        RetrieveContextRequest(
            target_asset_id=returns_asset.id,
            target_asset_version=1,
            query="Dieu kien doi tra",
        ),
        context=context,
    )
    page = next(item for item in pdf.evidence if "Dieu kien doi tra" in item.excerpt)
    assert page.location.location_kind == "PDF_PAGE"
    assert page.location.page_start >= 1
    _resolve(unit, page)

    customers, customers_meta = _table("customers", "public", "ERP_DB", "customer_id")
    unit.assets[customers.id] = customers
    unit.versions[customers.id] = (_Version(1, customers_meta),)
    markdown = retrieve.execute(
        RetrieveContextRequest(
            target_asset_id=customers.id,
            target_asset_version=1,
            query="Customer 360",
        ),
        context=context,
    )
    heading = next(
        item
        for item in markdown.evidence
        if "Customer 360" in item.excerpt and item.location.location_kind == "HEADING_BLOCK"
    )
    assert heading.location.location_kind == "HEADING_BLOCK"
    assert heading.location.heading_path
    _resolve(unit, heading)

    mismatched = resolve_citation(
        document_version_id=hit.document_version_id,
        expected_document_version_id=hit.document_version_id,
        location_payload={
            "location_kind": "HEADING_BLOCK",
            "heading_path": ["x"],
            "block_ordinal": 0,
        },
        parser_profile="parser.docx-python-docx.v1",
        source_text="ma_nv",
        content_checksum_value=sha256(b"tampered").hexdigest(),
        excerpt="ma_nv",
    )
    assert mismatched.reason is CitationInvalidReason.CHECKSUM_MISMATCH

    marker = "shared_duplicate_phrase_f004"
    payload = f"# Note\n{marker} appears in both files.\n".encode()
    checksum = sha256(payload).hexdigest()
    contents = {}
    for name in ("dup-a.md", "dup-b.md"):
        asset_id = uuid4()
        asset = _asset(asset_id, name)
        unit.assets[asset_id] = asset
        unit.versions[asset_id] = (
            _Version(1, _metadata(name, "text/markdown", checksum)),
        )
        contents[asset_id] = DocumentContent(name, checksum, "text/markdown", payload)
        run, message = _running(asset_id, checksum)
        outcome = _executor(unit, contents).execute(run, message)
        assert outcome.status == "succeeded"

    target, target_meta = _table("notes", "public", "ERP_DB", marker)
    unit.assets[target.id] = target
    unit.versions[target.id] = (_Version(1, target_meta),)
    duplicated = retrieve.execute(
        RetrieveContextRequest(target_asset_id=target.id, target_asset_version=1, query=marker),
        context=context,
    )
    matching = [item for item in duplicated.evidence if marker in item.excerpt]
    documents = {item.document_asset_id for item in matching}
    versions = {item.document_version_id for item in matching}
    assert len(documents) >= 2
    assert len(versions) >= 2
    for item in matching:
        assert item.location.location_kind == "HEADING_BLOCK"
        _resolve(unit, item)
        assert LocationKind.PDF_PAGE.value != item.location.location_kind
