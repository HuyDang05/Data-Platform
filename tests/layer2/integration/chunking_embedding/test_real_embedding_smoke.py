from __future__ import annotations

import json
import os
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from data_platform.layer2.chunking_embedding.application.commands.reconcile_embedding_batch import (
    reconcile_embedding_batch,
)
from data_platform.layer2.chunking_embedding.domain.embeddings import EmbeddingRequestItem
from data_platform.layer2.chunking_embedding.domain.vectors import canonicalize_vector
from data_platform.layer2.chunking_embedding.infrastructure.db import models
from data_platform.layer2.chunking_embedding.infrastructure.db.repositories import StoredEnvelope
from data_platform.layer2.chunking_embedding.infrastructure.db.unit_of_work import SqlM07UnitOfWork
from data_platform.layer2.chunking_embedding.infrastructure.embedding import HttpModelGateway
from data_platform.layer2.chunking_embedding.infrastructure.runtime_profile import (
    load_m07_runtime_profile,
)
from data_platform.layer2.chunking_embedding.infrastructure.tokenizer import PinnedRuntimeTokenizer
from data_platform.layer2.chunking_embedding.ports.embedding import ProviderBatch


def _factory(engine: Any) -> Callable[[], Session]:
    return lambda: Session(engine)


@pytest.mark.skipif(
    not os.getenv("M07_REAL_EMBEDDING_PROFILE"),
    reason="blocked: pinned real M07 embedding profile is not configured",
)
def test_pinned_real_embedding_inference_and_descriptor_readback(tmp_path: Path) -> None:
    expected_digest = os.environ.get("M07_REAL_EMBEDDING_PROFILE_SHA256")
    if not expected_digest:
        pytest.fail("configured M07 profile requires M07_REAL_EMBEDDING_PROFILE_SHA256")
    profile = load_m07_runtime_profile(
        Path(os.environ["M07_REAL_EMBEDDING_PROFILE"]), expected_digest=expected_digest
    )
    text = "Synthetic P5 embedding smoke: evidence remains bounded and non-sensitive."
    input_hash = sha256(text.encode()).hexdigest()
    gateway = HttpModelGateway(profile, lambda checksum: text if checksum == input_hash else "")
    tokenizer = PinnedRuntimeTokenizer(
        gateway.tokenize, expected_fingerprint=profile.tokenizer_digest
    )
    tokenization = tokenizer.tokenize(text, add_special_tokens=True)
    assert tokenization.token_ids
    item = EmbeddingRequestItem(
        "p5-real-item", input_hash, len(tokenization.token_ids), len(text.encode())
    )
    batch = ProviderBatch(
        "p5-real-request",
        profile.profile_root,
        (item,),
        datetime.now(UTC) + timedelta(seconds=profile.timeout_seconds),
    )
    response = gateway.embed(batch)
    reconciled = reconcile_embedding_batch(
        (item,),
        response.items,
        expected_fingerprint=profile.profile_root,
        actual_fingerprint=response.profile_fingerprint,
        dimension=profile.dimension,
    )
    assert not reconciled.retry_item_ids and not reconciled.terminal
    vector = canonicalize_vector(reconciled.successful[0].vector or (), profile.dimension)
    assert any(value != 0.0 for value in vector.values)

    database = tmp_path / "m07-real-smoke.db"
    schema = tmp_path / "m07-real-smoke-schema.db"
    engine = create_engine(f"sqlite+pysqlite:///{database}")

    @event.listens_for(engine, "connect")
    def attach_schema(dbapi_connection: object, _: object) -> None:
        dbapi_connection.execute(f"ATTACH DATABASE '{schema.as_posix()}' AS layer2_processing")  # type: ignore[attr-defined]

    models.Base.metadata.create_all(engine)
    descriptor = json.dumps(
        {
            "profile_root": profile.profile_root,
            "model_revision": profile.model_revision,
            "model_digest": profile.model_digest,
            "tokenizer_digest": profile.tokenizer_digest,
            "runtime_digest": profile.runtime_digest,
            "input_hash": input_hash,
            "dimension": profile.dimension,
            "vector_checksum": vector.checksum,
            "execution_kind": "REAL_MODEL",
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode()
    with SqlM07UnitOfWork(_factory(engine)) as uow:
        uow.descriptors.add(
            StoredEnvelope(
                profile.organization_id,
                "p5-real-descriptor",
                "p5-real-request",
                "COMMITTED",
                sha256(descriptor).hexdigest(),
                0,
                1,
                datetime.now(UTC),
                descriptor,
            )
        )
        uow.commit(1)
    engine.dispose()

    restarted = create_engine(f"sqlite+pysqlite:///{database}")

    @event.listens_for(restarted, "connect")
    def reattach_schema(dbapi_connection: object, _: object) -> None:
        dbapi_connection.execute(f"ATTACH DATABASE '{schema.as_posix()}' AS layer2_processing")  # type: ignore[attr-defined]

    with SqlM07UnitOfWork(_factory(restarted)) as uow:
        stored = uow.descriptors.get(profile.organization_id, "p5-real-descriptor")
        assert stored is not None and stored.safe_payload == descriptor
        assert stored.checksum == sha256(descriptor).hexdigest()
    restarted.dispose()
