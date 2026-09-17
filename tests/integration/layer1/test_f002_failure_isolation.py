"""Phase 6 atomic issue publication and rollback behavior."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from sqlalchemy.exc import SQLAlchemyError

from data_platform.layer1.domain.metadata import (
    AssetIssue,
    FileExternalIdentity,
    IssueCode,
    IssueSeverity,
    external_identity_fingerprint,
    stable_asset_issue_id,
)
from data_platform.layer1.infrastructure.db.repository import SqlCatalogRepository

NOW = datetime(2026, 9, 17, 8, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
RUN_ID = UUID("22222222-2222-4222-8222-222222222222")


def _issue() -> AssetIssue:
    identity = FileExternalIdentity("broken/fake.pdf")
    return AssetIssue(
        id=stable_asset_issue_id("tenant-a", RUN_ID, identity, IssueCode.INVALID_PDF),
        tenant_id="tenant-a",
        source_id=SOURCE_ID,
        run_id=RUN_ID,
        asset_id=None,
        metadata_version_id=None,
        canonical_path=identity.relative_path,
        path_fingerprint=external_identity_fingerprint(identity),
        code=IssueCode.INVALID_PDF,
        severity=IssueSeverity.ERROR,
        safe_message="Object does not contain a valid PDF structure",
        retryable=False,
        occurred_at=NOW,
    )


@pytest.mark.integration
def test_issue_insert_is_idempotent_within_catalog_transaction() -> None:
    session = MagicMock()
    session.scalars.side_effect = [(), (_issue().id,)]
    repository = SqlCatalogRepository(lambda: session)  # type: ignore[arg-type]

    with repository.transaction() as unit:
        unit.add_asset_issues((_issue(),))
        unit.add_asset_issues((_issue(),))

    assert session.add_all.call_count == 1
    session.commit.assert_called_once()


@pytest.mark.integration
def test_transaction_failure_rolls_back_issue_and_catalog_changes_together() -> None:
    session = MagicMock()
    session.scalars.return_value = ()
    session.commit.side_effect = SQLAlchemyError("commit failed")
    repository = SqlCatalogRepository(lambda: session)  # type: ignore[arg-type]

    with pytest.raises(SQLAlchemyError), repository.transaction() as unit:
        unit.add_asset_issues((_issue(),))

    session.rollback.assert_called_once()
    session.close.assert_called_once()
