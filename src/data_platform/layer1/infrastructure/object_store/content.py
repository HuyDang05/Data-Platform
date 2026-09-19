"""Load document bytes from the F002 object-store reference and verify checksum."""

from __future__ import annotations

from hashlib import sha256
from typing import cast
from uuid import UUID

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.application.ports.credentials import (
    CredentialResolverRegistry,
    ResolvedObjectStoreCredential,
)
from data_platform.layer1.application.ports.document_content import DocumentContent
from data_platform.layer1.contracts.errors import DocumentationContextError, Layer1V4ErrorCode
from data_platform.layer1.domain.metadata import CanonicalFileMetadata, DataAsset
from data_platform.layer1.domain.source import FileCollectionConfiguration, SourceType
from data_platform.layer1.infrastructure.object_store.connector import DirectObjectStoreConnector


class ObjectStoreDocumentContentLoader:
    def __init__(
        self,
        repository: CatalogRepository,
        credentials: CredentialResolverRegistry,
        connector: DirectObjectStoreConnector,
    ) -> None:
        self._repository = repository
        self._credentials = credentials
        self._connector = connector

    def load(
        self,
        asset: DataAsset,
        *,
        tenant_id: str,
        expected_checksum: str,
        expected_version: int,
    ) -> DocumentContent:
        del expected_version
        with self._repository.transaction() as unit:
            source = unit.get_source(tenant_id, asset.source_id)
            configuration = (
                unit.get_configuration(
                    tenant_id,
                    asset.source_id,
                    source.current_configuration_version,
                )
                if source is not None
                else None
            )
            versions = unit.list_versions(tenant_id, asset.id)
        if source is None or source.source_type is not SourceType.PDF_COLLECTION:
            raise DocumentationContextError(
                Layer1V4ErrorCode.CONTENT_REFERENCE_UNAVAILABLE,
                "Document content source is unavailable",
            )
        if not isinstance(configuration, FileCollectionConfiguration):
            raise DocumentationContextError(
                Layer1V4ErrorCode.CONTENT_REFERENCE_UNAVAILABLE,
                "Document content configuration is unavailable",
            )
        metadata = next(
            (
                version.canonical_metadata
                for version in versions
                if isinstance(version.canonical_metadata, CanonicalFileMetadata)
                and version.version_number == asset.current_version_number
            ),
            None,
        )
        if metadata is None:
            raise DocumentationContextError(
                Layer1V4ErrorCode.DOCUMENT_VERSION_NOT_FOUND,
                "Document version metadata is unavailable",
            )
        credential = self._credentials.resolve(
            SourceType.PDF_COLLECTION, configuration.credential_ref
        )
        prefix = configuration.root_prefix.strip("/")
        relative = metadata.identity.relative_path.lstrip("/")
        object_key = f"{prefix}/{relative}" if prefix else relative
        payload = self._connector.get_object_bytes(
            configuration,
            cast(ResolvedObjectStoreCredential, credential),
            object_key,
        )
        digest = sha256(payload).hexdigest()
        if digest != expected_checksum:
            raise DocumentationContextError(
                Layer1V4ErrorCode.CHECKSUM_MISMATCH,
                "Document content checksum does not match the catalog",
            )
        media = (
            metadata.detected_media_type
            or metadata.declared_media_type
            or "application/octet-stream"
        )
        return DocumentContent(
            canonical_reference=object_key,
            checksum_sha256=digest,
            media_type=media.split(";", 1)[0].strip(),
            payload=payload,
        )


class StaticDocumentContentLoader:
    """Test/seeder loader that never puts bytes on a queue message."""

    def __init__(self, contents: dict[UUID, DocumentContent]) -> None:
        self._contents = contents

    def load(
        self,
        asset: DataAsset,
        *,
        tenant_id: str,
        expected_checksum: str,
        expected_version: int,
    ) -> DocumentContent:
        del tenant_id, expected_version
        content = self._contents.get(asset.id)
        if content is None:
            raise DocumentationContextError(
                Layer1V4ErrorCode.CONTENT_REFERENCE_UNAVAILABLE,
                "Document content reference is unavailable",
            )
        digest = sha256(content.payload).hexdigest()
        if digest != expected_checksum or content.checksum_sha256 != expected_checksum:
            raise DocumentationContextError(
                Layer1V4ErrorCode.CHECKSUM_MISMATCH,
                "Document content checksum does not match the catalog",
            )
        return content
