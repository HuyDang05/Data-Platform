"""Shared L3-M02 test support: SQLite twin, an in-test L3-M04 stand-in and the M07→M02 pipeline.

SQLite proves application/repository behavior only; pgvector operators, HNSW, grants and latency
need the real PostgreSQL target (those suites report BLOCKED when it is absent).
"""

from __future__ import annotations

import math
import os
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from data_platform.layer3_storage.m02_vector_index.composition import (
    VectorIndexComposition,
    compose_vector_index,
)
from data_platform.layer3_storage.m02_vector_index.domain.dense import dense_vector_checksum
from data_platform.layer3_storage.m02_vector_index.infrastructure.adapters.m04_metadata import (
    M04Checkpoint,
    M04CompletedReceipts,
    M04ReferenceValidation,
)
from data_platform.layer3_storage.m02_vector_index.infrastructure.adapters.m07_materialization import (
    M07MaterializationPageSource,
    M07OwnerRootVerifier,
)
from data_platform.layer3_storage.m02_vector_index.infrastructure.db.models import metadata
from data_platform.layer3_storage.m02_vector_index.ports import CapabilityState
from data_platform.layer3_storage.m02_vector_index.public.v1 import (
    AuthorizationContextV1,
    CurrentVisibilityV1,
    DenseQueryV1,
    LexicalQueryV1,
    PinnedManifestVisibilityV1,
    QueryTermWeightV1,
    ReferenceValidationReceiptV1,
    SearchFilterV1,
    VectorSearchRequestV1,
    VectorVisibilityCommandV1,
)
from data_platform.layer3_storage.m02_vector_index.workers import VectorMaterializationTaskV1
from tests.layer2_processing.m07_chunking_embedding.contract.materialization_fixtures import (
    ORG,
    M07Run,
    build_m07_run,
)

SCOPE = "scope:file-corpus"
PG_URL_ENV = "DATA_PLATFORM_L3_M02_TEST_DATABASE_URL"


def sha(value: str) -> str:
    return sha256(value.encode()).hexdigest()


def postgres_url() -> str | None:
    """A disposable PostgreSQL/pgvector URL for CP00/CP04 lanes; never the shared pooler."""
    return os.environ.get(PG_URL_ENV) or None


def sqlite_sessions() -> sessionmaker[Session]:
    engine = create_engine(
        "sqlite://",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
        execution_options={"schema_translate_map": {"layer3_vector": None}},
    )
    metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False, class_=Session)


@dataclass
class FakeM04Client:
    """In-test stand-in for the L3-M04 client surface (NOT an L3-M04 implementation)."""

    organization_id: str = ORG
    checkpoints: dict[str, dict[str, Any]] = field(default_factory=dict)
    receipts: dict[str, dict[str, Any]] = field(default_factory=dict)
    acknowledgements: list[tuple[str, int]] = field(default_factory=list)
    reject_references: frozenset[str] = frozenset()
    fail_ack_once_at: int | None = None

    def validate_references(self, **kwargs: Any) -> dict[str, Any]:
        resolved = [ref for ref in kwargs["reference_ids"] if ref not in self.reject_references]
        return {
            "organization_id": kwargs["organization_id"],
            "receipt_id": kwargs["receipt_id"],
            "receipt_checksum": kwargs["receipt_checksum"],
            "valid": len(resolved) == len(kwargs["reference_ids"]),
            "resolved_reference_ids": resolved,
        }

    def read_checkpoint(self, *, route_id: str, organization_id: str) -> dict[str, Any] | None:
        return self.checkpoints.get(route_id)

    def acknowledge_page(
        self, *, route_id: str, organization_id: str, page_number: int, item_root: str
    ) -> None:
        if self.fail_ack_once_at == page_number:
            self.fail_ack_once_at = None
            raise RuntimeError("simulated crash after local commit, before M04 ack")
        self.acknowledgements.append((route_id, page_number))
        self.checkpoints[route_id] = {
            "route_id": route_id,
            "organization_id": organization_id,
            "last_committed_page": page_number,
            "last_item_root": item_root,
        }

    def read_receipt(self, *, organization_id: str, receipt_id: str) -> dict[str, Any] | None:
        return self.receipts.get(receipt_id)

    def complete(self, manifest_id: str, version: int) -> tuple[str, str]:
        receipt_id = f"receipt:{manifest_id}:v{version}"
        checksum = sha(receipt_id)
        self.receipts[receipt_id] = {
            "organization_id": self.organization_id,
            "receipt_id": receipt_id,
            "receipt_checksum": checksum,
            "manifest_id": manifest_id,
            "manifest_version": version,
            "manifest_checksum": manifest_checksum(manifest_id, version),
            "state": "COMPLETED",
        }
        return receipt_id, checksum


def manifest_checksum(manifest_id: str, version: int) -> str:
    return sha(f"manifest:{manifest_id}:{version}")


