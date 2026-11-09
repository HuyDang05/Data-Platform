from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx

from data_platform.layer2.chunking_embedding.domain.embeddings import EmbeddingRequestItem
from data_platform.layer2.chunking_embedding.infrastructure.embedding import HttpModelGateway
from data_platform.layer2.chunking_embedding.infrastructure.runtime_profile import M07RuntimeProfile
from data_platform.layer2.chunking_embedding.ports.embedding import ProviderBatch


def test_gateway_binds_real_protocol_tokenizer_and_vectors(tmp_path: Path) -> None:
    secret_root = tmp_path / "secrets"
    secret_root.mkdir()
    secret = secret_root / "token"
    secret.write_text("opaque-test-token", encoding="utf-8")
    tokenizer = tmp_path / "tokenizer"
    tokenizer.write_bytes(b"tokenizer")
    runtime = tmp_path / "runtime"
    runtime.write_bytes(b"runtime")
    tokenizer_digest = "5f97e3774c51edd1d63706c2ec3826c564a067794770cdab0f8c4797971cacf9"
    runtime_digest = "d92c6a81b2ff50096bcda80885427d1f59a25b5f483f7055523504925d16ab23"
    profile = M07RuntimeProfile.model_validate(
        {
            "organization_id": "org-test",
            "profile_id": "profile-test",
            "profile_root": "a" * 64,
            "provider_id": "gateway-test",
            "protocol": "DATA_PLATFORM_MODEL_GATEWAY_V1",
            "endpoint": "https://models.test.invalid/v1",
            "allowed_hosts": ["models.test.invalid"],
            "secret_root": secret_root,
            "secret_ref": secret,
            "model_id": "model-test",
            "model_revision": "revision-test",
            "model_digest": "b" * 64,
            "tokenizer_artifact": tokenizer,
            "tokenizer_digest": tokenizer_digest,
            "runtime_artifact": runtime,
            "runtime_digest": runtime_digest,
            "dimension": 2,
            "model_token_limit": 128,
            "max_batch_items": 2,
            "max_batch_tokens": 128,
            "max_batch_bytes": 1024,
            "timeout_seconds": 10,
            "normalization": "L2",
            "dtype": "FLOAT32_LE",
            "access_policy_root": "d" * 64,
            "config_digest": "e" * 64,
        }
    )

    def respond(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer opaque-test-token"
        payload = json.loads(request.read())
        if payload["operation"] == "tokenize":
            return httpx.Response(
                200,
                json={
                    "tokenizer_fingerprint": tokenizer_digest,
                    "token_ids": [7],
                    "codepoint_offsets": [[0, 4]],
                },
            )
        return httpx.Response(
            200,
            json={
                "profile_fingerprint": "a" * 64,
                "vectors": [{"item_id": "item", "values": [3.0, 4.0]}],
            },
        )

    gateway = HttpModelGateway(
        profile,
        lambda input_hash: "text" if input_hash == "input" else "",
        transport=httpx.MockTransport(respond),
    )
    assert gateway.tokenize("text").fingerprint == tokenizer_digest
    response = gateway.embed(
        ProviderBatch(
            "request",
            profile.profile_root,
            (EmbeddingRequestItem("item", "input", 1, 4),),
            datetime.now(UTC) + timedelta(seconds=5),
        )
    )
    assert response.items[0].vector == (3.0, 4.0)
    assert gateway.reconcile("request") == response
