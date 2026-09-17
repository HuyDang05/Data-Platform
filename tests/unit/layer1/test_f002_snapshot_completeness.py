"""Phase 6 snapshot completeness and list/read race tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from io import BytesIO
from typing import Any
from unittest.mock import MagicMock
from uuid import UUID, uuid4

import pytest
from botocore.exceptions import ClientError  # type: ignore[import-untyped]

from data_platform.layer1.application.ports.connector import FileDiscoveryScan
from data_platform.layer1.application.ports.credentials import ResolvedObjectStoreCredential
from data_platform.layer1.application.use_cases.execute_operation import ExecuteFileDiscovery
from data_platform.layer1.contracts.errors import MetadataCollectionError
from data_platform.layer1.domain.metadata import IssueCode
from data_platform.layer1.domain.operation import OperationRun, OperationType
from data_platform.layer1.domain.scope import FileDiscoveryScope, FileScopeRule, ScopeEffect
from data_platform.layer1.domain.source import (
    AddressingStyle,
    FileCollectionConfiguration,
    RegisteredSource,
    SourceType,
)
from data_platform.layer1.infrastructure.object_store.connector import DirectObjectStoreConnector
from data_platform.shared.kernel.clock import FixedClock

NOW = datetime(2026, 9, 17, 8, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
RUN_ID = UUID("22222222-2222-4222-8222-222222222222")


def _inputs() -> tuple[FileCollectionConfiguration, FileDiscoveryScope]:
    configuration = FileCollectionConfiguration.create(
        tenant_id="tenant-a",
        source_id=SOURCE_ID,
        version_number=1,
        endpoint_origin="http://minio:9000",
        bucket="documents",
        root_prefix="root/",
        region=None,
        addressing_style=AddressingStyle.PATH,
        credential_ref="local://pdf-demo-readonly",
        created_by="tester",
        created_at=NOW,
    )
    scope = FileDiscoveryScope.create(
        tenant_id="tenant-a",
        source_id=SOURCE_ID,
        version_number=1,
        rules=(FileScopeRule(ScopeEffect.ALLOW, "**"),),
        created_by="tester",
        created_at=NOW,
    )
    return configuration, scope


class _DisappearingClient:
    def list_objects_v2(self, **_kwargs: object) -> dict[str, Any]:
        return {"Contents": [{"Key": "root/gone.pdf"}], "IsTruncated": False}

    def head_object(self, **_kwargs: object) -> object:
        raise ClientError(
            {"Error": {"Code": "NoSuchKey"}, "ResponseMetadata": {"HTTPStatusCode": 404}},
            "HeadObject",
        )

    def get_object(self, **_kwargs: object) -> dict[str, BytesIO]:
        return {"Body": BytesIO()}


@pytest.mark.unit
def test_disappeared_object_is_inconclusive_and_does_not_abort_complete_listing() -> None:
    configuration, scope = _inputs()
    connector = DirectObjectStoreConnector(
        FixedClock(NOW), client_factory=lambda *_, **__: _DisappearingClient()
    )

    scan = connector.collect_metadata(
        configuration,
        ResolvedObjectStoreCredential("key", "secret"),
        scope,
        deadline_at=NOW + timedelta(seconds=30),
    )

    assert scan.is_complete is True
    assert scan.observations == ()
    assert scan.inconclusive_relative_paths == frozenset({"gone.pdf"})
    assert scan.issues[0].code is IssueCode.FILE_DISAPPEARED_DURING_SCAN


@pytest.mark.unit
def test_incomplete_scan_never_reaches_publication() -> None:
    configuration, scope = _inputs()
    source = RegisteredSource.register(
        tenant_id="tenant-a",
        name="PDF Demo",
        endpoint_fingerprint=configuration.endpoint_fingerprint,
        created_at=NOW,
        source_id=SOURCE_ID,
        source_type=SourceType.PDF_COLLECTION,
    )
    run = OperationRun.queued(
        tenant_id="tenant-a",
        source_id=SOURCE_ID,
        operation_type=OperationType.DISCOVERY,
        configuration_version=1,
        scope_version=1,
        correlation_id=uuid4(),
        created_at=NOW,
        deadline_at=NOW + timedelta(seconds=30),
        run_id=RUN_ID,
    ).start(execution_token=RUN_ID, now=NOW)
    unit = MagicMock()
    unit.get_source.return_value = source
    unit.get_configuration.return_value = configuration
    unit.get_scope.return_value = scope
    unit.complete_discovery_failure.return_value = True
    repository = MagicMock()
    repository.transaction.return_value.__enter__.return_value = unit
    connector = MagicMock()
    connector.collect_metadata.return_value = FileDiscoveryScan(
        (), 1, 1, 0, 0, 0, is_complete=False
    )
    resolver = MagicMock()
    resolver.resolve.return_value = ResolvedObjectStoreCredential("key", "secret")

    outcome = ExecuteFileDiscovery(
        repository, resolver, connector, FixedClock(NOW + timedelta(seconds=1))
    ).execute(run, execution_token=RUN_ID)

    assert outcome.status == "failed"
    unit.publish_file_discovery.assert_not_called()
    assert (
        unit.complete_discovery_failure.call_args.kwargs["code"] == MetadataCollectionError().code
    )
