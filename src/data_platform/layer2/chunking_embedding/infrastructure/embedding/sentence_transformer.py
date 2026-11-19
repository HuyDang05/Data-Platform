"""L2-M07 profile B: a pinned dense encoder run in-process (sentence-transformers, CPU, FP32).

The profile is *pinned* by a manifest committed with the code: model id, immutable Hub
revision, the SHA-256 of every model file, the tokenizer fingerprint, dimension, pooling,
device, numeric precision, thread count and the exact inference-runtime versions.

* ``REAL_MODEL`` only when the installed runtime equals the pinned versions; otherwise the
  encoder is ``DEVELOPMENT_LOCAL`` with a different fingerprint (vectors of the two never mix).
* The model files are verified byte for byte before the model is loaded; a mismatch refuses to
  load (``PROFILE_FINGERPRINT_MISMATCH``) so no vector is ever produced under a false identity.
* Loading is lazy and happens once per process (the API only pays for it on a B/C search).
* Each text is encoded on its own (no padding inside a batch), so a chunk's vector depends only
  on its text and the pinned profile, never on which other chunks shared its batch.
* A text longer than the pinned model limit is refused (``OVERSIZE_MODEL_LIMIT``), never silently
  truncated.
"""

from __future__ import annotations

import importlib.metadata
import importlib.util
import logging
import threading
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Any

from ...domain.canonicalization import domain_hash
from ...domain.errors import M07DomainError, M07ErrorCode
from ...domain.policies import ExecutionKind

logger = logging.getLogger(__name__)

_CHUNK = 8 * 1024 * 1024


@dataclass(frozen=True, slots=True)
class DenseModelManifest:
    profile_id: str
    model_id: str
    revision: str
    license: str
    dimension: int
    max_seq_length: int
    pooling: str
    normalize: bool
    query_prefix: str
    device: str
    dtype: str
    torch_threads: int
    files: Mapping[str, str]
    tokenizer_files: tuple[str, ...]
    runtime: Mapping[str, str]

    def directory(self, model_root: Path) -> Path:
        return model_root / self.model_id.replace("/", "--") / self.revision

    @property
    def tokenizer_fingerprint(self) -> str:
        return domain_hash(
            "dense-tokenizer:v1",
            {
                "model": self.model_id,
                "revision": self.revision,
                "files": {name: self.files[name] for name in sorted(self.tokenizer_files)},
            },
        )

    def material(self, installed_runtime: Mapping[str, str | None]) -> dict[str, Any]:
        return {
            "profile_id": self.profile_id,
            "model_id": self.model_id,
            "revision": self.revision,
            "files": dict(sorted(self.files.items())),
            "tokenizer_fingerprint": self.tokenizer_fingerprint,
            "dimension": self.dimension,
            "max_seq_length": self.max_seq_length,
            "pooling": self.pooling,
            "normalize": self.normalize,
            "query_prefix": self.query_prefix,
            "device": self.device,
            "dtype": self.dtype,
            "torch_threads": self.torch_threads,
            "runtime_pinned": dict(sorted(self.runtime.items())),
            "runtime": dict(sorted(installed_runtime.items())),
        }


#: BAAI/bge-m3 (MIT), revision of 2024-07-03, dense head only (CLS pooling + L2 norm).
BGE_M3_CPU_V1 = DenseModelManifest(
    profile_id="dense-bge-m3-cpu-fp32:v1",
    model_id="BAAI/bge-m3",
    revision="5617a9f61b028005a4858fdac845db406aefb181",
    license="MIT",
    dimension=1024,
    max_seq_length=8192,
    pooling="CLS",
    normalize=True,
    query_prefix="",
    device="cpu",
    dtype="float32",
    torch_threads=8,
    files={
        "1_Pooling/config.json": "e54c164a07274f2eb45bb724f54a79d1efcc90c41573887cd9a29aeee0597352",
        "config.json": "26159e7ad065073448460117eb24b7a4572f6f4e78eadff65dc0a11c052449fa",
        "config_sentence_transformers.json": (
            "1eef72430e7194a1e59680e635aed81ffa083f05668dbc5bb1c56c04c0999c38"
        ),
        "modules.json": "84e40c8e006c9b1d6c122e02cba9b02458120b5fb0c87b746c41e0207cf642cf",
        "pytorch_model.bin": "b5e0ce3470abf5ef3831aa1bd5553b486803e83251590ab7ff35a117cf6aad38",
        "sentence_bert_config.json": (
            "eb9b44b13c0f52a3b3685c3b1cbdea1ba8b04bea123b98f61610048940776eb1"
        ),
        "sentencepiece.bpe.model": (
            "cfc8146abe2a0488e9e2a0c56de7952f7c11ab059eca145a0a727afce0db2865"
        ),
        "special_tokens_map.json": (
            "8c785abebea9ae3257b61681b4e6fd8365ceafde980c21970d001e834cf10835"
        ),
        "tokenizer.json": "21106b6d7dab2952c1d496fb21d5dc9db75c28ed361a05f5020bbba27810dd08",
        "tokenizer_config.json": "a62b2b6784f990259fddef5f16388693a8043be4f69179e6a5257eeb3f9abac4",
    },
    tokenizer_files=(
        "sentencepiece.bpe.model",
        "special_tokens_map.json",
        "tokenizer.json",
        "tokenizer_config.json",
    ),
    runtime={
        "sentence-transformers": "6.2.0",
        "tokenizers": "0.23.3",
        "torch": "2.15.0+cpu",
        "transformers": "5.22.1",
    },
)

DENSE_MANIFESTS: dict[str, DenseModelManifest] = {"bge-m3": BGE_M3_CPU_V1}


