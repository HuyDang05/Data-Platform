"""Provider-owned factories used only by the Layer 1 composition root."""

from __future__ import annotations

from collections.abc import Callable
from typing import cast

from data_platform.layer1_integration.m01_source_registry.infrastructure.credentials import (
    ServiceAccountMaterial,
    UsernamePasswordMaterial,
)
from data_platform.layer1_integration.m02_connector_adapters.infrastructure.provider_adapters import (
    DriveMetadataClient,
    GoogleDriveMetadataAdapter,
    MongoDBMetadataAdapter,
)
from data_platform.layer1_integration.m03_validation_discovery.contracts.v1 import (
    OperationalSourceConfigV1,
)

from .mongodb import PyMongoMetadataClient


class MongoDBRuntimeFactory:
    def create(self, config: object, credential: object) -> MongoDBMetadataAdapter:
        source = cast(OperationalSourceConfigV1, config)
        material = cast(UsernamePasswordMaterial, credential)
        endpoint, scope = source.endpoint, source.scope
        return MongoDBMetadataAdapter(
            PyMongoMetadataClient(
                srv_host=str(endpoint["srv_host"]),
                database=str(endpoint["database"]),
                username=material.username,
                password=material.password,
                auth_source=material.auth_source,
                include_collections=tuple(scope.get("include_collections") or ()),
                exclude_collections=tuple(scope.get("exclude_collections") or ()),
            ),
            id_bson_type=str(scope.get("id_bson_type") or "auto"),
        )


class GoogleDriveRuntimeFactory:
    """Build a Drive metadata runtime only when a development client is injected."""

    def __init__(
        self,
        client_factory: Callable[
            [ServiceAccountMaterial, OperationalSourceConfigV1], DriveMetadataClient
        ]
        | None = None,
    ) -> None:
        self._client_factory = client_factory

    @property
    def available(self) -> bool:
        return self._client_factory is not None

    def create(self, config: object, credential: object) -> GoogleDriveMetadataAdapter:
        if self._client_factory is None:
            raise RuntimeError("Google Drive development runtime is not configured")
        source = cast(OperationalSourceConfigV1, config)
        material = cast(ServiceAccountMaterial, credential)
        roots = tuple(str(item) for item in source.scope.get("root_folder_ids") or ())
        if not roots:
            raise ValueError("Google Drive root_folder_ids is required")
        endpoint = getattr(source, "endpoint", {})
        return GoogleDriveMetadataAdapter(
            self._client_factory(material, source),
            roots,
            shared_drive_id=str(endpoint.get("shared_drive_id") or "") or None,
            recursive=bool(source.scope.get("recursive", True)),
            include_mime_types=tuple(
                str(item) for item in source.scope.get("include_mime_types") or ()
            ),
            include_shortcuts=bool(source.scope.get("include_shortcuts", False)),
            max_depth=int(source.scope.get("max_depth", 20)),
        )


__all__ = ["GoogleDriveRuntimeFactory", "MongoDBRuntimeFactory"]
