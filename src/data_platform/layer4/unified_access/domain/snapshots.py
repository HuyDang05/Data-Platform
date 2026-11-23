"""Immutable per-scope snapshot binding set."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256

from .errors import SnapshotUnavailable


@dataclass(frozen=True, slots=True)
class SnapshotBinding:
    organization_id: str
    scope_key: str
    manifest_id: str
    manifest_version: int
    manifest_checksum: str
    receipt_id: str
    receipt_checksum: str


@dataclass(frozen=True, slots=True)
class SnapshotSet:
    bindings: tuple[SnapshotBinding, ...]

    def __post_init__(self) -> None:
        scopes = tuple(item.scope_key for item in self.bindings)
        if not scopes or len(scopes) != len(set(scopes)):
            raise SnapshotUnavailable("one unique binding per scope is required")
        if len({item.organization_id for item in self.bindings}) != 1:
            raise SnapshotUnavailable("snapshot set cannot cross organizations")

    @classmethod
    def exact(
        cls, expected_scopes: tuple[str, ...], bindings: tuple[SnapshotBinding, ...]
    ) -> SnapshotSet:
        value = cls(tuple(sorted(bindings, key=lambda item: item.scope_key)))
        if set(expected_scopes) != {item.scope_key for item in value.bindings}:
            raise SnapshotUnavailable("snapshot scopes do not match authorization")
        return value

    @property
    def root(self) -> str:
        material = "|".join(
            f"{item.scope_key}:{item.manifest_id}:{item.manifest_version}:{item.manifest_checksum}:{item.receipt_checksum}"
            for item in self.bindings
        )
        return sha256(material.encode()).hexdigest()


__all__ = ["SnapshotBinding", "SnapshotSet"]
