from __future__ import annotations

from dataclasses import replace

import pytest
from googleapiclient.errors import HttpError
from httplib2 import Response

from data_platform.layer1_integration.m01_source_registry.infrastructure.credentials import (
    ServiceAccountMaterial,
)
from data_platform.layer1_integration.m02_connector_adapters.domain.drive_traversal import (
    DriveFolderWorkV1,
    DriveTraversalCheckpointV1,
)
from data_platform.layer1_integration.m02_connector_adapters.domain.errors import (
    ProviderMetadataError,
)
from data_platform.layer1_integration.m02_connector_adapters.domain.technical_metadata import (
    TechnicalItemKind,
)
from data_platform.layer1_integration.m02_connector_adapters.infrastructure import (
    google_drive as drive_runtime,
)
from data_platform.layer1_integration.m02_connector_adapters.infrastructure.google_drive import (
    DRIVE_METADATA_READONLY_SCOPE,
    GoogleDriveClientFactory,
    RestrictedGoogleDriveMetadataClient,
)
from data_platform.layer1_integration.m02_connector_adapters.infrastructure.provider_adapters import (
    GoogleDriveMetadataAdapter,
)


class _Request:
    def __init__(self, outcomes: list[object]) -> None:
        self.outcomes = outcomes
        self.calls: list[int] = []

    def execute(self, *, num_retries: int) -> object:
        self.calls.append(num_retries)
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


class _Files:
    def __init__(self, request: _Request) -> None:
        self.request = request
        self.calls: list[tuple[str, dict[str, object]]] = []

    def get(self, **kwargs: object) -> _Request:
        self.calls.append(("get", kwargs))
        return self.request

    def list(self, **kwargs: object) -> _Request:
        self.calls.append(("list", kwargs))
        return self.request


class _Service:
    def __init__(self, request: _Request) -> None:
        self.resource = _Files(request)
        self.closed = False

    def files(self) -> _Files:
        return self.resource

    def close(self) -> None:
        self.closed = True


def _http_error(status: int, reason: str | None = None) -> HttpError:
    detail = f',"errors":[{{"reason":"{reason}"}}]' if reason else ""
    content = f'{{"error":{{"message":"secret"{detail}}}}}'.encode()
    return HttpError(Response({"status": str(status)}), content)


def test_restricted_client_only_exposes_metadata_operations_and_disables_native_retries() -> None:
    request = _Request([{"id": "root"}, {"files": []}])
    service = _Service(request)
    client = RestrictedGoogleDriveMetadataClient(service)

    assert client.get_file(fileId="root", fields="id") == {"id": "root"}
    assert client.list_files(q="trashed = false", fields="files(id)") == {"files": []}
    assert request.calls == [0, 0]
    assert not hasattr(client, "download") and not hasattr(client, "export")
    client.close()
    assert service.closed


def test_factory_requests_only_drive_metadata_readonly_scope(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}
    service = _Service(_Request([]))

    class FakeCredentials:
        @staticmethod
        def from_service_account_info(info: object, *, scopes: object) -> object:
            captured.update(info=info, scopes=scopes)
            return object()

    def fake_build(api: str, version: str, **kwargs: object) -> _Service:
        captured.update(api=api, version=version, build=kwargs)
        return service

    monkeypatch.setattr(drive_runtime, "Credentials", FakeCredentials)
    monkeypatch.setattr(drive_runtime, "build", fake_build)
    material = ServiceAccountMaterial("reader@example.test", {"type": "service_account"})

    client = GoogleDriveClientFactory()(material, object())  # type: ignore[arg-type]

    assert captured["scopes"] == [DRIVE_METADATA_READONLY_SCOPE]
    assert (captured["api"], captured["version"]) == ("drive", "v3")
    assert isinstance(client, RestrictedGoogleDriveMetadataClient)


@pytest.mark.parametrize(
    ("status", "code"),
    [(401, "L1-CREDENTIAL-FAILED"), (403, "L1-PROVIDER-FORBIDDEN"), (404, "L1-SCOPE-NOT-FOUND")],
)
def test_non_retryable_http_failures_are_safely_normalized(status: int, code: str) -> None:
    request = _Request([_http_error(status)])
    client = RestrictedGoogleDriveMetadataClient(_Service(request))

    with pytest.raises(ProviderMetadataError) as failure:
        client.get_file(fileId="root")

    assert failure.value.code == code
    assert request.calls == [0]
    assert "secret" not in str(failure.value)


def test_rate_limit_and_server_failures_use_bounded_backoff() -> None:
    request = _Request([_http_error(429), _http_error(503), {"files": []}])
    delays: list[float] = []
    client = RestrictedGoogleDriveMetadataClient(
        _Service(request), sleep=delays.append, jitter=lambda: 0.0, max_attempts=3
    )

    assert client.list_files() == {"files": []}
    assert request.calls == [0, 0, 0]
    assert delays == [0.25, 0.5]


def test_google_quota_403_remains_distinct_from_authorization() -> None:
    request = _Request([_http_error(403, "quotaExceeded")])
    client = RestrictedGoogleDriveMetadataClient(_Service(request))

    with pytest.raises(ProviderMetadataError) as failure:
        client.list_files()

    assert failure.value.code == "L1-PROVIDER-QUOTA"
    assert request.calls == [0]


