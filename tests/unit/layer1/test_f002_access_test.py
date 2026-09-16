"""Unit tests for F002/US2 S3 access testing and credential resolution."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from botocore.exceptions import (  # type: ignore[import-untyped]
    ClientError,
    EndpointConnectionError,
)

from data_platform.layer1.application.ports.credentials import (
    ResolvedObjectStoreCredential,
)
from data_platform.layer1.contracts.errors import (
    ConfigurationError,
    DependencyUnavailableError,
    SourceAuthenticationError,
    SourcePermissionError,
)
from data_platform.layer1.domain.scope import (
    FileDiscoveryScope,
    FileScopeRule,
    ScopeEffect,
)
from data_platform.layer1.domain.source import (
    AddressingStyle,
    FileCollectionConfiguration,
)
from data_platform.layer1.infrastructure.object_store.connector import (
    DirectObjectStoreConnector,
)
from data_platform.layer1.infrastructure.object_store.credentials import (
    LocalObjectStoreCredentialResolver,
)
from data_platform.shared.kernel.clock import FixedClock

NOW = datetime(2026, 9, 15, 8, 0, tzinfo=UTC)


class _SecretWrapper:
    def __init__(self, value: str) -> None:
        self._value = value

    def get_secret_value(self) -> str:
        return self._value


class _Settings:
    pdf_readonly_credential_ref = "local://pdf-demo-readonly"

    def __init__(
        self,
        access_key: str = "minio-access-key",
        secret_key: str = "minio-secret-key",  # noqa: S107 - synthetic test credential
        grant: bool = True,
    ) -> None:
        self._access_key = access_key
        self._secret_key = secret_key
        self._grant = grant

    def pdf_readonly_access_key(self) -> _SecretWrapper:
        if not self._grant:
            raise ValueError("Access key not granted")
        return _SecretWrapper(self._access_key)

    def pdf_readonly_secret_key(self) -> _SecretWrapper:
        if not self._grant:
            raise ValueError("Secret key not granted")
        return _SecretWrapper(self._secret_key)


def _configuration() -> FileCollectionConfiguration:
    return FileCollectionConfiguration.create(
        tenant_id="synthetic-tenant",
        source_id=uuid4(),
        version_number=1,
        endpoint_origin="http://minio:9000",
        bucket="f002-documents",
        root_prefix="documents/",
        region="us-east-1",
        addressing_style=AddressingStyle.PATH,
        credential_ref="local://pdf-demo-readonly",
        created_by="tester",
        created_at=NOW,
    )


def _scope(source_id: Any) -> FileDiscoveryScope:
    return FileDiscoveryScope.create(
        tenant_id="synthetic-tenant",
        source_id=source_id,
        version_number=1,
        rules=(FileScopeRule(ScopeEffect.ALLOW, "**/*.pdf"),),
        created_by="tester",
        created_at=NOW,
    )


@pytest.mark.unit
def test_object_store_credential_resolver_resolves_demo_reference() -> None:
    settings = _Settings(
        access_key="test-key",
        secret_key="super-secret",  # noqa: S106 - synthetic test credential
    )
    resolver = LocalObjectStoreCredentialResolver(settings)

    resolved = resolver.resolve("local://pdf-demo-readonly")

    assert isinstance(resolved, ResolvedObjectStoreCredential)
    assert resolved.access_key_id == "test-key"
    assert resolved.secret_access_key == "super-secret"  # noqa: S105
    assert "super-secret" not in repr(resolved)
    assert "test-key" not in repr(resolved)


@pytest.mark.unit
def test_object_store_credential_resolver_rejects_unauthorized_refs_and_missing_secrets() -> None:
    settings = _Settings()
    resolver = LocalObjectStoreCredentialResolver(settings)

    with pytest.raises(ConfigurationError):
        resolver.resolve("local://other-ref")

    unauthorized_resolver = LocalObjectStoreCredentialResolver(_Settings(grant=False))
    with pytest.raises(ConfigurationError):
        unauthorized_resolver.resolve("local://pdf-demo-readonly")


@pytest.mark.unit
def test_object_store_connector_probes_bucket_and_root_prefix_with_objects() -> None:
    fake_client = MagicMock()
    fake_client.head_bucket.return_value = {}
    fake_client.list_objects_v2.return_value = {
        "KeyCount": 1,
        "Contents": [{"Key": "documents/reports/annual-report.pdf"}],
    }
    fake_client.head_object.return_value = {}

    connector = DirectObjectStoreConnector(
        FixedClock(NOW),
        client_factory=lambda *_, **__: fake_client,
    )
    config = _configuration()
    credential = ResolvedObjectStoreCredential("key", "secret")
    scope = _scope(config.source_id)

    observation = connector.test_connection(
        config,
        credential,
        scope,
        deadline_at=NOW + timedelta(seconds=10),
    )

    assert observation.bucket == "f002-documents"
    assert observation.root_prefix == "documents/"
    assert observation.read_verification == "VERIFIED_OBJECT"
    fake_client.head_bucket.assert_called_once_with(Bucket="f002-documents")
    fake_client.list_objects_v2.assert_called_once_with(
        Bucket="f002-documents",
        Prefix="documents/",
        MaxKeys=1,
    )
    fake_client.head_object.assert_called_once_with(
        Bucket="f002-documents",
        Key="documents/reports/annual-report.pdf",
    )


@pytest.mark.unit
def test_object_store_connector_probes_empty_collection_as_unverified_empty() -> None:
    fake_client = MagicMock()
    fake_client.head_bucket.return_value = {}
    fake_client.list_objects_v2.return_value = {"KeyCount": 0, "Contents": []}

    connector = DirectObjectStoreConnector(
        FixedClock(NOW),
        client_factory=lambda *_, **__: fake_client,
    )
    config = _configuration()
    credential = ResolvedObjectStoreCredential("key", "secret")
    scope = _scope(config.source_id)

    observation = connector.test_connection(
        config,
        credential,
        scope,
        deadline_at=NOW + timedelta(seconds=10),
    )

    assert observation.read_verification == "UNVERIFIED_EMPTY"
    fake_client.head_object.assert_not_called()


@pytest.mark.unit
def test_object_store_connector_maps_provider_errors_to_typed_domain_errors() -> None:
    config = _configuration()
    credential = ResolvedObjectStoreCredential("key", "secret")
    scope = _scope(config.source_id)

    def _client_with_error(error: Exception) -> DirectObjectStoreConnector:
        mock = MagicMock()
        mock.head_bucket.side_effect = error
        return DirectObjectStoreConnector(FixedClock(NOW), client_factory=lambda *_, **__: mock)

    # 404 NoSuchBucket -> ConfigurationError
    no_bucket_error = ClientError(
        {"Error": {"Code": "NoSuchBucket", "Message": "The specified bucket does not exist"}},
        "HeadBucket",
    )
    with pytest.raises(ConfigurationError):
        _client_with_error(no_bucket_error).test_connection(
            config, credential, scope, deadline_at=NOW + timedelta(seconds=10)
        )

    # 403 AccessDenied -> SourcePermissionError
    denied_error = ClientError(
        {"Error": {"Code": "AccessDenied", "Message": "Access Denied"}},
        "HeadBucket",
    )
    with pytest.raises(SourcePermissionError):
        _client_with_error(denied_error).test_connection(
            config, credential, scope, deadline_at=NOW + timedelta(seconds=10)
        )

    # InvalidAccessKeyId -> SourceAuthenticationError
    auth_error = ClientError(
        {"Error": {"Code": "InvalidAccessKeyId", "Message": "The AWS Access Key Id is invalid"}},
        "HeadBucket",
    )
    with pytest.raises(SourceAuthenticationError):
        _client_with_error(auth_error).test_connection(
            config, credential, scope, deadline_at=NOW + timedelta(seconds=10)
        )

    # Connection error -> DependencyUnavailableError (retryable)
    with pytest.raises(DependencyUnavailableError) as exc_info:
        _client_with_error(
            EndpointConnectionError(endpoint_url="http://minio:9000")
        ).test_connection(config, credential, scope, deadline_at=NOW + timedelta(seconds=10))
    assert exc_info.value.retryable is True

    # Deadline exceeded
    connector = DirectObjectStoreConnector(FixedClock(NOW))
    with pytest.raises(DependencyUnavailableError):
        connector.test_connection(config, credential, scope, deadline_at=NOW - timedelta(seconds=1))
