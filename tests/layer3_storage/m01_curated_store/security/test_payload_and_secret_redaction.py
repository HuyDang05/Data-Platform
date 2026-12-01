from datetime import UTC, datetime

import pytest

from data_platform.layer3_storage.m01_curated_store.infrastructure.audit import MemoryAuditAppender
from data_platform.layer3_storage.m01_curated_store.ports import AuditEvent


@pytest.mark.security
def test_audit_accepts_identifiers_counts_but_rejects_payload_secret_keys() -> None:
    audit = MemoryAuditAppender()
    audit.append(
        AuditEvent(
            "WRITE",
            "org-1",
            "corr-1",
            "COMMITTED",
            datetime.now(UTC),
            (("manifest_id", "manifest-1"),),
            (("inserted", 1),),
        )
    )
    assert len(audit.events) == 1
    for key in ("body", "password", "secret", "token", "idempotency_key"):
        with pytest.raises(ValueError):
            audit.append(
                AuditEvent("WRITE", "org-1", "corr-1", "FAILED", datetime.now(UTC), ((key, "x"),))
            )
