from datetime import UTC, datetime
from time import perf_counter

from data_platform.layer2.contracts.v3 import ArtifactReceiptV3
from data_platform.layer2.publication.infrastructure.final_publication_v3 import (
    FinalPublicationBridgeV3,
)

ZERO = "0" * 64


def _receipt(index: int) -> ArtifactReceiptV3:
    return ArtifactReceiptV3(
        receipt_id=f"r-{index}",
        organization_id="org",
        publication_key="1" * 64,
        manifest_id="manifest",
        manifest_checksum="2" * 64,
        artifact_id=f"artifact-{index}",
        artifact_version=1,
        payload_checksum=ZERO,
        size_bytes=0,
        durable_reference=f"memory://artifact-{index}",
        retention_class="TEST",
        committed_at=datetime(2026, 11, 6, tzinfo=UTC),
        adapter_id="test",
        environment_kind="DEVELOPMENT",
    )


def test_status_latency_and_receipt_pagination_stay_bounded() -> None:
    receipts = tuple(_receipt(index) for index in range(1001))
    bridge = FinalPublicationBridgeV3({("org", "1" * 64): receipts})
    started = perf_counter()
    first, cursor = bridge.read_receipts("org", "1" * 64, limit=500)
    second, cursor = bridge.read_receipts("org", "1" * 64, cursor=cursor, limit=500)
    third, cursor = bridge.read_receipts("org", "1" * 64, cursor=cursor, limit=500)
    assert (len(first), len(second), len(third), cursor) == (500, 500, 1, None)
    assert perf_counter() - started < 1.0
