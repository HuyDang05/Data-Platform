"""Pinning rules of the in-process dense encoder (profile B) without loading a model."""

from __future__ import annotations

from dataclasses import replace
from hashlib import sha256
from pathlib import Path

import pytest

from data_platform.layer2_processing.m07_chunking_embedding.domain.errors import (
    M07DomainError,
    M07ErrorCode,
)
from data_platform.layer2_processing.m07_chunking_embedding.infrastructure.embedding.sentence_transformer import (
    BGE_M3_CPU_V1,
    DenseModelManifest,
    SentenceTransformerDenseEncoder,
    compose_dense_encoder,
    installed_runtime,
)

pytestmark = pytest.mark.unit


def _manifest(root: Path, *, runtime: dict[str, str] | None = None) -> DenseModelManifest:
    files = {"config.json": b"{}", "tokenizer.json": b"tok", "weights.bin": b"w" * 32}
    base = replace(
        BGE_M3_CPU_V1,
        model_id="test/model",
        revision="r" * 40,
        files={name: sha256(body).hexdigest() for name, body in files.items()},
        tokenizer_files=("tokenizer.json",),
        runtime=runtime if runtime is not None else dict(installed_runtime({"pytest": ""})),
    )
    directory = base.directory(root)
    directory.mkdir(parents=True)
    for name, body in files.items():
        (directory / name).write_bytes(body)
    return base


def test_bge_m3_manifest_pins_every_file_revision_and_dimension() -> None:
    manifest = BGE_M3_CPU_V1
    assert manifest.dimension == 1024
    assert len(manifest.revision) == 40
    assert all(len(value) == 64 for value in manifest.files.values())
    assert "pytorch_model.bin" in manifest.files
    assert set(manifest.tokenizer_files) <= set(manifest.files)
    assert (manifest.device, manifest.dtype) == ("cpu", "float32")


def test_pinned_runtime_is_real_model_and_drift_is_development_local(tmp_path: Path) -> None:
    pinned = _manifest(tmp_path / "a")
    encoder = SentenceTransformerDenseEncoder(pinned, tmp_path / "a")
    assert encoder.execution_kind == "REAL_MODEL"
    assert encoder.missing_files() == ()
    encoder.verify_files()

    drifted = _manifest(tmp_path / "b", runtime={"pytest": "0.0.0"})
    other = SentenceTransformerDenseEncoder(drifted, tmp_path / "b")
    assert other.execution_kind == "DEVELOPMENT_LOCAL"
    assert other.fingerprint != encoder.fingerprint


def test_fingerprint_is_stable_and_covers_the_tokenizer(tmp_path: Path) -> None:
    manifest = _manifest(tmp_path)
    first = SentenceTransformerDenseEncoder(manifest, tmp_path)
    second = SentenceTransformerDenseEncoder(manifest, tmp_path)
    assert first.fingerprint == second.fingerprint
    changed = replace(manifest, files={**manifest.files, "tokenizer.json": "0" * 64})
    assert changed.tokenizer_fingerprint != manifest.tokenizer_fingerprint
    assert SentenceTransformerDenseEncoder(changed, tmp_path).fingerprint != first.fingerprint


def test_tampered_model_file_refuses_to_load(tmp_path: Path) -> None:
    manifest = _manifest(tmp_path)
    (manifest.directory(tmp_path) / "weights.bin").write_bytes(b"x" * 32)
    encoder = SentenceTransformerDenseEncoder(manifest, tmp_path)
    with pytest.raises(M07DomainError) as error:
        encoder.encode_query("đổi size")
    assert error.value.code == M07ErrorCode.PROFILE_FINGERPRINT_MISMATCH


def test_compose_reports_why_profile_b_is_unavailable(tmp_path: Path) -> None:
    assert compose_dense_encoder("none", tmp_path) == (None, "DENSE_PROFILE_DISABLED")
    assert compose_dense_encoder("other", tmp_path) == (None, "DENSE_PROFILE_UNKNOWN")
    assert compose_dense_encoder("bge-m3", None) == (None, "DENSE_MODEL_ROOT_NOT_CONFIGURED")
    encoder, reason = compose_dense_encoder("bge-m3", tmp_path / "empty")
    assert encoder is None
    assert reason in {"DENSE_MODEL_NOT_DOWNLOADED", "DENSE_RUNTIME_NOT_INSTALLED"}
