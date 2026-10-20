"""Metadata-only Wave B adapters with injected provider SDK clients.

The protocols deliberately expose only provider metadata operations. Credential resolution,
transport construction, deadlines and retry scheduling remain server-side composition concerns.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol

from ..application.ports import ValidationProviderFact
from ..domain.errors import AdapterFailure
from ..domain.technical_metadata import TechnicalItem, TechnicalItemKind, canonical_order
from .wave_a import DiscoveryPage, _failure


class DynamoDBMetadataClient(Protocol):
    def list_tables(self, **kwargs: Any) -> Mapping[str, Any]: ...
    def describe_table(self, *, TableName: str) -> Mapping[str, Any]: ...
    def close(self) -> None: ...


class CassandraMetadataClient(Protocol):
    def list_keyspaces(self, *, page_size: int, cursor: str | None) -> Mapping[str, Any]: ...
    def list_tables(self, keyspace: str) -> list[Mapping[str, Any]]: ...
    def close(self) -> None: ...


class SharePointMetadataClient(Protocol):
    def get_site(self, site_id: str) -> Mapping[str, Any]: ...
    def list_drive_items(
        self, *, site_id: str, drive_id: str, parent_id: str, page_size: int, cursor: str | None
    ) -> Mapping[str, Any]: ...
    def close(self) -> None: ...


class DynamoDBMetadataAdapter:
    """Discovers tables and declared key/index/capacity metadata; never reads items."""

    def __init__(self, client: DynamoDBMetadataClient) -> None:
        self._client = client

    def validate(self) -> tuple[tuple[ValidationProviderFact, ...], AdapterFailure | None]:
        try:
            self._client.list_tables(Limit=1)
            return (ValidationProviderFact("metadata_access", "AVAILABLE"),), None
        except Exception as error:
            return (), _failure("dynamodb", "VALIDATE_CONNECTION", error)

    def discover(self, cursor: str | None = None, page_size: int = 100) -> DiscoveryPage:
        try:
            request: dict[str, Any] = {"Limit": min(page_size, 100)}
            if cursor:
                request["ExclusiveStartTableName"] = cursor
            response = self._client.list_tables(**request)
            items: list[TechnicalItem] = []
            for table_name in response.get("TableNames", []):
                table = self._client.describe_table(TableName=str(table_name)).get("Table", {})
                safe = {
                    "table": table_name,
                    "key_schema": table.get("KeySchema", []),
                    "attribute_definitions": table.get("AttributeDefinitions", []),
                    "global_secondary_indexes": table.get("GlobalSecondaryIndexes", []),
                    "local_secondary_indexes": table.get("LocalSecondaryIndexes", []),
                    "billing_mode": table.get("BillingModeSummary", {}).get("BillingMode"),
                    "provisioned_throughput": {
                        key: table.get("ProvisionedThroughput", {}).get(key)
                        for key in ("ReadCapacityUnits", "WriteCapacityUnits")
                    },
                    "item_count_estimate": table.get("ItemCount"),
                }
                items.append(
                    TechnicalItem(
                        TechnicalItemKind.COLLECTION, f"dynamodb://{table_name}", None, safe
                    )
                )
            return DiscoveryPage(
                canonical_order(items),
                response.get("LastEvaluatedTableName"),
                ("ListTables", "DescribeTable"),
            )
        except Exception as error:
            raise RuntimeError(_failure("dynamodb", "DISCOVER_STRUCTURE", error).code) from None

    def close(self) -> None:
        self._client.close()


class CassandraMetadataAdapter:
    """Discovers system-schema metadata through a bounded client abstraction."""

    def __init__(self, client: CassandraMetadataClient) -> None:
        self._client = client

    def validate(self) -> tuple[tuple[ValidationProviderFact, ...], AdapterFailure | None]:
        try:
            self._client.list_keyspaces(page_size=1, cursor=None)
            return (ValidationProviderFact("metadata_access", "AVAILABLE"),), None
        except Exception as error:
            return (), _failure("cassandra", "VALIDATE_CONNECTION", error)

    def discover(self, cursor: str | None = None, page_size: int = 100) -> DiscoveryPage:
        try:
            response = self._client.list_keyspaces(page_size=min(page_size, 500), cursor=cursor)
            items: list[TechnicalItem] = []
            for keyspace in response.get("items", []):
                keyspace_name = str(keyspace["name"])
                for table in self._client.list_tables(keyspace_name):
                    table_name = str(table["name"])
                    parent = f"cassandra://{keyspace_name}"
                    items.append(
                        TechnicalItem(
                            TechnicalItemKind.COLLECTION,
                            f"{parent}/{table_name}",
                            parent,
                            {
                                "keyspace": keyspace_name,
                                "table": table_name,
                                "partition_key": table.get("partition_key", []),
                                "clustering_key": table.get("clustering_key", []),
                                "columns": table.get("columns", []),
                                "indexes": table.get("indexes", []),
                                "materialized_views": table.get("materialized_views", []),
                            },
                        )
                    )
            return DiscoveryPage(
                canonical_order(items), response.get("next_cursor"), ("system_schema",)
            )
        except Exception as error:
            raise RuntimeError(_failure("cassandra", "DISCOVER_STRUCTURE", error).code) from None

    def close(self) -> None:
        self._client.close()


class SharePointMetadataAdapter:
    """Uses Microsoft Graph site/drive item metadata without download content."""

    def __init__(
        self, client: SharePointMetadataClient, site_id: str, drive_id: str, root_id: str = "root"
    ) -> None:
        self._client, self._site_id, self._drive_id, self._root_id = (
            client,
            site_id,
            drive_id,
            root_id,
        )

    def validate(self) -> tuple[tuple[ValidationProviderFact, ...], AdapterFailure | None]:
        try:
            self._client.get_site(self._site_id)
            self._client.list_drive_items(
                site_id=self._site_id,
                drive_id=self._drive_id,
                parent_id=self._root_id,
                page_size=1,
                cursor=None,
            )
            return (ValidationProviderFact("metadata_access", "AVAILABLE"),), None
        except Exception as error:
            return (), _failure("sharepoint", "VALIDATE_CONNECTION", error)

    def discover(self, cursor: str | None = None, page_size: int = 100) -> DiscoveryPage:
        try:
            site = self._client.get_site(self._site_id)
            response = self._client.list_drive_items(
                site_id=self._site_id,
                drive_id=self._drive_id,
                parent_id=self._root_id,
                page_size=min(page_size, 200),
                cursor=cursor,
            )
            items = [
                TechnicalItem(
                    TechnicalItemKind.FILE if raw.get("file") else TechnicalItemKind.OBJECT,
                    f"sharepoint://{self._site_id}/{self._drive_id}/{raw['id']}",
                    f"sharepoint://{self._site_id}/{self._drive_id}/{self._root_id}",
                    {
                        "site_id": self._site_id,
                        "site_name": site.get("displayName"),
                        "drive_id": self._drive_id,
                        "item_id": raw["id"],
                        "name": raw.get("name"),
                        "folder": bool(raw.get("folder")),
                        "mime_type": raw.get("file", {}).get("mimeType"),
                        "size": raw.get("size"),
                        "version_id": raw.get("eTag"),
                        "modified_at": raw.get("lastModifiedDateTime"),
                    },
                )
                for raw in response.get("items", [])
            ]
            return DiscoveryPage(
                canonical_order(items), response.get("next_cursor"), ("sites.get", "drive.children")
            )
        except Exception as error:
            raise RuntimeError(_failure("sharepoint", "DISCOVER_STRUCTURE", error).code) from None

    def close(self) -> None:
        self._client.close()
