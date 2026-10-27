"""Fail-closed immutable bindings for an extraction session."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from .errors import BindingMismatch


@dataclass(frozen=True, slots=True)
class ExtractionBinding:
    organization_id: str
    run_id: UUID
    step_run_id: UUID
    source_id: UUID
    config_version_id: UUID
    manifest_id: UUID
    manifest_version: int
    reference_id: UUID
    asset_id: str
    adapter_key: str
    adapter_version: str
    adapter_checksum: str
    source_binding_digest: str
    raw_file_identity_digest: str | None = None
    parser_policy_digest: str | None = None
    checkpoint_reference_id: UUID | None = None

    def __post_init__(self) -> None:
        if not self.organization_id or not self.asset_id:
            raise ValueError("binding identifiers must not be empty")
        if self.manifest_version < 1:
            raise ValueError("manifest version must be positive")
        for value in (
            self.adapter_checksum,
            self.source_binding_digest,
            self.raw_file_identity_digest,
            self.parser_policy_digest,
        ):
            if value is not None and (len(value) != 64 or value.lower() != value):
                raise ValueError("binding digest must be lowercase SHA-256")

    def assert_same_source(self, other: ExtractionBinding) -> None:
        fields = (
            "organization_id",
            "run_id",
            "step_run_id",
            "source_id",
            "config_version_id",
            "manifest_id",
            "manifest_version",
            "reference_id",
            "asset_id",
            "adapter_key",
            "adapter_version",
            "adapter_checksum",
            "source_binding_digest",
        )
        if any(getattr(self, field) != getattr(other, field) for field in fields):
            raise BindingMismatch()

    def assert_same_extraction(self, other: ExtractionBinding) -> None:
        self.assert_same_source(other)
        if (
            self.raw_file_identity_digest != other.raw_file_identity_digest
            or self.parser_policy_digest != other.parser_policy_digest
        ):
            raise BindingMismatch()


__all__ = ["ExtractionBinding"]
