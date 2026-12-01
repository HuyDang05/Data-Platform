"""M02 raw-content adapters."""

from .local import LocalRawContentStore


def build_local_content_store(root: object, *, profile: str) -> LocalRawContentStore:
    from pathlib import Path

    if profile == "production":
        raise ValueError("local M02 content store is forbidden in production")
    if not isinstance(root, Path):
        raise TypeError("root must be a Path")
    return LocalRawContentStore(root)


__all__ = ["LocalRawContentStore", "build_local_content_store"]
