"""Phase 5 exact object listing, selection and streaming checksum tests."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta
from io import BytesIO
from typing import Any
from uuid import uuid4

import pytest
from pypdf import PdfWriter

from data_platform.layer1.application.ports.credentials import ResolvedObjectStoreCredential
from data_platform.layer1.contracts.errors import MetadataCollectionError
from data_platform.layer1.domain.scope import FileDiscoveryScope, FileScopeRule, ScopeEffect
from data_platform.layer1.domain.source import AddressingStyle, FileCollectionConfiguration
from data_platform.layer1.infrastructure.object_store.connector import DirectObjectStoreConnector
from data_platform.shared.kernel.clock import FixedClock

NOW = datetime(2026, 9, 16, 8, tzinfo=UTC)


def _pdf() -> bytes:
    output = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.write(output)
    return output.getvalue()


def _inputs() -> tuple[FileCollectionConfiguration, FileDiscoveryScope]:
    source_id = uuid4()
    configuration = FileCollectionConfiguration.create(
        tenant_id="tenant-a",
        source_id=source_id,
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
        source_id=source_id,
        version_number=1,
        rules=(
            FileScopeRule(ScopeEffect.ALLOW, "**"),
            FileScopeRule(ScopeEffect.DENY, "private/**"),
        ),
        created_by="tester",
        created_at=NOW,
    )
    return configuration, scope


class _Client:
    def __init__(self, pages: list[dict[str, Any]], objects: dict[str, bytes]) -> None:
        self.pages = pages
        self.objects = objects
        self.list_calls: list[dict[str, object]] = []
        self.get_calls: list[dict[str, object]] = []

    def list_objects_v2(self, **kwargs: object) -> dict[str, Any]:
        self.list_calls.append(kwargs)
        return self.pages[len(self.list_calls) - 1]

    def head_object(self, **kwargs: object) -> dict[str, object]:
        key = str(kwargs["Key"])
        return {
            "ContentLength": len(self.objects[key]),
            "ContentType": "application/octet-stream",
            "ETag": f'"{key}"',
            "LastModified": NOW,
        }

    def get_object(self, **kwargs: object) -> dict[str, BytesIO]:
        self.get_calls.append(kwargs)
        value = self.objects[str(kwargs["Key"])]
        if kwargs.get("Range"):
            value = value[:5]
        return {"Body": BytesIO(value)}


@pytest.mark.unit
def test_listing_preserves_exact_identity_deduplicates_and_hashes_stream() -> None:
    valid = _pdf()
    objects = {
        "root/Reports/Đặc-Tả.PDF": valid,
        "root/no-extension": valid,
        "root/notes.txt": b"plain text",
        "root/private/secret.pdf": valid,
    }
    client = _Client(
        [
            {
                "Contents": [
                    {"Key": "root/Reports/Đặc-Tả.PDF"},
                    {"Key": "root/no-extension"},
                ],
                "IsTruncated": True,
                "NextContinuationToken": "page-2",
            },
            {
                "Contents": [
                    {"Key": "root/no-extension"},
                    {"Key": "root/notes.txt"},
                    {"Key": "root/private/secret.pdf"},
                ],
                "IsTruncated": False,
            },
        ],
        objects,
    )
    configuration, scope = _inputs()
    connector = DirectObjectStoreConnector(
        FixedClock(NOW), client_factory=lambda *_, **__: client
    )

    scan = connector.collect_metadata(
        configuration,
        ResolvedObjectStoreCredential("key", "secret"),
        scope,
        deadline_at=NOW + timedelta(seconds=30),
    )

    assert [item.identity.relative_path for item in scan.observations] == [
        "Reports/Đặc-Tả.PDF",
        "no-extension",
    ]
    assert scan.examined_count == 4
    assert scan.in_scope_count == 3
    assert scan.skipped_non_pdf_count == 1
    assert scan.observations[0].checksum.value == hashlib.sha256(valid).hexdigest()
    assert client.list_calls[0]["MaxKeys"] == 1000
    assert client.list_calls[1]["ContinuationToken"] == "page-2"
    full_gets = [call for call in client.get_calls if "Range" not in call]
    assert all("IfMatch" in call for call in full_gets)


@pytest.mark.unit
@pytest.mark.parametrize("continuation", [None, "same"])
def test_listing_rejects_missing_or_repeated_pagination_tokens(
    continuation: str | None,
) -> None:
    pages: list[dict[str, Any]] = [
        {"Contents": [], "IsTruncated": True, "NextContinuationToken": continuation}
    ]
    if continuation == "same":
        pages.append(
            {"Contents": [], "IsTruncated": True, "NextContinuationToken": "same"}
        )
    client = _Client(pages, {})
    configuration, scope = _inputs()
    connector = DirectObjectStoreConnector(
        FixedClock(NOW), client_factory=lambda *_, **__: client
    )

    with pytest.raises(MetadataCollectionError):
        connector.collect_metadata(
            configuration,
            ResolvedObjectStoreCredential("key", "secret"),
            scope,
            deadline_at=NOW + timedelta(seconds=30),
        )
