"""Durable M07 repository and unit-of-work protocols."""

from __future__ import annotations

from typing import Any, Protocol


class Repository(Protocol):
    def get(self, organization_id: str, identity: str) -> Any | None: ...
    def add(self, value: Any) -> None: ...
    def compare_and_set(self, identity: str, expected_version: int, value: Any) -> bool: ...


class M07UnitOfWork(Protocol):
    sessions: Repository
    chunk_sets: Repository
    chunks: Repository
    citations: Repository
    links: Repository
    exclusions: Repository
    jobs: Repository
    descriptors: Repository
    shards: Repository
    cache: Repository
    checkpoints: Repository
    inbox: Repository
    effects: Repository
    outbox: Repository

    def __enter__(self) -> M07UnitOfWork: ...
    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None: ...
    def commit(self, fence: int) -> None: ...
    def rollback(self) -> None: ...


__all__ = ["M07UnitOfWork", "Repository"]