def installed_runtime(pinned: Mapping[str, str]) -> dict[str, str | None]:
    versions: dict[str, str | None] = {}
    for name in pinned:
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            versions[name] = None
    return versions


def file_sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as handle:
        while block := handle.read(_CHUNK):
            digest.update(block)
    return digest.hexdigest()


class SentenceTransformerDenseEncoder:
    """``DenseEncoderPort`` over a pinned local sentence-transformers model."""

    def __init__(self, manifest: DenseModelManifest, model_root: Path) -> None:
        self._manifest = manifest
        self._directory = manifest.directory(model_root)
        self._installed = installed_runtime(manifest.runtime)
        pinned_runtime = all(
            self._installed.get(name) == version for name, version in manifest.runtime.items()
        )
        self.profile_id = manifest.profile_id
        self.dimension = manifest.dimension
        kind = ExecutionKind.REAL_MODEL if pinned_runtime else ExecutionKind.DEVELOPMENT_LOCAL
        self.execution_kind = kind.value
        self.fingerprint = domain_hash("dense-profile:v1", manifest.material(self._installed))
        self.tokenizer_fingerprint = manifest.tokenizer_fingerprint
        self._lock = threading.Lock()
        self._model: Any = None

    # -- status -------------------------------------------------------------
    @property
    def directory(self) -> Path:
        return self._directory

    def missing_files(self) -> tuple[str, ...]:
        return tuple(
            name for name in sorted(self._manifest.files) if not (self._directory / name).is_file()
        )

    def status(self) -> dict[str, Any]:
        return {
            "model_id": self._manifest.model_id,
            "revision": self._manifest.revision,
            "license": self._manifest.license,
            "device": self._manifest.device,
            "dtype": self._manifest.dtype,
            "max_seq_length": self._manifest.max_seq_length,
            "tokenizer_fingerprint": self.tokenizer_fingerprint,
            "runtime": dict(self._installed),
            "pinned_runtime": dict(self._manifest.runtime),
            "loaded": self._model is not None,
        }

    # -- loading ------------------------------------------------------------
    def verify_files(self) -> None:
        for name, expected in sorted(self._manifest.files.items()):
            path = self._directory / name
            if not path.is_file() or file_sha256(path) != expected:
                raise M07DomainError(
                    M07ErrorCode.PROFILE_FINGERPRINT_MISMATCH,
                    safe_details={"file": name, "model": self._manifest.model_id},
                )

    def _load(self) -> Any:
        with self._lock:
            if self._model is not None:
                return self._model
            self.verify_files()
            # Heavy optional runtime: imported on first use only.
            import torch
            from sentence_transformers import SentenceTransformer

            torch.set_num_threads(self._manifest.torch_threads)
            model = SentenceTransformer(
                str(self._directory),
                device=self._manifest.device,
                local_files_only=True,
                trust_remote_code=False,
            )
            model.max_seq_length = self._manifest.max_seq_length
            model.eval()
            if model.get_embedding_dimension() != self._manifest.dimension:
                raise M07DomainError(M07ErrorCode.DIMENSION_MISMATCH)
            logger.info(
                "L2-M07 dense profile loaded: model=%s revision=%s kind=%s",
                self._manifest.model_id,
                self._manifest.revision[:12],
                self.execution_kind,
            )
            self._model = model
            return model

    # -- encoding -----------------------------------------------------------
    def model_token_count(self, text: str) -> int:
        model = self._load()
        return len(model.tokenizer(text, add_special_tokens=True)["input_ids"])

    def _encode_one(self, model: Any, text: str) -> list[float]:
        if self.model_token_count(text) > self._manifest.max_seq_length:
            raise M07DomainError(
                M07ErrorCode.OVERSIZE_MODEL_LIMIT,
                safe_details={"limit": self._manifest.max_seq_length},
            )
        vector = model.encode(
            [text],
            batch_size=1,
            normalize_embeddings=self._manifest.normalize,
            convert_to_numpy=True,
            show_progress_bar=False,
        )[0]
        return [float(value) for value in vector.astype("float32").tolist()]

    def encode_documents(self, texts: Sequence[str]) -> Sequence[Sequence[float]]:
        model = self._load()
        return [self._encode_one(model, text) for text in texts]

    def encode_query(self, text: str) -> Sequence[float]:
        model = self._load()
        return self._encode_one(model, f"{self._manifest.query_prefix}{text}")


def compose_dense_encoder(
    profile: str, model_root: Path | None
) -> tuple[SentenceTransformerDenseEncoder | None, str | None]:
    """The configured encoder, or ``None`` with an operator-readable reason."""
    if profile == "none":
        return None, "DENSE_PROFILE_DISABLED"
    manifest = DENSE_MANIFESTS.get(profile)
    if manifest is None:
        return None, "DENSE_PROFILE_UNKNOWN"
    if model_root is None:
        return None, "DENSE_MODEL_ROOT_NOT_CONFIGURED"
    for module in ("torch", "sentence_transformers"):
        if importlib.util.find_spec(module) is None:
            return None, "DENSE_RUNTIME_NOT_INSTALLED"
    encoder = SentenceTransformerDenseEncoder(manifest, model_root)
    if encoder.missing_files():
        return None, "DENSE_MODEL_NOT_DOWNLOADED"
    return encoder, None


__all__ = [
    "BGE_M3_CPU_V1",
    "DENSE_MANIFESTS",
    "DenseModelManifest",
    "SentenceTransformerDenseEncoder",
    "compose_dense_encoder",
    "file_sha256",
    "installed_runtime",
]
