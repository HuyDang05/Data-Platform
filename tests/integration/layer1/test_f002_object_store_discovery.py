"""Gold-fixture integration of S3 listing semantics and PDF inspection."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from io import BytesIO
from pathlib import Path
from typing import Any, cast
from uuid import uuid4

import pytest

from data_platform.layer1.application.ports.credentials import ResolvedObjectStoreCredential
from data_platform.layer1.domain.scope import FileDiscoveryScope, FileScopeRule, ScopeEffect
from data_platform.layer1.domain.source import AddressingStyle, FileCollectionConfiguration
from data_platform.layer1.infrastructure.object_store.connector import DirectObjectStoreConnector
from data_platform.shared.kernel.clock import FixedClock

NOW = datetime(2026, 9, 16, 8, tzinfo=UTC)
FIXTURE_ROOT = Path("infra/fixtures/pdf/v1")
MANIFEST = Path("infra/fixtures/pdf/gold-metadata-v1.json")


class _FixtureS3:
    def __init__(self, objects: dict[str, bytes]) -> None:
        self.objects = objects
        self.downloads: list[dict[str, object]] = []

    def list_objects_v2(self, **kwargs: object) -> dict[str, object]:
        keys = sorted(self.objects)
        page = 0 if "ContinuationToken" not in kwargs else 1
        selected = keys[:7] if page == 0 else keys[7:]
        return {
            "Contents": [{"Key": key, "ETag": f'"etag-{key}"'} for key in selected],
            "IsTruncated": page == 0,
            **({"NextContinuationToken": "page-2"} if page == 0 else {}),
        }

    def head_object(self, **kwargs: object) -> dict[str, object]:
        key = str(kwargs["Key"])
        return {
            "ContentLength": len(self.objects[key]),
            "ContentType": "text/plain" if key.endswith(".txt") else "application/octet-stream",
            "ETag": f'"etag-{key}"',
            "LastModified": NOW,
        }

    def get_object(self, **kwargs: object) -> dict[str, BytesIO]:
        self.downloads.append(kwargs)
        content = self.objects[str(kwargs["Key"])]
        return {"Body": BytesIO(content[:5] if kwargs.get("Range") else content)}


@pytest.mark.integration
def test_gold_collection_matches_reviewed_manifest() -> None:
    manifest = cast(dict[str, Any], json.loads(MANIFEST.read_text(encoding="utf-8")))
    source_id = uuid4()
    configuration = FileCollectionConfiguration.create(
        tenant_id="synthetic-tenant",
        source_id=source_id,
        version_number=1,
        endpoint_origin="http://minio:9000",
        bucket="f002-documents",
        root_prefix="documents/",
        region=None,
        addressing_style=AddressingStyle.PATH,
        credential_ref="local://pdf-demo-readonly",
        created_by="tester",
        created_at=NOW,
    )
    scope = FileDiscoveryScope.create(
        tenant_id="synthetic-tenant",
        source_id=source_id,
        version_number=1,
        rules=(
            FileScopeRule(ScopeEffect.ALLOW, "**"),
            FileScopeRule(ScopeEffect.DENY, "private/**"),
        ),
        created_by="tester",
        created_at=NOW,
    )
    objects = {
        "documents/" + path.relative_to(FIXTURE_ROOT).as_posix(): path.read_bytes()
        for path in FIXTURE_ROOT.rglob("*")
        if path.is_file()
    }
    client = _FixtureS3(objects)
    connector = DirectObjectStoreConnector(
        FixedClock(NOW), client_factory=lambda *_, **__: client
    )

    scan = connector.collect_metadata(
        configuration,
        ResolvedObjectStoreCredential("key", "secret"),
        scope,
        deadline_at=NOW + timedelta(seconds=30),
    )

    expected = manifest["expected_summary"]
    assert scan.examined_count == expected["examined_count"]
    assert scan.in_scope_count == expected["in_scope_count"]
    assert len(scan.observations) == expected["candidate_count"]
    assert scan.skipped_non_pdf_count == expected["skipped_non_pdf_count"]
    assert scan.warning_count == expected["warning_count"]
    assert scan.invalid_count == expected["invalid_count"]
    actual = {item.identity.relative_path: item for item in scan.observations}
    for entry in manifest["objects"]:
        if entry["candidate"]:
            item = actual[entry["relative_path"]]
            assert item.size_bytes == entry["size_bytes"]
            assert item.checksum.value == entry["sha256"]
            assert item.validation_status.value == entry["validation_status"]
    assert all("IfMatch" in call for call in client.downloads if "Range" not in call)
