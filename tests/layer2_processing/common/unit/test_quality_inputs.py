"""Composition adapter: exact run outputs -> M08 inputs (fake public readers)."""

from __future__ import annotations

import base64
import struct
from types import SimpleNamespace
from typing import Any
from uuid import UUID

from data_platform.layer2_processing.contracts.v1.references import ImmutableArtifactReferenceV1
from data_platform.layer2_processing.m01_processing_workflow.public.v1.run_outputs import (
    QUALITY_NODE_KEY,
    run_output_set,
)
from data_platform.layer2_processing.m08_quality_review.public.v1.run_quality import (
    QualityRunCommandV1,
)
from data_platform.layer2_processing.wiring.quality_inputs import (
    QualityRunInputReader,
    decode_float32,
)

ORG = "thesis-org"
KINDS = {
    "read": ("L2-M03", "DOCUMENT_EXTRACTION_BATCH"),
    "normalize": ("L2-M04", "NORMALIZATION_BATCH"),
    "entities": ("L2-M05", "ENTITY_RESOLUTION_BATCH"),
    "semantics": ("L2-M06", "SEMANTIC_BATCH"),
    "embedding": ("L2-M07", "CHUNK_SET"),
}


def _ref(index: int, kind: str) -> ImmutableArtifactReferenceV1:
    return ImmutableArtifactReferenceV1(
        artifact_id=UUID(int=index),
        artifact_kind=kind,
        artifact_version=1,
        checksum_sha256=f"{index:x}".rjust(64, "0"),
    )


def _run() -> tuple[Any, Any, tuple[Any, ...]]:
    nodes, steps = [], []
    for index, (suffix, (module, kind)) in enumerate(KINDS.items(), start=1):
        key = f"doc:{suffix}"
        nodes.append(
            SimpleNamespace(
                node_key=key, asset_id="doc", target_module=module, activation_mode="MANUAL"
            )
        )
        steps.append(
            SimpleNamespace(
                node_key=key,
                state="SUCCEEDED",
                output_artifacts=(_ref(index, kind),),
                semantic_effect_key=f"e{index}",
            )
        )
    nodes.append(
        SimpleNamespace(
            node_key=QUALITY_NODE_KEY, asset_id="", target_module="L2-M08", activation_mode="MANUAL"
        )
    )
    steps.append(
        SimpleNamespace(
            node_key=QUALITY_NODE_KEY,
            state="DISPATCHED",
            output_artifacts=(),
            semantic_effect_key="q",
        )
    )
    edges = [
        SimpleNamespace(predecessor=f"doc:{suffix}", successor=QUALITY_NODE_KEY)
        for suffix in ("entities", "semantics", "embedding")
    ]
    snapshot = SimpleNamespace(
        snapshot_id=UUID(int=50),
        checksum="s" * 64,
        policy_id="thesis-m01-m08-v1",
        nodes=nodes,
        edges=edges,
        assets=[SimpleNamespace(asset_id="doc", mime_type="application/pdf")],
    )
    run = SimpleNamespace(run_id=UUID(int=60), root_run_id=UUID(int=61))
    return run, snapshot, tuple(steps)


class _Flaky:
    """Fails once (transient), then answers - exercising the read retry."""

    def __init__(self, value: Any) -> None:
        self.value, self.calls = value, 0

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        self.calls += 1
        if self.calls == 1:
            raise ConnectionError("transient")
        return self.value(*args, **kwargs) if callable(self.value) else self.value


