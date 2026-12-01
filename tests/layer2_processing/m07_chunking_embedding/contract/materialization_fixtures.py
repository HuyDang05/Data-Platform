"""A real in-memory M07 run (chunks, lexical set, 1024-D dense set) for V2 reader tests."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from hashlib import sha256
from typing import Any

from data_platform.layer2_processing.m07_chunking_embedding.composition import (
    ChunkingEmbeddingRuntime,
)
from data_platform.layer2_processing.m07_chunking_embedding.infrastructure.db.store import (
    InMemoryM07StoreUnitOfWorkFactory,
)
from data_platform.layer2_processing.m07_chunking_embedding.public.v2 import (
    AuthorizedMaterializationReaderV2,
    MaterializationAuthorizationV2,
    MaterializationRequestV2,
)
from tests.layer2_processing.m07_chunking_embedding.unit.pipeline_fixtures import (
    ORG,
    FakeDocument,
    runtime_for,
    step_command,
)

DOCUMENTS = (
    (
        "asset-size",
        [
            "Tiếp nhận hồ sơ QH-TKT-2026-000026 của khách QH-CUST-000026.",
            "Khách muốn đổi sang cỡ khác vì cỡ hiện tại không phù hợp.",
            "Đơn liên quan QH-ORD-2026-000097, liên hệ 0912 345 678 hoặc linh.mai@example.com.",
            "-----",
            "Hai nguồn chưa thống nhất về ngày giao hàng.",
        ],
        "CASE_NOTE",
    ),
    (
        "asset-cod",
        [
            "Tiếp nhận hồ sơ QH-TKT-2026-000040.",
            "Kế toán đối soát tiền thu hộ với đối tác vận chuyển.",
            "Số tiền COD thực nhận thấp hơn số tiền trên đơn QH-ORD-2026-000140.",
        ],
        "POLICY",
    ),
    (
        "asset-refund",
        [
            "Chính sách hoàn tiền cho đơn hàng bị lỗi trong vòng bảy ngày.",
            "Khách cần cung cấp ảnh chụp sản phẩm và mã đơn hàng.",
        ],
        "POLICY",
    ),
)
SECRET_PII = ("linh.mai@example.com", "0912 345 678")


class Dense1024:
    """Deterministic TEST_FAKE 1024-D encoder (bag of hashed words, L2-normalized)."""

    profile_id = "test-dense-1024"
    dimension = 1024
    execution_kind = "TEST_FAKE"
    fingerprint = sha256(b"l3-m02-test-dense-1024-v1").hexdigest()

    def _vector(self, text: str) -> list[float]:
        values = [0.001] * self.dimension
        for word in text.lower().split():
            values[int(sha256(word.encode()).hexdigest(), 16) % self.dimension] += 1.0
        norm = math.sqrt(sum(value * value for value in values))
        return [value / norm for value in values]

    def encode_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._vector(text) for text in texts]

    def encode_query(self, text: str) -> list[float]:
        return self._vector(text)


@dataclass(frozen=True)
class M07Run:
    runtime: ChunkingEmbeddingRuntime
    uow: InMemoryM07StoreUnitOfWorkFactory
    reader: AuthorizedMaterializationReaderV2
    chunk_sets: tuple[tuple[str, str], ...]  # (chunk_set_id, collection_root)
    lexical: dict[str, Any]
    dense: dict[str, Any]
    encoder: Dense1024


def build_m07_run(documents: tuple[tuple[str, list[str], str], ...] = DOCUMENTS) -> M07Run:
    fakes = [
        FakeDocument(index + 1, lines, asset, document_type=document_type)
        for index, (asset, lines, document_type) in enumerate(documents)
    ]
    encoder = Dense1024()
    runtime, _, uow = runtime_for(fakes, dense=encoder)
    chunk_sets = []
    for document in fakes:
        result = runtime.execute(step_command(runtime, document))
        chunk_sets.append((str(result.chunk_set_id), result.collection_root))
    built = runtime.build_embedding_sets(ORG)
    return M07Run(
        runtime,
        uow,
        runtime.materialization_reader(),
        tuple(chunk_sets),
        built["lexical"],
        built["dense"],
        encoder,
    )


def authorization(organization_id: str = ORG) -> MaterializationAuthorizationV2:
    return MaterializationAuthorizationV2(
        principal_id="l3-m02-materializer",
        organization_id=organization_id,
        policy_revision="policy-2026-11-20",
    )


def request(
    operation: str,
    artifact_id: str,
    checksum: str,
    *,
    organization_id: str = ORG,
    **extra: Any,
) -> MaterializationRequestV2:
    return MaterializationRequestV2(
        operation=operation,  # type: ignore[arg-type]
        organization_id=organization_id,
        artifact_id=artifact_id,
        artifact_version=extra.pop("artifact_version", 1),
        expected_artifact_checksum=checksum,
        authorization=extra.pop("authorization", authorization(organization_id)),
        **extra,
    )


__all__ = [
    "DOCUMENTS",
    "ORG",
    "SECRET_PII",
    "Dense1024",
    "M07Run",
    "authorization",
    "build_m07_run",
    "request",
]