def reference_receipt(manifest_id: str, version: int) -> ReferenceValidationReceiptV1:
    return ReferenceValidationReceiptV1(
        receipt_id=f"refs:{manifest_id}:v{version}",
        receipt_checksum=sha(f"refs:{manifest_id}:{version}"),
        reference_set_root=sha(f"ref-root:{manifest_id}:{version}"),
    )


@dataclass
class Pipeline:
    run: M07Run
    m04: FakeM04Client
    vector: VectorIndexComposition
    sessions: sessionmaker[Session]

    def task(
        self, manifest_id: str, version: int, group: str, artifact_id: str, checksum: str
    ) -> VectorMaterializationTaskV1:
        return VectorMaterializationTaskV1(
            route_id=f"route:{manifest_id}:v{version}:{artifact_id}",
            organization_id=ORG,
            correlation_id=f"corr:{manifest_id}:{version}",
            manifest_id=manifest_id,
            manifest_version=version,
            manifest_checksum=manifest_checksum(manifest_id, version),
            scope_key=SCOPE,
            group_kind=group,  # type: ignore[arg-type]
            artifact_id=artifact_id,
            artifact_version=1,
            artifact_checksum=checksum,
            reference_validation_receipt=reference_receipt(manifest_id, version),
        )

    def tasks(
        self, manifest_id: str, version: int, *, chunk_sets: Any = None, embeddings: bool = True
    ) -> list[VectorMaterializationTaskV1]:
        sets = self.run.chunk_sets if chunk_sets is None else chunk_sets
        tasks = [self.task(manifest_id, version, "CHUNK_SETS", cs, root) for cs, root in sets]
        if embeddings:
            for built in (self.run.lexical, self.run.dense):
                tasks.append(
                    self.task(
                        manifest_id,
                        version,
                        "EMBEDDING_SETS",
                        str(built["embedding_set_id"]),
                        str(built["collection_root"]),
                    )
                )
        return tasks

    def materialize(self, manifest_id: str, version: int, **kwargs: Any) -> list[Any]:
        assert self.vector.materializer is not None
        return [
            self.vector.materializer.run(task)
            for task in self.tasks(manifest_id, version, **kwargs)
        ]

    def activate(
        self,
        manifest_id: str,
        version: int,
        *,
        expected_previous: int | None,
        expected_projection: int,
        command_id: str | None = None,
    ) -> Any:
        receipt_id, receipt_checksum = self.m04.complete(manifest_id, version)
        command = VectorVisibilityCommandV1(
            command_id=command_id or f"activate:{manifest_id}:{version}",
            command_checksum=sha(f"activate:{manifest_id}:{version}:{expected_projection}"),
            organization_id=ORG,
            correlation_id=f"corr:{manifest_id}:{version}",
            action="ACTIVATE_HEAD",
            scope_key=SCOPE,
            manifest_id=manifest_id,
            manifest_version=version,
            manifest_checksum=manifest_checksum(manifest_id, version),
            receipt_id=receipt_id,
            receipt_checksum=receipt_checksum,
            expected_previous_manifest_version=expected_previous,
            expected_projection_version=expected_projection,
            issued_at=datetime.now(UTC),
        )
        return self.vector.visibility.apply(command)

    def current(
        self, manifest_id: str, version: int, projection_version: int
    ) -> CurrentVisibilityV1:
        receipt_id = f"receipt:{manifest_id}:v{version}"
        return CurrentVisibilityV1(
            scope_key=SCOPE,
            manifest_id=manifest_id,
            manifest_version=version,
            manifest_checksum=manifest_checksum(manifest_id, version),
            receipt_id=receipt_id,
            receipt_checksum=sha(receipt_id),
            projection_version=projection_version,
        )

    @staticmethod
    def pinned(manifest_id: str, version: int) -> PinnedManifestVisibilityV1:
        return PinnedManifestVisibilityV1(
            scope_key=SCOPE,
            manifest_id=manifest_id,
            manifest_version=version,
            manifest_checksum=manifest_checksum(manifest_id, version),
            historical_access_reason="audit replay",
        )

    @property
    def dense_profile(self) -> str:
        return str(self.run.dense["profile_fingerprint"])

    @property
    def lexical_profile(self) -> str:
        return str(self.run.lexical["profile_fingerprint"])

    def dense_query(self, text: str) -> DenseQueryV1:
        values = tuple(self.run.encoder.encode_query(text))
        norm = math.sqrt(sum(value * value for value in values))
        return DenseQueryV1(values=tuple(value / norm for value in values))

    def lexical_query(self, text: str) -> LexicalQueryV1:
        """Layer 4 role in tests: prepare M07-compatible query weights (M02 never does this)."""
        from data_platform.layer2_processing.m07_chunking_embedding.application.commands import (
            execute_chunk_step,
        )
        from data_platform.layer2_processing.m07_chunking_embedding.domain.lexical import (
            LexicalProfile,
            query_vector,
        )
        from data_platform.layer2_processing.m07_chunking_embedding.public.v2 import vocabulary_root

        store = self.run.uow.store
        row = store.get("descriptors", ORG, f"lexical-profile:{self.lexical_profile}")
        profile = LexicalProfile(
            row["analyzer_root"],
            float(row["k1"]),
            float(row["b"]),
            int(row["document_count"]),
            float(row["average_length"]),
            tuple(row["terms"]),
            tuple(row["document_frequency"]),
        )
        binding = self.run.runtime.policies.current(ORG)
        analyzer = execute_chunk_step.analyzer_from_policy(
            self.run.runtime.policies.document(ORG, binding.checksum)
        )
        weights = query_vector(profile, analyzer.analyze(text, query=True)).weights
        return LexicalQueryV1(
            vocabulary_root=vocabulary_root(list(profile.terms), list(profile.document_frequency)),
            weights=tuple(
                QueryTermWeightV1(term_id=term, weight=weight)
                for term, weight in sorted(weights.items())
            )
            or (QueryTermWeightV1(term_id=0, weight=1.0),),
            query_checksum=sha(text),
        )

    def search(
        self,
        query: Any,
        visibility: Any,
        *,
        roles: tuple[str, ...] = ("retrieval-reader",),
        scopes: tuple[str, ...] = (SCOPE, "pii"),
        filters: SearchFilterV1 | None = None,
        limit: int = 10,
        organization_id: str = ORG,
    ) -> Any:
        profile = self.dense_profile if query.mode == "DENSE" else self.lexical_profile
        return self.vector.search.search(
            VectorSearchRequestV1(
                organization_id=organization_id,
                correlation_id="corr:search",
                authorization=AuthorizationContextV1(
                    principal_id="layer4-planner",
                    roles=roles,
                    data_scopes=scopes,
                    purpose_code="RETRIEVAL",
                    policy_version="policy-1",
                ),
                visibility=visibility,
                profile_root=profile,
                query=query,
                filter=filters or SearchFilterV1(),
                limit=limit,
            )
        )


