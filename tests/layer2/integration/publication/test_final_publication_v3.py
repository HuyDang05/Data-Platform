from datetime import UTC, datetime
from hashlib import sha256

import pytest

from data_platform.layer2.contracts.v3 import (
    ArtifactReceiptV3,
    ExactRefV3,
    FinalPublicationCommitRequestV3,
)
from data_platform.layer2.publication.infrastructure.final_publication_v3 import (
    FinalPublicationBridgeV3,
)

pytestmark = pytest.mark.integration

ZERO = "0" * 64


def _receipt(payload: bytes, **changes: object) -> ArtifactReceiptV3:
    values: dict[str, object] = {
        "receipt_id": "r",
        "organization_id": "org",
        "publication_key": "1" * 64,
        "manifest_id": "manifest",
        "manifest_checksum": "2" * 64,
        "artifact_id": "artifact",
        "artifact_version": 1,
        "payload_checksum": sha256(payload).hexdigest(),
        "size_bytes": len(payload),
        "durable_reference": "kms+object://bucket/key",
        "retention_class": "STANDARD",
        "committed_at": datetime(2026, 11, 6, tzinfo=UTC),
        "adapter_id": "encrypted-store",
        "environment_kind": "PRODUCTION_LIKE",
    }
    values.update(changes)
    return ArtifactReceiptV3.model_validate(values)


def _request() -> FinalPublicationCommitRequestV3:
    ref = ExactRefV3(id="manifest", version=1, checksum="2" * 64)
    return FinalPublicationCommitRequestV3(
        organization_id="org",
        publication_key="1" * 64,
        desired_manifest_ref=ref,
        desired_manifest_checksum="2" * 64,
        entries_root="3" * 64,
        entries_count=1,
        retention_dependencies_ref=ExactRefV3(id="retention", version=1, checksum=ZERO),
        authorized_caller_ref=ExactRefV3(id="caller", version=1, checksum=ZERO),
    )


def test_production_like_bridge_verifies_decrypted_plaintext_before_complete() -> None:
    payload = b"plaintext"
    receipt = _receipt(payload)
    bridge = FinalPublicationBridgeV3({("org", "1" * 64): (receipt,)}, lambda _: payload)
    assert bridge.prepare_commit(_request()).commit_state == "COMPLETE"


@pytest.mark.parametrize("change", [{"organization_id": "other"}, {"size_bytes": 99}])
def test_wrong_binding_or_plaintext_size_fails_closed(change: dict[str, object]) -> None:
    payload = b"plaintext"
    receipt = _receipt(payload, **change)
    bridge = FinalPublicationBridgeV3({("org", "1" * 64): (receipt,)}, lambda _: payload)
    with pytest.raises(ValueError):
        bridge.prepare_commit(_request())