def test_reader_derives_the_output_set_and_maps_every_public_view(monkeypatch: Any) -> None:
    monkeypatch.setattr(
        "data_platform.layer2_processing.wiring.quality_inputs.time.sleep", lambda _s: None
    )
    run, snapshot, steps = _run()
    vector = base64.b64encode(struct.pack("<2f", 0.6, 0.8)).decode()
    m04_page = SimpleNamespace(
        root_checksum=_ref(2, "XXX").checksum_sha256,
        elements=[SimpleNamespace(element_id="e1", normalized_text="Dòng một")],
        next_cursor=None,
    )
    entities = SimpleNamespace(
        resolve=lambda request: SimpleNamespace(
            member_count=1, snapshot_count=0, relation_count=1, review_requirement_count=0
        ),
        read_page=lambda request: SimpleNamespace(
            members=[
                SimpleNamespace(
                    member_version_id="m1",
                    member_checksum="a" * 64,
                    normalized_output=SimpleNamespace(
                        kind="NORMALIZED_OUTPUT", object_id="o1", checksum="e" * 64
                    ),
                )
            ],
            snapshots=[],
            relations=[SimpleNamespace(relation_id="r1", relation_checksum="b" * 64)],
            next_cursor=None,
        ),
        lookup_exact=lambda request: None,
    )
    item = SimpleNamespace(
        artifact_id="art-1",
        logical_id="log-1",
        version=1,
        artifact_kind="SEMANTIC_METADATA",
        checksum="c" * 64,
        disposition="ACCEPTED",
        acceptance_basis="MACHINE",
    )
    body = SimpleNamespace(
        semantic_key="document.topic.x",
        confidence=SimpleNamespace(decision_score_bp=9500),
        disposition=SimpleNamespace(reason_codes=("RULE",)),
        support_coverage_bp=10_000,
        evidence=[
            SimpleNamespace(
                evidence=SimpleNamespace(
                    owner="L2-M05", kind="ENTITY_RELATION", object_id="r9", checksum="d" * 64
                ),
                support_role="PRIMARY",
            )
        ],
    )
    semantics = SimpleNamespace(
        resolve=_Flaky(
            SimpleNamespace(
                collection_root=_ref(4, "XXX").checksum_sha256,
                counts=SimpleNamespace(model_dump=lambda: {"accepted": 1}),
                run_id=UUID(int=70),
                step_id=UUID(int=71),
                input_root="e" * 64,
            )
        ),
        read_page=lambda request: SimpleNamespace(items=[item], next_page_number=None),
        read_artifacts=lambda org, refs: [
            SimpleNamespace(reference=SimpleNamespace(artifact_id="art-1"), artifact=body)
        ],
    )
    chunk_set_id = str(UUID(int=5))
    chunks = SimpleNamespace(
        chunk_sets=lambda org, ids: {
            chunk_set_id: {
                "chunk_ids": ["c1"],
                "manifest": {"collection_root": _ref(5, "XXX").checksum_sha256},
                "documents": [{"asset_id": "doc"}],
                "source_batch_id": str(UUID(int=2)),
            }
        },
        current_documents=lambda org: {"current-doc:doc": {"chunk_set_id": chunk_set_id}},
        chunks=lambda org, ids, full=False: {
            "c1": {
                "ordinal": 0,
                "text": "Dòng một",
                "token_count": 2,
                "contract": {"content_checksum": "f" * 64},
                "lines": [
                    {
                        "element_id": "e1",
                        "role": "PRIMARY",
                        "text": "Dòng một",
                        "render_start": 0,
                        "render_end": 8,
                        "source_start": 0,
                        "source_end": 8,
                    }
                ],
                "semantic_dependencies": [{"object_id": "art-1"}],
                "citation_coverage_bp": 10_000,
                "stats": {"source_coverage_bp": 10_000},
            }
        },
        vectors=lambda org, ids: {"DENSE": {"c1": vector}, "LEXICAL": {"c1": [[0, 1.5]]}},
        embedding_sets=lambda org: {
            "LEXICAL": {
                "embedding_set_id": "lex",
                "execution_kind": "LEXICAL",
                "representation": "SPARSE_BM25",
                "dimension": 10,
                "vector_count": 1,
                "profile_fingerprint": "p",
                "collection_root": "r" * 64,
                "chunk_set_ids": [chunk_set_id],
                "terms": 10,
            }
        },
    )
    expected = run_output_set(
        [
            (key, a.artifact_kind, str(a.artifact_id), a.artifact_version, a.checksum_sha256)
            for key in ("doc:entities", "doc:semantics", "doc:embedding")
            for a in next(s for s in steps if s.node_key == key).output_artifacts
        ]
    )
    reader = QualityRunInputReader(
        read_run=lambda org, run_id: (run, snapshot, steps),
        read_chunking_page=lambda request: m04_page,
        entity_reader=entities,
        semantic_reader=semantics,
        chunking_results=chunks,
    )

    result = reader(
        QualityRunCommandV1(
            ORG, run.run_id, UUID(int=1), snapshot.snapshot_id, "k" * 64, expected[0], expected[1]
        )
    )

    assert result.derived_output_set_checksum == expected[1] == result.expected_output_set_checksum
    assert result.unfinished_steps == ()
    (doc,) = result.documents
    assert doc.normalized is not None and doc.normalized.elements == {"e1": "Dòng một"}
    assert doc.entities is not None and doc.entities.objects["r9"] == "d" * 64  # exact look-up
    assert doc.semantics is not None and doc.semantics.items[0].decision_score_bp == 9500
    assert semantics.resolve.calls == 2  # one transient failure was retried
    assert doc.chunks is not None and doc.chunks.current
    (chunk,) = doc.chunks.chunks
    assert chunk.dense == decode_float32(vector) and chunk.lexical == ((0, 1.5),)
    assert [item.kind for item in result.embedding_sets] == ["LEXICAL"]
