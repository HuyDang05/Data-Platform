from datetime import UTC, datetime

import pytest

from data_platform.layer2_processing.m08_quality_review.domain.errors import (
    ConflictError,
    PublicationIntegrityError,
)
from data_platform.layer2_processing.m08_quality_review.domain.lifecycle import (
    ManifestHead,
    publish_allowed,
)
from data_platform.layer2_processing.m08_quality_review.domain.publication import (
    DesiredReceipt,
    DurableReceipt,
    PublicationIntent,
    verify_receipts,
)
from data_platform.layer2_processing.m08_quality_review.domain.retention import (
    RetentionPin,
    cleanup_allowed,
)
from data_platform.layer2_processing.m08_quality_review.domain.revocation import Revocation

pytestmark = pytest.mark.unit


def test_receipt_set_requires_exact_identity_checksum_size_and_binding() -> None:
    desired = (DesiredReceipt("a", 1, "c", 2),)
    actual = (DurableReceipt("org", "key", "manifest", "a", 1, "c", 2),)
    verify_receipts("org", "key", "manifest", desired, actual)
    with pytest.raises(PublicationIntegrityError):
        verify_receipts("org", "key", "manifest", desired, actual + actual)


def test_head_generation_retry_revoke_and_retention_are_fail_closed() -> None:
    head = ManifestHead("org", "scope", None).advance("m", 0)
    with pytest.raises(ConflictError):
        head.advance("m2", 0)
    with pytest.raises(ConflictError):
        publish_allowed(2, 1, False)
    intent = PublicationIntent("key", "m", "c", 3, datetime(2026, 11, 6, tzinfo=UTC))
    assert intent.retry(datetime(2026, 11, 6, tzinfo=UTC)).state == "PAUSED_DEPENDENCY"
    assert Revocation("m", 1, "SECURITY_ADMIN", "INCIDENT", "incident").denied
    assert not cleanup_allowed("ref", (RetentionPin("ref", "manifest"),), True, True)
