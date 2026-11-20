"""Regenerate deterministic L3-M02 DRAFT contract examples from the runtime DTOs.

Usage: ``uv run python scripts/l3_m02_contract_examples.py`` (writes
``specs/015-l3-m02-vector-index/contracts/examples/*.json``). Examples are synthetic: no tenant
payload, PII, credential or real vector is included.
"""

from __future__ import annotations

import json
import struct
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from typing import Any

from data_platform.layer3.vector_index.public.v1 import (
    AuthorizationContextV1,
    CurrentVisibilityV1,
    DenseQueryV1,
    DenseVectorItemV1,
    EmbeddingProfileItemV1,
    EvidencePointerV1,
    LexicalQueryV1,
    PinnedManifestVisibilityV1,
    QueryTermWeightV1,
    ReferenceValidationReceiptV1,
    SearchFilterV1,
    VectorChunkItemV1,
    VectorSearchErrorV1,
    VectorSearchHitV1,
    VectorSearchRequestV1,
    VectorSearchResponseV1,
    VectorVisibilityCommandV1,
    VectorVisibilityErrorV1,
    VectorVisibilityResultV1,
    VectorWriteErrorV1,
    VectorWriteRequestV1,
    VectorWriteResultV1,
)

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "specs" / "015-l3-m02-vector-index" / "contracts" / "examples"
AT = datetime(2026, 11, 20, 12, 0, tzinfo=UTC)


def sha(value: str) -> str:
    return sha256(value.encode()).hexdigest()


def _unit_vector() -> tuple[float, ...]:
    return (1.0,) + (0.0,) * 1023


def write_examples() -> dict[str, Any]:
    text = "Khách cần cung cấp mã đơn hàng [EMAIL]."
    text_checksum = sha(text)
    citation = {
        "citation_map_id": "cm-demo",
        "version": 1,
        "checksum": sha("citation"),
        "rendered_text_checksum": text_checksum,
        "rendered_length_cp": len(text),
        "segments": [
            {
                "render_start_cp": 0,
                "render_end_cp_exclusive": len(text),
                "kind": "SOURCE",
                "source_span_ref": {"object_id": "evidence-1"},
            }
        ],
    }
    base: dict[str, Any] = {
        "organization_id": "org-demo",
        "correlation_id": "corr-1",
        "manifest_id": "manifest-1",
        "manifest_version": 1,
        "manifest_checksum": sha("manifest-1"),
        "scope_key": "scope:file-corpus",
        "artifact_version": 1,
        "page_number": 1,
        "idempotency_key": sha("idem-1"),
        "reference_validation_receipt": ReferenceValidationReceiptV1(
            receipt_id="refs-1", receipt_checksum=sha("refs"), reference_set_root=sha("root")
        ),
    }
    chunk_page = VectorWriteRequestV1(
        **base,
        group_kind="CHUNK_SETS",
        artifact_id="chunk-set-1",
        artifact_checksum=sha("chunk-set-root"),
        collection_root=sha("chunk-set-root"),
        artifact_item_count=1,
        page_key="chunk-set-1:v1:p1",
        page_checksum=sha("page-1"),
        expected_item_count=1,
        items=(
            VectorChunkItemV1(
                chunk_id=sha("chunk-1"),
                chunk_version=1,
                chunk_checksum=sha("chunk-1-content"),
                chunk_set_id="chunk-set-1",
                ordinal=0,
                asset_id="asset-1",
                document_id="document-1",
                document_type="POLICY",
                text_masked=text,
                text_checksum=text_checksum,
                citation_map_id="cm-demo",
                citation_map_version=1,
                citation_checksum=sha("citation"),
                citation_map=citation,
                classification="INTERNAL",
                evidence_reference_ids=("evidence-1",),
                source_reference_ids=("asset-1",),
            ),
        ),
    )
    values = _unit_vector()
    dense_page = VectorWriteRequestV1(
        **{**base, "idempotency_key": sha("idem-2")},
        group_kind="EMBEDDING_SETS",
        artifact_id="dense-set-1",
        artifact_checksum=sha("dense-root"),
        collection_root=sha("dense-root"),
        profile_root=sha("dense-profile"),
        artifact_item_count=2,
        page_key="dense-set-1:v1:p1",
        page_checksum=sha("page-2"),
        expected_item_count=2,
        items=(
            EmbeddingProfileItemV1(
                profile_id="bge-m3-cpu-v1",
                profile_root=sha("dense-profile"),
                kind="DENSE",
                representation="DENSE_FLOAT32_L2",
                dimension=1024,
                model_id="bge-m3-cpu-v1",
                execution_kind="REAL_MODEL",
                profile_checksum=sha("dense-profile-checksum"),
            ),
            DenseVectorItemV1(
                chunk_id=sha("chunk-1"),
                chunk_version=1,
                ordinal=0,
                profile_root=sha("dense-profile"),
                row_checksum=sha("row"),
                vector_checksum=sha256(struct.pack("<1024f", *values)).hexdigest(),
                values=values,
            ),
        ),
    )
    result = VectorWriteResultV1(
        organization_id="org-demo",
        correlation_id="corr-1",
        manifest_id="manifest-1",
        manifest_version=1,
        artifact_id="chunk-set-1",
        artifact_version=1,
        page_key="chunk-set-1:v1:p1",
        status="UNCHANGED",
        accepted_count=1,
        inserted_count=0,
        unchanged_count=1,
        rejected_count=0,
        item_root=sha("item-root"),
        page_checksum=sha("page-1"),
        artifact_state="VERIFIED",
        committed_at=AT,
    )
    conflict = result.model_copy(
        update={
            "status": "FAILED",
            "accepted_count": 0,
            "unchanged_count": 0,
            "rejected_count": 1,
            "artifact_state": "FAILED_INTEGRITY",
            "error": VectorWriteErrorV1(
                code="L3-M02-INTEGRITY-CONFLICT", retryable=False, safe_message="rejected"
            ),
        }
    )
    return {
        "chunk_page": chunk_page,
        "dense_page": dense_page,
        "replay": result,
        "checksum_conflict": conflict,
    }


