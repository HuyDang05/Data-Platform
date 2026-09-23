"""Publication status transitions for F007."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import pytest

from data_platform.layer1.domain.publication import create_publication
from data_platform.layer1.domain.publication_states import (
    PublicationStatus,
    apply_transition,
    can_transition,
)


def _now() -> datetime:
    return datetime(2026, 9, 23, tzinfo=UTC)


def test_create_publication_starts_pending_without_attempts() -> None:
    publication = create_publication(
        tenant_id="local-demo",
        asset_id=uuid4(),
        asset_version=1,
        mapping_version="catalog-mapping-f007-v1",
        projection_fingerprint="a" * 64,
        correlation_id=uuid4(),
        idempotency_key="f007-publish-0001",
        actor_id="steward-hr",
        created_at=_now(),
    )
    assert publication.status is PublicationStatus.PENDING
    assert publication.attempt_count == 0
    assert publication.catalog_ref is None


def test_pending_to_publishing_to_succeeded_is_legal() -> None:
    assert can_transition(PublicationStatus.PENDING, PublicationStatus.PUBLISHING)
    assert apply_transition(PublicationStatus.PUBLISHING, PublicationStatus.SUCCEEDED) is (
        PublicationStatus.SUCCEEDED
    )


def test_succeeded_must_not_return_to_publishing() -> None:
    assert not can_transition(PublicationStatus.SUCCEEDED, PublicationStatus.PUBLISHING)
    with pytest.raises(ValueError, match="illegal publication transition"):
        apply_transition(PublicationStatus.SUCCEEDED, PublicationStatus.PUBLISHING)


def test_publishing_can_retry_fail_or_conflict() -> None:
    assert can_transition(PublicationStatus.PUBLISHING, PublicationStatus.RETRYING)
    assert can_transition(PublicationStatus.PUBLISHING, PublicationStatus.FAILED)
    assert can_transition(PublicationStatus.PUBLISHING, PublicationStatus.CONFLICT)
    assert can_transition(PublicationStatus.RETRYING, PublicationStatus.PUBLISHING)
    assert can_transition(PublicationStatus.FAILED, PublicationStatus.PUBLISHING)


def test_transition_to_publishing_increments_attempt_count() -> None:
    now = _now()
    publication = create_publication(
        tenant_id="local-demo",
        asset_id=uuid4(),
        asset_version=1,
        mapping_version="catalog-mapping-f007-v1",
        projection_fingerprint="a" * 64,
        correlation_id=uuid4(),
        idempotency_key="f007-publish-0002",
        actor_id="steward-hr",
        created_at=now,
    )
    publishing = publication.transition(PublicationStatus.PUBLISHING, now=now)
    assert publishing.attempt_count == 1
    retrying = publishing.transition(PublicationStatus.RETRYING, now=now)
    assert retrying.attempt_count == 1
    again = retrying.transition(PublicationStatus.PUBLISHING, now=now)
    assert again.attempt_count == 2
