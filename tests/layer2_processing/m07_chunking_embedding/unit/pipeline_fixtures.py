"""In-memory upstream fakes (exact public contracts) for the end-to-end M07 step."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from types import SimpleNamespace
from typing import Any
from uuid import UUID

from data_platform.layer2_processing.m01_processing_workflow.public.v2.references import (
    ExactRefV1,
    InputRole,
    ModuleInputBundleV1,
    RoleBoundRefV1,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v2.outputs import (
    ChunkingSourceGranularity,
    ChunkingStructuralRole,
    NormalizedChunkingElementV2,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v2.reader import (
    ChunkingInputPageV2,
)
from data_platform.layer2_processing.m06_semantic_enrichment.public.v1 import (
    ExactSemanticArtifactRefV1,
    SemanticArtifactKind,
    SemanticBatchPageV1,
)
from data_platform.layer2_processing.m07_chunking_embedding.composition import (
    ChunkingEmbeddingRuntime,
    build_chunking_embedding_runtime,
)
from data_platform.layer2_processing.m07_chunking_embedding.infrastructure.db.store import (
    InMemoryM07StoreUnitOfWorkFactory,
)
from data_platform.layer2_processing.m07_chunking_embedding.public.v1.common import InputMode
from data_platform.layer2_processing.m07_chunking_embedding.public.v1.pipeline import (
    M07ChunkStepCommandV1,
)

ORG = "org-a"


def _ref(owner: str, kind: str, object_id: str, checksum: str) -> ExactRefV1:
    return ExactRefV1(
        owner=owner,  # type: ignore[arg-type]
        kind=kind,
        organization_id=ORG,
        object_id=object_id,
        version=1,
        schema_name=f"test.{kind.lower()}",
        schema_version="1.0",
        checksum=checksum,
    )


@dataclass
class FakeDocument:
    """One normalized document (M04 batch) and its M06 batch."""

    index: int
    lines: list[str]
    asset_id: str
    topics: list[tuple[str, str]] = field(default_factory=list)  # (code, disposition)
    document_type: str | None = "CASE_NOTE"

    @property
    def batch_id(self) -> UUID:
        return UUID(int=10_000 + self.index)

    @property
    def root(self) -> str:
        return sha256(f"m04-root-{self.index}".encode()).hexdigest()

    @property
    def output_id(self) -> str:
        return sha256(f"output-{self.index}".encode()).hexdigest()

    @property
    def semantic_batch_id(self) -> str:
        return str(UUID(int=20_000 + self.index))

    @property
    def semantic_root(self) -> str:
        return sha256(f"m06-root-{self.index}".encode()).hexdigest()

    def elements(self) -> list[NormalizedChunkingElementV2]:
        output_ref = _ref("L2-M04", "NORMALIZED_OUTPUT", self.output_id, "7" * 64)
        access = _ref("L2-M04", "ACCESS_POLICY", "norm", "e" * 64)
        result = []
        for position, text in enumerate(self.lines):
            element_id = str(UUID(int=self.index * 100_000 + position))
            result.append(
                NormalizedChunkingElementV2(
                    organization_id=ORG,
                    normalized_output_ref=output_ref,
                    element_id=element_id,
                    ordered_index=position,
                    structural_role=ChunkingStructuralRole.PARAGRAPH,
                    section_path=(),
                    normalized_text_ref=f"m04-element-text:{self.output_id}:{element_id}",
                    normalized_text_checksum=sha256(text.encode()).hexdigest(),
                    evidence_ref=_ref(
                        "L2-M04",
                        "NORMALIZED_DOCUMENT_ELEMENT",
                        element_id,
                        sha256(f"element-{element_id}".encode()).hexdigest(),
                    ),
                    source_granularity=ChunkingSourceGranularity.ELEMENT,
                    access_policy_ref=access,
                    sensitivity="INTERNAL",
                    normalized_text=text,
                    source_asset_id=self.asset_id,
                )
            )
        return result

    def artifacts(self) -> list[tuple[ExactSemanticArtifactRefV1, dict[str, Any], Any]]:
        subject = {
            "kind": "DOCUMENT",
            "reference": {"object_id": self.output_id, "kind": "NORMALIZED_OUTPUT"},
        }
        entries: list[tuple[str, str, dict[str, Any], Any]] = []
        if self.document_type:
            entries.append(
                ("document.type", "ACCEPTED", {"semantic_key": "document.type"}, self.document_type)
            )
        for code, disposition in self.topics:
            entries.append(
                (
                    f"document.topic.{code.lower()}",
                    disposition,
                    {"semantic_key": f"document.topic.{code.lower()}"},
                    code,
                )
            )
        entries.append(
            (
                "document.claim.sources_consistent",
                "ACCEPTED",
                {
                    "semantic_key": "document.claim.sources_consistent",
                    "predicate": "SOURCES_CONSISTENT",
                    "polarity": "NEGATIVE",
                },
                None,
            )
        )
        result = []
        for position, (key, disposition, body, value) in enumerate(entries):
            artifact_id = sha256(f"{self.index}:{key}".encode()).hexdigest()
            reference = ExactSemanticArtifactRefV1(
                organization_id=ORG,
                artifact_id=artifact_id,
                logical_id=artifact_id,
                version=1,
                artifact_kind=SemanticArtifactKind.SEMANTIC_METADATA,
                checksum=sha256(f"checksum:{artifact_id}".encode()).hexdigest(),
                disposition=disposition,  # type: ignore[arg-type]
                acceptance_basis="MACHINE" if disposition == "ACCEPTED" else None,
            )
            payload_checksum = sha256(f"payload:{artifact_id}".encode()).hexdigest()
            full = {
                **body,
                "subject": subject,
                "disposition": {"state": disposition},
                "payload": None if value is None else {"payload_checksum": payload_checksum},
                "position": position,
            }
            result.append((reference, full, None if value is None else (payload_checksum, value)))
        return result


class _Dump:
    def __init__(self, value: dict[str, Any]) -> None:
        self._value = value

    def model_dump(self, mode: str = "python") -> dict[str, Any]:
        return dict(self._value)


class FakeUpstream:
    def __init__(self, documents: list[FakeDocument]) -> None:
        self.documents = {document.batch_id: document for document in documents}
        self.semantic = {document.semantic_batch_id: document for document in documents}
        self.reads = 0

    # M04 chunking view
    def read_chunking_page(self, request: Any) -> ChunkingInputPageV2:
        self.reads += 1
        document = self.documents[request.batch_id]
        if request.root_checksum != document.root:
            raise ValueError("root mismatch")
        elements = document.elements()
        start = int(request.cursor or 0)
        window = elements[start : start + request.page_size]
        end = start + len(window)
        return ChunkingInputPageV2(
            organization_id=ORG,
            batch_id=request.batch_id,
            batch_version=1,
            root_checksum=document.root,
            elements=tuple(window),
            next_cursor=str(end) if end < len(elements) else None,
            page_checksum="9" * 64,
        )

    # M06 public reader
    def resolve(self, request: Any) -> Any:
        document = self.semantic[request.batch_id]
        return SimpleNamespace(collection_root=document.semantic_root)

    def read_page(self, request: Any) -> SemanticBatchPageV1:
        document = self.semantic[request.batch_id]
        items = tuple(
            reference
            for reference, _, _ in document.artifacts()
            if request.view == "ALL" or reference.disposition == "ACCEPTED"
        )
        return SemanticBatchPageV1(
            organization_id=ORG,
            batch_id=request.batch_id,
            batch_version=1,
            page_number=1,
            view=request.view,
            items=items,
            next_page_number=None,
            page_root="8" * 64,
        )

    def _all(self) -> dict[str, tuple[ExactSemanticArtifactRefV1, dict[str, Any], Any]]:
        return {
            reference.artifact_id: (reference, body, payload)
            for document in self.semantic.values()
            for reference, body, payload in document.artifacts()
        }

    def read_artifacts(self, organization_id: str, references: Any) -> tuple[Any, ...]:
        found = self._all()
        return tuple(
            SimpleNamespace(
                reference=found[item.artifact_id][0], artifact=_Dump(found[item.artifact_id][1])
            )
            for item in references
        )

    def read_payloads(self, organization_id: str, checksums: Any) -> dict[str, Any]:
        values = {
            payload[0]: {"value": payload[1]}
            for _, _, payload in self._all().values()
            if payload is not None
        }
        return {key: values[key]["value"] for key in checksums if key in values}


def runtime_for(
    documents: list[FakeDocument], *, dense: Any = None
) -> tuple[ChunkingEmbeddingRuntime, FakeUpstream, InMemoryM07StoreUnitOfWorkFactory]:
    upstream = FakeUpstream(documents)
    uow = InMemoryM07StoreUnitOfWorkFactory()
    runtime = build_chunking_embedding_runtime(
        uow_factory=uow,
        read_chunking_page=upstream.read_chunking_page,
        semantic_reader=upstream,
        dense=dense,
    )
    return runtime, upstream, uow


def step_command(
    runtime: ChunkingEmbeddingRuntime, document: FakeDocument, *, effect: str = "e1"
) -> M07ChunkStepCommandV1:
    pinned = runtime.pinned_inputs(ORG)
    inputs = (
        RoleBoundRefV1(
            role=InputRole.NORMALIZATION_BATCH,
            reference=_ref("L2-M04", "NORMALIZATION_BATCH", str(document.batch_id), document.root),
        ),
        RoleBoundRefV1(
            role=InputRole.SEMANTIC_BATCH,
            reference=_ref(
                "L2-M06", "SEMANTIC_BATCH", document.semantic_batch_id, document.semantic_root
            ),
        ),
        RoleBoundRefV1(role=InputRole.CHUNK_POLICY, reference=pinned["chunk_policy_ref"]),
        RoleBoundRefV1(role=InputRole.EMBEDDING_PROFILE, reference=pinned["embedding_profile_ref"]),
    )
    return M07ChunkStepCommandV1(
        command_id=UUID(int=document.index),
        input_bundle=ModuleInputBundleV1(
            organization_id=ORG,
            run_id=UUID(int=1),
            step_id=UUID(int=document.index + 50),
            generation=0,
            snapshot_id=UUID(int=3),
            inputs=inputs,
            input_root="1" * 64,
        ),
        input_mode=InputMode.SEMANTIC_TEXT,
        fencing_token=1,
        idempotency_key=sha256(f"idem-{effect}-{document.index}".encode()).hexdigest(),
        effect_key=sha256(f"effect-{effect}-{document.index}".encode()).hexdigest(),
        deadline_at=datetime.now(UTC) + timedelta(hours=1),
    )


__all__ = ["ORG", "FakeDocument", "FakeUpstream", "runtime_for", "step_command"]
