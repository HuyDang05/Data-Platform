"""Final durable publication V3; distinct from intermediate V2 acknowledgement."""

import json
from datetime import datetime
from hashlib import sha256
from typing import Literal

from pydantic import Field

from data_platform.layer2.contracts.v1.common import Sha256, StrictContract


class ExactRefV3(StrictContract):
    """Versioned immutable reference owned by the cross-module contract package."""

    id: str = Field(min_length=1, max_length=256)
    version: int = Field(ge=1)
    checksum: Sha256


class FinalPublicationCommitRequestV3(StrictContract):
    schema_version: Literal["3.0"] = "3.0"
    organization_id: str = Field(min_length=1, max_length=64)
    publication_key: Sha256
    desired_manifest_ref: ExactRefV3
    desired_manifest_checksum: Sha256
    entries_root: Sha256
    entries_count: int = Field(ge=1)
    expected_head_ref: ExactRefV3 | None = None
    expected_head_revision: int | None = Field(default=None, ge=0)
    retention_dependencies_ref: ExactRefV3
    authorized_caller_ref: ExactRefV3


class ArtifactReceiptV3(StrictContract):
    schema_version: Literal["3.0"] = "3.0"
    receipt_id: str = Field(min_length=1, max_length=128)
    organization_id: str = Field(min_length=1, max_length=64)
    publication_key: Sha256
    manifest_id: str = Field(min_length=1, max_length=128)
    manifest_checksum: Sha256
    artifact_id: str = Field(min_length=1, max_length=256)
    artifact_version: int = Field(ge=1)
    payload_checksum: Sha256
    size_bytes: int = Field(ge=0)
    durable_reference: str = Field(min_length=1, max_length=1024)
    storage_status: Literal["DURABLE"] = "DURABLE"
    retention_class: str = Field(min_length=1, max_length=64)
    committed_at: datetime
    adapter_id: str = Field(min_length=1, max_length=128)
    environment_kind: Literal["DEVELOPMENT", "PRODUCTION_LIKE", "LAYER3"]


class BatchCommitReceiptV3(StrictContract):
    schema_version: Literal["3.0"] = "3.0"
    publication_key: Sha256
    manifest_ref: ExactRefV3
    receipt_set_root: Sha256
    receipt_set_count: int = Field(ge=0)
    desired_entries_root: Sha256
    desired_entries_count: int = Field(ge=1)
    commit_state: Literal["PENDING", "COMPLETE", "FAILED"]


class PublicationLifecycleCommandV3(StrictContract):
    schema_version: Literal["3.0"] = "3.0"
    command_id: str = Field(min_length=1, max_length=128)
    organization_id: str = Field(min_length=1, max_length=64)
    publication_key: Sha256
    manifest_ref: ExactRefV3
    action: Literal["REVOKE", "SUPERSEDE"]
    reason_code: str = Field(min_length=1, max_length=128)
    incident_ref: ExactRefV3 | None = None


def publication_entries_root(
    entries: tuple[tuple[str, int, str, int], ...],
) -> str:
    """Hash the exact sorted artifact identity/checksum/size set carried by a manifest."""
    material = sorted(entries, key=lambda item: (item[0], item[1]))
    return sha256(json.dumps(material, separators=(",", ":")).encode()).hexdigest()


__all__ = [
    "ArtifactReceiptV3",
    "BatchCommitReceiptV3",
    "ExactRefV3",
    "FinalPublicationCommitRequestV3",
    "PublicationLifecycleCommandV3",
    "publication_entries_root",
]
