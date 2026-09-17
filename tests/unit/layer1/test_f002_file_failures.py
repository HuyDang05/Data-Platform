"""Phase 6 per-file classification and safe issue tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from io import BytesIO
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest

from data_platform.layer1.application.ports.credentials import ResolvedObjectStoreCredential
from data_platform.layer1.domain.metadata import IssueCode, ValidationStatus
from data_platform.layer1.domain.scope import FileDiscoveryScope, FileScopeRule, ScopeEffect
from data_platform.layer1.domain.source import AddressingStyle, FileCollectionConfiguration
from data_platform.layer1.infrastructure.object_store import pdf as pdf_module
from data_platform.layer1.infrastructure.object_store.connector import DirectObjectStoreConnector
from data_platform.layer1.infrastructure.object_store.pdf import inspect_pdf
from data_platform.shared.kernel.clock import FixedClock

NOW = datetime(2026, 9, 17, 8, tzinfo=UTC)
FIXTURES = Path("infra/fixtures/pdf/v1")


class _FixtureClient:
    def __init__(self, objects: dict[str, bytes]) -> None:
        self.objects = objects

    def list_objects_v2(self, **_kwargs: object) -> dict[str, Any]:
        return {"Contents": [{"Key": key} for key in self.objects], "IsTruncated": False}

    def head_object(self, **kwargs: object) -> dict[str, object]:
        key = str(kwargs["Key"])
        value = self.objects[key]
        media_type = "text/plain" if key.endswith(".txt") else "application/pdf"
        return {"ContentLength": len(value), "ContentType": media_type, "ETag": f'"{key}"'}

    def get_object(self, **kwargs: object) -> dict[str, BytesIO]:
        value = self.objects[str(kwargs["Key"])]
        return {"Body": BytesIO(value[:5] if kwargs.get("Range") else value)}


def _inputs() -> tuple[FileCollectionConfiguration, FileDiscoveryScope]:
    source_id = uuid4()
    return (
        FileCollectionConfiguration.create(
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
        ),
        FileDiscoveryScope.create(
            tenant_id="tenant-a",
            source_id=source_id,
            version_number=1,
            rules=(FileScopeRule(ScopeEffect.ALLOW, "**"),),
            created_by="tester",
            created_at=NOW,
        ),
    )


@pytest.mark.unit
def test_valid_encrypted_invalid_corrupted_and_non_pdf_are_isolated() -> None:
    objects = {
        "root/valid.pdf": (FIXTURES / "reports/annual-report.pdf").read_bytes(),
        "root/encrypted.pdf": (FIXTURES / "secured/encrypted.pdf").read_bytes(),
        "root/corrupted.pdf": (FIXTURES / "broken/corrupted.pdf").read_bytes(),
        "root/fake.pdf": (FIXTURES / "broken/fake.pdf").read_bytes(),
        "root/readme.txt": (FIXTURES / "notes/readme.txt").read_bytes(),
    }
    configuration, scope = _inputs()
    connector = DirectObjectStoreConnector(
        FixedClock(NOW), client_factory=lambda *_, **__: _FixtureClient(objects)
    )

    scan = connector.collect_metadata(
        configuration,
        ResolvedObjectStoreCredential("key", "secret"),
        scope,
        deadline_at=NOW + timedelta(seconds=30),
    )

    statuses = {item.identity.relative_path: item.validation_status for item in scan.observations}
    assert statuses == {
        "corrupted.pdf": ValidationStatus.CORRUPTED,
        "encrypted.pdf": ValidationStatus.ENCRYPTED,
        "fake.pdf": ValidationStatus.INVALID,
        "valid.pdf": ValidationStatus.VALID,
    }
    assert scan.skipped_non_pdf_count == 1
    assert {issue.code for issue in scan.issues} >= {
        IssueCode.ENCRYPTED_PDF,
        IssueCode.CORRUPTED_PDF,
        IssueCode.INVALID_PDF,
        IssueCode.UNSUPPORTED_FILE_TYPE,
    }
    assert all("password" not in issue.safe_message.casefold() for issue in scan.issues)


@pytest.mark.unit
def test_pdf_os_failure_is_classified_unreadable_without_raw_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_reader(*_args: object, **_kwargs: object) -> object:
        raise OSError("secret provider detail")

    monkeypatch.setattr(pdf_module, "PdfReader", fail_reader)
    result = inspect_pdf(BytesIO(b"%PDF-1.7\nsynthetic"))

    assert result.validation_status is ValidationStatus.UNREADABLE