def build_pipeline(
    documents: Any = None,
    *,
    capability: CapabilityState | None = None,
    m04: FakeM04Client | None = None,
    page_limit: int = 100,
    sessions: sessionmaker[Session] | None = None,
) -> Pipeline:
    run = build_m07_run() if documents is None else build_m07_run(documents)
    sessions = sessions or sqlite_sessions()
    client = m04 or FakeM04Client()
    vector = compose_vector_index(
        writer_sessions=sessions,
        reader_sessions=sessions,
        reference_validation=M04ReferenceValidation(client),
        completed_receipts=M04CompletedReceipts(client),
        owner_roots=M07OwnerRootVerifier(),
        capability=capability or CapabilityState("AVAILABLE"),
        page_source=M07MaterializationPageSource(
            run.reader,
            principal_id="l3-m02-materializer",
            policy_revision="policy-1",
            page_limit=page_limit,
        ),
        checkpoint=M04Checkpoint(client),
    )
    return Pipeline(run, client, vector, sessions)


def synthetic_documents(count: int, *, lines_per_document: int = 1) -> tuple[Any, ...]:
    """Deterministic corpus; every line is its own source element (one chunk per document)."""
    topics = ("hoàn tiền", "đổi cỡ", "giao hàng", "thu hộ COD", "bảo hành", "khiếu nại")
    documents = []
    for index in range(count):
        lines = [
            f"Hồ sơ QH-TKT-2026-{index:06d} về {topics[(index + line) % len(topics)]} "
            f"mục {line} khách số {index % 37} kho {index % 11}."
            for line in range(lines_per_document)
        ]
        documents.append((f"asset-{index:04d}", lines, ("POLICY", "CASE_NOTE", "FAQ")[index % 3]))
    return tuple(documents)


def postgres_sessions() -> sessionmaker[Session]:
    """Fresh M02 schema on the disposable real target (CP00/CP04 lanes only)."""
    from sqlalchemy import text

    from data_platform.foundation.infrastructure.db.migrations import Layer3VectorMigrationRunner

    url = postgres_url()
    assert url is not None
    engine = create_engine(url, hide_parameters=True)
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA IF EXISTS layer3_vector CASCADE"))
    Layer3VectorMigrationRunner(engine).upgrade()
    return sessionmaker(bind=engine, expire_on_commit=False, class_=Session)


def all_pages(pipeline: Pipeline, task: VectorMaterializationTaskV1) -> Iterator[Any]:
    assert pipeline.vector.materializer is not None
    source = pipeline.vector.materializer._pages
    yield from source.pages(task.route())


__all__ = [
    "ORG",
    "PG_URL_ENV",
    "SCOPE",
    "FakeM04Client",
    "Pipeline",
    "all_pages",
    "build_pipeline",
    "dense_vector_checksum",
    "manifest_checksum",
    "postgres_url",
    "reference_receipt",
    "sha",
    "sqlite_sessions",
    "synthetic_documents",
]