def test_timeout_is_normalized_without_retry() -> None:
    request = _Request([TimeoutError("secret provider detail")])
    client = RestrictedGoogleDriveMetadataClient(_Service(request))

    with pytest.raises(ProviderMetadataError) as failure:
        client.list_files()

    assert failure.value.code == "L1-PROVIDER-TIMEOUT"
    assert request.calls == [0]
    assert "secret" not in str(failure.value)


def test_checkpoint_round_trip_is_credential_free_and_rejects_secret_fields() -> None:
    checkpoint = DriveTraversalCheckpointV1(
        DriveFolderWorkV1("root", "Root", 0),
        "page-2",
        (DriveFolderWorkV1("child", "Root/Child", 1),),
        ("visited",),
        ("drive:file",),
        processed_pages=1,
        processed_items=2,
        processed_bytes=3,
    )
    payload = checkpoint.to_dict()

    assert DriveTraversalCheckpointV1.from_dict(payload) == checkpoint
    assert "credential" not in str(payload).lower()
    with pytest.raises(ValueError, match="credential fields"):
        DriveTraversalCheckpointV1.from_dict({**payload, "private_key": "do-not-store"})
    nested = {
        **payload,
        "pending_folder_queue": [{"folder_id": "x", "depth": 1, "credential": "x"}],
    }
    with pytest.raises(ValueError, match="credential fields"):
        DriveTraversalCheckpointV1.from_dict(nested)
    with pytest.raises(ValueError, match="unique"):
        replace(checkpoint, visited_folder_ids=("same", "same"))


class _TraversalClient:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    def get_file(self, **kwargs: object) -> dict[str, object]:
        return {
            "id": kwargs["fileId"],
            "mimeType": GoogleDriveMetadataAdapter.FOLDER_MIME,
            "driveId": "shared-1",
            "trashed": False,
        }

    def list_files(self, **kwargs: object) -> dict[str, object]:
        self.calls.append(kwargs)
        parent = str(kwargs["q"]).split("'")[1]
        token = kwargs.get("pageToken")
        if parent == "root-a" and token is None:
            return {
                "nextPageToken": "p2",
                "files": [
                    {
                        "id": "root-a",
                        "name": "Cycle",
                        "mimeType": GoogleDriveMetadataAdapter.FOLDER_MIME,
                        "driveId": "shared-1",
                    },
                    {
                        "id": "folder",
                        "name": "Folder",
                        "mimeType": GoogleDriveMetadataAdapter.FOLDER_MIME,
                        "driveId": "shared-1",
                    },
                    {
                        "id": "file-1",
                        "name": "a.pdf",
                        "mimeType": "application/pdf",
                        "driveId": "shared-1",
                    },
                ],
            }
        if parent == "root-a":
            return {
                "files": [
                    {
                        "id": "file-1",
                        "name": "duplicate.pdf",
                        "mimeType": "application/pdf",
                        "driveId": "shared-1",
                    }
                ]
            }
        if parent == "root-b":
            return {
                "files": [
                    {
                        "id": "file-2",
                        "name": "b.csv",
                        "mimeType": "text/csv",
                        "driveId": "shared-1",
                    },
                    {
                        "id": "trashed-file",
                        "name": "deleted.txt",
                        "mimeType": "text/plain",
                        "driveId": "shared-1",
                        "trashed": True,
                    },
                ]
            }
        return {
            "files": [
                {
                    "id": "deep",
                    "name": "deep.pdf",
                    "mimeType": "application/pdf",
                    "driveId": "shared-1",
                }
            ]
        }

    def close(self) -> None:
        return None


def test_bfs_resumes_pages_traverses_multiple_roots_and_deduplicates_by_stable_id() -> None:
    client = _TraversalClient()
    adapter = GoogleDriveMetadataAdapter(
        client,
        ("root-a", "root-b"),
        shared_drive_id="shared-1",
        max_depth=1,
    )
    assert adapter.validate()[1] is None
    checkpoint = adapter.initial_checkpoint()
    identities: list[str] = []
    kinds: dict[str, TechnicalItemKind] = {}
    while not checkpoint.complete:
        page = adapter.discover_checkpoint(checkpoint, page_size=2)
        identities.extend(item.qualified_name for item in page.items)
        kinds.update({item.qualified_name: item.kind for item in page.items})
        checkpoint = page.checkpoint

    assert identities.count("gdrive://shared-1/file-1") == 1
    assert {"gdrive://shared-1/file-2", "gdrive://shared-1/deep"} <= set(identities)
    assert any(call.get("pageToken") == "p2" for call in client.calls)
    assert all(
        call.get("corpora") == "drive" and call.get("driveId") == "shared-1"
        for call in client.calls
    )
    assert checkpoint.processed_pages == 4
    assert checkpoint.excluded_trashed_items == 1
    assert "gdrive://shared-1/trashed-file" not in identities
    assert kinds["gdrive://shared-1/folder"] is TechnicalItemKind.FOLDER
    assert kinds["gdrive://shared-1/file-1"] is TechnicalItemKind.FILE
