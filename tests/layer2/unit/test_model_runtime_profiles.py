from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path

import pytest

from data_platform.layer2.chunking_embedding.infrastructure.runtime_profile import (
    load_m07_runtime_profile,
)
from data_platform.layer2.semantic_enrichment.infrastructure.runtime_profile import (
    load_m06_runtime_profile,
)

SHA = "a" * 64


def _write(path: Path, payload: bytes) -> tuple[Path, str]:
    path.write_bytes(payload)
    return path, sha256(payload).hexdigest()


def test_m06_profile_is_digest_bound_and_secret_file_scoped(tmp_path: Path) -> None:
    secret_root = tmp_path / "secrets"
    secret_root.mkdir()
    secret = secret_root / "model-token"
    secret.write_text("not-a-real-secret", encoding="utf-8")
    payload = json.dumps(
        {
            "organization_id": "org-test",
            "profile_id": "m06-test",
            "provider": "test-gateway",
            "protocol": "DATA_PLATFORM_MODEL_GATEWAY_V1",
            "endpoint": "https://models.test.invalid/generate",
            "allowed_hosts": ["models.test.invalid"],
            "secret_root": str(secret_root),
            "secret_ref": str(secret),
            "model_digest": SHA,
            "tokenizer_digest": "b" * 64,
            "prompt_digest": "c" * 64,
            "context_root": "d" * 64,
            "policy_root": "e" * 64,
            "schema_root": "f" * 64,
            "calibration_root": "1" * 64,
            "timeout_seconds": 30,
            "cost_ceiling_microunits": 1000,
            "input_token_limit": 1024,
            "output_token_limit": 128,
            "maximum_calls": 3,
            "enabled_modes": ["SINGLE_AGENT", "MULTI_AGENT_BOUNDED"],
        },
        sort_keys=True,
    ).encode()
    path, digest = _write(tmp_path / "m06.json", payload)
    profile = load_m06_runtime_profile(path, expected_digest=digest)
    assert profile.as_model_profile().model_digest == SHA
    with pytest.raises(ValueError, match="file digest mismatch"):
        load_m06_runtime_profile(path, expected_digest="0" * 64)


def test_m07_profile_verifies_tokenizer_runtime_and_config_digests(tmp_path: Path) -> None:
    secret_root = tmp_path / "secrets"
    secret_root.mkdir()
    secret = secret_root / "embedding-token"
    secret.write_text("not-a-real-secret", encoding="utf-8")
    tokenizer, tokenizer_digest = _write(tmp_path / "tokenizer.bin", b"tokenizer")
    runtime, runtime_digest = _write(tmp_path / "runtime.bin", b"runtime")
    payload = json.dumps(
        {
            "organization_id": "org-test",
            "profile_id": "m07-test",
            "profile_root": SHA,
            "provider_id": "test-gateway",
            "protocol": "DATA_PLATFORM_MODEL_GATEWAY_V1",
            "endpoint": "https://models.test.invalid/embed",
            "allowed_hosts": ["models.test.invalid"],
            "secret_root": str(secret_root),
            "secret_ref": str(secret),
            "model_id": "embedding-test",
            "model_revision": "immutable-revision",
            "model_digest": "b" * 64,
            "tokenizer_artifact": str(tokenizer),
            "tokenizer_digest": tokenizer_digest,
            "runtime_artifact": str(runtime),
            "runtime_digest": runtime_digest,
            "dimension": 4,
            "model_token_limit": 512,
            "max_batch_items": 8,
            "max_batch_tokens": 4096,
            "max_batch_bytes": 65536,
            "timeout_seconds": 30,
            "normalization": "L2",
            "dtype": "FLOAT32_LE",
            "access_policy_root": "c" * 64,
        },
        sort_keys=True,
    ).encode()
    path, digest = _write(tmp_path / "m07.json", payload)
    profile = load_m07_runtime_profile(path, expected_digest=digest)
    assert profile.as_embedding_profile().dimension == 4
    tokenizer.write_bytes(b"changed")
    with pytest.raises(ValueError, match="tokenizer artifact digest mismatch"):
        load_m07_runtime_profile(path, expected_digest=digest)
