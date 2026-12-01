"""M03 content adapters with production-profile guard."""

from pathlib import Path

from data_platform.layer2_processing.m03_document_extraction.ports import ExtractionContentStore

from .artifacts import LocalDocumentArtifactStore
from .local import LocalExtractionContentStore


def build_local_content_store(profile: str, root: Path) -> ExtractionContentStore:
    if profile.lower() in {"production", "prod"}:
        raise RuntimeError("local M03 content store is forbidden in production")
    return LocalExtractionContentStore(root)


__all__ = [
    "LocalDocumentArtifactStore",
    "LocalExtractionContentStore",
    "build_local_content_store",
]
