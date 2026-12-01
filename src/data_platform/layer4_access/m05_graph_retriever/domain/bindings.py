"""Exact graph snapshot bindings; no latest/fallback semantics."""

from __future__ import annotations

from dataclasses import dataclass

from .values import SelectorMode, VersionRef, checksum, nonempty


@dataclass(frozen=True, slots=True)
class SnapshotBinding:
    mode: SelectorMode
    binding_ref: str
    organization_id: str
    scope_key: str
    manifest_id: str
    manifest_version: int
    manifest_checksum: str
    receipt_id: str | None = None
    receipt_checksum: str | None = None
    head_token: str | None = None
    graph_projection_version: int | None = None
    attestation: VersionRef | None = None
    historical_access_reason: str | None = None
    history_permission: VersionRef | None = None

    def __post_init__(self) -> None:
        for name in ("binding_ref", "organization_id", "scope_key", "manifest_id"):
            nonempty(str(getattr(self, name)), name)
        if self.manifest_version < 1:
            raise ValueError("manifest_version must be positive")
        checksum(self.manifest_checksum, "manifest_checksum")
        if self.mode is SelectorMode.CURRENT:
            if any(
                item is None
                for item in (
                    self.receipt_id,
                    self.receipt_checksum,
                    self.head_token,
                    self.attestation,
                )
            ):
                raise ValueError("CURRENT requires receipt, head and attestation")
            checksum(str(self.receipt_checksum), "receipt_checksum")
            # L3-M03 binds CURRENT reads to the manifest checksum, not a projection version.
            if self.graph_projection_version is not None and self.graph_projection_version < 1:
                raise ValueError("graph_projection_version must be positive")
            if self.historical_access_reason is not None or self.history_permission is not None:
                raise ValueError("CURRENT cannot carry historical authorization")
        else:
            if self.historical_access_reason is None or self.history_permission is None:
                raise ValueError("PINNED requires historical reason and permission")
            nonempty(self.historical_access_reason, "historical_access_reason")
            if any(
                item is not None
                for item in (
                    self.receipt_id,
                    self.receipt_checksum,
                    self.head_token,
                    self.graph_projection_version,
                    self.attestation,
                )
            ):
                raise ValueError("PINNED cannot carry CURRENT authority")


__all__ = ["SnapshotBinding"]
