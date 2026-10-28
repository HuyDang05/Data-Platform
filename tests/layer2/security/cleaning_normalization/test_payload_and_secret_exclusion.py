from uuid import UUID

from data_platform.layer2.cleaning_normalization.application.status import safe_status_payload
from data_platform.layer2.cleaning_normalization.ports import StatusIntent


def test_status_payload_contains_references_only() -> None:
    payload = safe_status_payload(
        StatusIntent("org", UUID(int=1), "SUCCEEDED", None, UUID(int=2), UUID(int=3), "a" * 64)
    )
    for canary in (b"document body", b"User@example.com", b"+84901234567", b"secret"):
        assert canary not in payload
    assert b"SUCCEEDED" in payload