def search_examples() -> dict[str, Any]:
    auth = AuthorizationContextV1(
        principal_id="layer4-planner",
        roles=("retrieval-reader",),
        data_scopes=("scope:file-corpus",),
        purpose_code="RETRIEVAL",
        policy_version="policy-1",
    )
    current = CurrentVisibilityV1(
        scope_key="scope:file-corpus",
        manifest_id="manifest-1",
        manifest_version=1,
        manifest_checksum=sha("manifest-1"),
        receipt_id="receipt-1",
        receipt_checksum=sha("receipt-1"),
        projection_version=1,
    )
    dense = VectorSearchRequestV1(
        organization_id="org-demo",
        correlation_id="corr-2",
        authorization=auth,
        visibility=current,
        profile_root=sha("dense-profile"),
        query=DenseQueryV1(values=_unit_vector()),
        filter=SearchFilterV1(document_types=("POLICY",), classifications=("INTERNAL",)),
        limit=10,
    )
    lexical = VectorSearchRequestV1(
        organization_id="org-demo",
        correlation_id="corr-3",
        authorization=auth.model_copy(update={"roles": ("vector-auditor",)}),
        visibility=PinnedManifestVisibilityV1(
            scope_key="scope:file-corpus",
            manifest_id="manifest-1",
            manifest_version=1,
            manifest_checksum=sha("manifest-1"),
            historical_access_reason="audit replay",
        ),
        profile_root=sha("lexical-profile"),
        query=LexicalQueryV1(
            vocabulary_root=sha("vocabulary"),
            weights=(QueryTermWeightV1(term_id=3, weight=1.0),),
            query_checksum=sha("query"),
        ),
        limit=5,
    )
    hit = VectorSearchHitV1(
        rank=1,
        score=0.91,
        chunk_id=sha("chunk-1"),
        chunk_version=1,
        artifact_id="chunk-set-1",
        artifact_version=1,
        artifact_checksum=sha("chunk-set-root"),
        manifest_id="manifest-1",
        manifest_version=1,
        profile_root=sha("dense-profile"),
        classification="INTERNAL",
        asset_id="asset-1",
        document_id="document-1",
        document_type="POLICY",
        citation=EvidencePointerV1(
            citation_map_id="cm-demo",
            citation_map_version=1,
            citation_checksum=sha("citation"),
            evidence_reference_ids=("evidence-1",),
        ),
    )
    ok = VectorSearchResponseV1(
        organization_id="org-demo",
        correlation_id="corr-2",
        status="OK",
        mode="DENSE",
        profile_root=sha("dense-profile"),
        search_path="EXACT",
        eligible_count=1,
        hits=(hit,),
    )
    denied = VectorSearchResponseV1(
        organization_id="org-demo",
        correlation_id="corr-3",
        status="DENIED",
        mode="LEXICAL",
        profile_root=sha("lexical-profile"),
        search_path="EXACT",
        error=VectorSearchErrorV1(
            code="L3-M02-FORBIDDEN", retryable=False, safe_message="vector search rejected"
        ),
    )
    return {"dense": dense, "lexical_pinned": lexical, "ok": ok, "denied": denied}


def visibility_examples() -> dict[str, Any]:
    activate = VectorVisibilityCommandV1(
        command_id="activate-1",
        command_checksum=sha("activate-1"),
        organization_id="org-demo",
        correlation_id="corr-4",
        action="ACTIVATE_HEAD",
        scope_key="scope:file-corpus",
        manifest_id="manifest-2",
        manifest_version=2,
        manifest_checksum=sha("manifest-2"),
        receipt_id="receipt-2",
        receipt_checksum=sha("receipt-2"),
        expected_previous_manifest_version=1,
        expected_projection_version=1,
        issued_at=AT,
    )
    applied = VectorVisibilityResultV1(
        command_id="activate-1",
        organization_id="org-demo",
        correlation_id="corr-4",
        scope_key="scope:file-corpus",
        manifest_id="manifest-2",
        manifest_version=2,
        status="APPLIED",
        projection_version=2,
        changed_membership_count=12,
        applied_at=AT,
    )
    stale = applied.model_copy(
        update={
            "status": "FAILED",
            "projection_version": 2,
            "changed_membership_count": 0,
            "error": VectorVisibilityErrorV1(
                code="L3-M02-VISIBILITY-CONFLICT", retryable=False, safe_message="rejected"
            ),
        }
    )
    revoke = activate.model_copy(
        update={
            "command_id": "revoke-1",
            "command_checksum": sha("revoke-1"),
            "action": "REVOKE_HEAD",
            "expected_projection_version": 2,
        }
    )
    return {"activate": activate, "applied": applied, "stale_head": stale, "revoke": revoke}


def main() -> None:
    EXAMPLES.mkdir(parents=True, exist_ok=True)
    for name, examples in (
        ("vector-write-v1.json", write_examples()),
        ("vector-search-v1.json", search_examples()),
        ("vector-visibility-v1.json", visibility_examples()),
    ):
        document = {key: value.model_dump(mode="json") for key, value in examples.items()}
        (EXAMPLES / name).write_text(
            json.dumps(document, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
        )


if __name__ == "__main__":
    main()
