"""Gold-fixture vertical F002 flow: register, access, discover, publish, query."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from io import BytesIO
from pathlib import Path
from typing import Any, cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from sqlalchemy.orm import Session

from data_platform.layer1.application.ports.connector import CompleteDiscoverySnapshot, ScanCounters
from data_platform.layer1.application.ports.credentials import ResolvedObjectStoreCredential
from data_platform.layer1.contracts.v2.assets import (
    FileIdentityV2,
    asset_summary_v2,
    metadata_version_v2,
)
from data_platform.layer1.domain.metadata import canonicalize_file_observations
from data_platform.layer1.domain.operation import OperationRun, OperationState, OperationType
from data_platform.layer1.domain.scope import FileDiscoveryScope, FileScopeRule, ScopeEffect
from data_platform.layer1.domain.source import (
    AddressingStyle,
    FileCollectionConfiguration,
    RegisteredSource,
    SourceType,
)
from data_platform.layer1.infrastructure.db import repository as mapping
from data_platform.layer1.infrastructure.db.repository import SqlCatalogUnitOfWork
from data_platform.layer1.infrastructure.object_store.connector import DirectObjectStoreConnector
from data_platform.shared.kernel.clock import FixedClock

NOW = datetime(2026, 9, 17, 8, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
RUN_ID = UUID("22222222-2222-4222-8222-222222222222")
CONNECTION_RUN_ID = UUID("66666666-6666-4666-8666-666666666666")
FIXTURE_ROOT = Path("infra/fixtures/pdf/v1")
MANIFEST_PATH = Path("infra/fixtures/pdf/gold-metadata-v1.json")


class _ObjectStore:
    def __init__(self, objects: dict[str, bytes]) -> None:
        self.objects = objects

    def head_bucket(self, **_: object) -> dict[str, object]:
        return {}

    def list_objects_v2(self, **kwargs: object) -> dict[str, object]:
        keys = sorted(self.objects)
        if kwargs.get("MaxKeys") == 1:
            return {"Contents": [{"Key": keys[0]}], "IsTruncated": False}
        return {
            "Contents": [{"Key": key, "ETag": f'"{key}"'} for key in keys],
            "IsTruncated": False,
        }

    def head_object(self, **kwargs: object) -> dict[str, object]:
        key = str(kwargs["Key"])
        return {
            "ContentLength": len(self.objects[key]),
            "ContentType": "text/plain" if key.endswith(".txt") else "application/octet-stream",
            "ETag": f'"{key}"',
            "LastModified": NOW,
        }

    def get_object(self, **kwargs: object) -> dict[str, BytesIO]:
        content = self.objects[str(kwargs["Key"])]
        return {"Body": BytesIO(content[:5] if kwargs.get("Range") else content)}


@pytest.mark.e2e
def test_pdf_collection_vertical_happy_path_matches_gold_manifest() -> None:
    manifest = cast(dict[str, Any], json.loads(MANIFEST_PATH.read_text(encoding="utf-8")))
    configuration = FileCollectionConfiguration.create(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        version_number=1,
        endpoint_origin="http://minio:9000",
        bucket="f002-documents",
        root_prefix="documents/",
        region="us-east-1",
        addressing_style=AddressingStyle.PATH,
        credential_ref="local://pdf-demo-readonly",
        created_by="e2e-test",
        created_at=NOW,
    )
    scope = FileDiscoveryScope.create(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        version_number=1,
        rules=(
            FileScopeRule(ScopeEffect.ALLOW, "**"),
            FileScopeRule(ScopeEffect.DENY, "private/**"),
        ),
        created_by="e2e-test",
        created_at=NOW,
    )
    source = RegisteredSource.register(
        tenant_id="synthetic-tenant",
        name="PDF Gold Collection",
        endpoint_fingerprint=configuration.endpoint_fingerprint,
        created_at=NOW,
        source_id=SOURCE_ID,
        source_type=SourceType.PDF_COLLECTION,
    )
    objects = {
        "documents/" + path.relative_to(FIXTURE_ROOT).as_posix(): path.read_bytes()
        for path in FIXTURE_ROOT.rglob("*")
        if path.is_file()
    }
    object_store = _ObjectStore(objects)
    connector = DirectObjectStoreConnector(
        FixedClock(NOW), client_factory=lambda *_, **__: object_store
    )
    credential = ResolvedObjectStoreCredential("key", "secret")

    access = connector.test_connection(
        configuration,
        credential,
        scope,
        deadline_at=NOW + timedelta(seconds=30),
    )
    source = source.with_connection_result(
        configuration_version=1,
        run_id=CONNECTION_RUN_ID,
        succeeded=True,
        now=NOW + timedelta(seconds=1),
    )
    scan = connector.collect_metadata(
        configuration,
        credential,
        scope,
        deadline_at=NOW + timedelta(seconds=60),
    )
    candidates = canonicalize_file_observations(
        source.tenant_id, source.id, list(scan.observations)
    )
    expected = manifest["expected_summary"]
    snapshot = CompleteDiscoverySnapshot(
        source_type=SourceType.PDF_COLLECTION,
        configuration_version=1,
        scope_version=1,
        candidates=candidates,
        issues=(),
        present_identity_fingerprints=frozenset(
            candidate.external_identity_fingerprint for candidate in candidates
        ),
        inconclusive_identity_fingerprints=frozenset(),
        scan_counters=ScanCounters(
            examined_count=scan.examined_count,
            in_scope_count=scan.in_scope_count,
            candidate_count=len(candidates),
            added_count=len(candidates),
            unchanged_count=0,
            changed_count=0,
            reactivated_count=0,
            inconclusive_count=0,
            missing_count=0,
            skipped_non_pdf_count=scan.skipped_non_pdf_count,
            warning_count=scan.warning_count,
            invalid_count=scan.invalid_count,
            failed_item_count=scan.failed_item_count,
        ),
        completed_at=NOW + timedelta(seconds=2),
    )
    queued = OperationRun.queued(
        tenant_id=source.tenant_id,
        source_id=source.id,
        operation_type=OperationType.DISCOVERY,
        configuration_version=1,
        scope_version=1,
        correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
        created_at=NOW,
        deadline_at=NOW + timedelta(seconds=120),
        run_id=RUN_ID,
    )
    running = queued.start(execution_token=RUN_ID, now=NOW + timedelta(seconds=1))
    session = MagicMock()
    session.scalar.side_effect = [mapping._run_model(running), mapping._source_model(source)]
    session.scalars.return_value = ()
    unit = SqlCatalogUnitOfWork(cast(Session, session))

    terminal = unit.publish_file_discovery(
        source.tenant_id,
        RUN_ID,
        execution_token=RUN_ID,
        expected_row_version=running.row_version,
        snapshot=snapshot,
        now=snapshot.completed_at,
    )

    assert access.read_verification == "VERIFIED_OBJECT"
    assert terminal is not None and terminal.state is OperationState.SUCCEEDED
    assert terminal.result_summary is not None
    assert terminal.result_summary["candidate_count"] == expected["candidate_count"]
    asset_rows = session.add_all.call_args_list[0].args[0]
    version_rows = session.add_all.call_args_list[1].args[0]
    assert len(asset_rows) == len(version_rows) == expected["added_count"]
    summaries = [asset_summary_v2(mapping._asset_from_model(row)) for row in asset_rows]
    versions = [metadata_version_v2(mapping._metadata_from_model(row)) for row in version_rows]
    assert {item.last_observed_run_id for item in summaries} == {RUN_ID}
    assert {item.creating_run_id for item in versions} == {RUN_ID}
    assert {
        cast(FileIdentityV2, item.external_identity).relative_path for item in summaries
    } == {
        entry["relative_path"] for entry in manifest["objects"] if entry["candidate"]
    }
