"""Explicit adapter readiness registry."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ReadinessRecord:
    ready: bool
    contract_version: str | None = None
    checkpoint: str | None = None


class StaticReadinessRegistry:
    def __init__(self, records: Mapping[str, ReadinessRecord]) -> None:
        self._records = dict(records)

    def update(self, name: str, record: ReadinessRecord) -> None:
        """Replace one dependency's record (a late-recovering store); whole-dict swap is atomic."""
        self._records = {**self._records, name: record}

    def dependency_ready(self, name: str) -> bool:
        return self._records.get(name, ReadinessRecord(False)).ready

    def contract_version(self, name: str) -> str | None:
        return self._records.get(name, ReadinessRecord(False)).contract_version

    def accepted_checkpoint(self, name: str) -> str | None:
        return self._records.get(name, ReadinessRecord(False)).checkpoint


__all__ = ["ReadinessRecord", "StaticReadinessRegistry"]
