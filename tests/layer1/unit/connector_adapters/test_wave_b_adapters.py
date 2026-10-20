# ruff: noqa: ANN001, ANN003, ANN201

import pytest

from data_platform.layer1.connector_adapters.infrastructure.wave_b import (
    CassandraMetadataAdapter,
    DynamoDBMetadataAdapter,
    SharePointMetadataAdapter,
)


class DynamoClient:
    def __init__(self) -> None:
        self.closed = False
        self.requests = []

    def list_tables(self, **kwargs):
        self.requests.append(("ListTables", kwargs))
        return {"TableNames": ["orders"], "LastEvaluatedTableName": "orders"}

    def describe_table(self, **kwargs):
        self.requests.append(("DescribeTable", kwargs))
        return {
            "Table": {
                "KeySchema": [{"AttributeName": "pk", "KeyType": "HASH"}],
                "AttributeDefinitions": [{"AttributeName": "pk", "AttributeType": "S"}],
                "GlobalSecondaryIndexes": [{"IndexName": "by_customer"}],
                "BillingModeSummary": {"BillingMode": "PAY_PER_REQUEST"},
                "ItemCount": 12,
            }
        }

    def close(self):
        self.closed = True


class CassandraClient:
    closed = False

    def list_keyspaces(self, *, page_size, cursor):
        return {"items": [{"name": "sales"}], "next_cursor": "page-2"}

    def list_tables(self, keyspace):
        return [
            {
                "name": "orders",
                "partition_key": [{"name": "tenant_id", "type": "text"}],
                "clustering_key": [{"name": "created_at", "type": "timestamp"}],
                "columns": [{"name": "total", "type": "decimal"}],
                "indexes": [{"name": "orders_total_idx"}],
                "materialized_views": [],
            }
        ]

    def close(self):
        self.closed = True


class SharePointClient:
    def __init__(self) -> None:
        self.closed = False
        self.requests = []

    def get_site(self, site_id):
        self.requests.append(("site", site_id))
        return {"id": site_id, "displayName": "Thesis"}

    def list_drive_items(self, **kwargs):
        self.requests.append(("children", kwargs))
        return {
            "items": [
                {
                    "id": "f1",
                    "name": "report.pdf",
                    "file": {"mimeType": "application/pdf"},
                    "size": 42,
                    "eTag": "v1",
                    "lastModifiedDateTime": "2026-10-16T00:00:00Z",
                }
            ],
            "next_cursor": "next",
        }

    def close(self):
        self.closed = True


@pytest.mark.parametrize(
    "adapter,expected_operation",
    [
        (DynamoDBMetadataAdapter(DynamoClient()), "ListTables"),
        (CassandraMetadataAdapter(CassandraClient()), "system_schema"),
        (SharePointMetadataAdapter(SharePointClient(), "site", "drive"), "drive.children"),
    ],
)
def test_wave_b_metadata_conformance(adapter, expected_operation):
    facts, error = adapter.validate()
    page = adapter.discover(page_size=25)
    adapter.close()
    assert error is None and facts[0].status == "AVAILABLE"
    assert page.items and page.next_cursor
    assert expected_operation in page.operations
    assert all(
        "payload" not in item.attributes and "records" not in item.attributes for item in page.items
    )


def test_dynamodb_preserves_keys_indexes_capacity_and_pagination():
    client = DynamoClient()
    page = DynamoDBMetadataAdapter(client).discover(cursor="previous", page_size=10)
    metadata = page.items[0].attributes
    assert metadata["key_schema"][0]["KeyType"] == "HASH"
    assert metadata["global_secondary_indexes"][0]["IndexName"] == "by_customer"
    assert metadata["billing_mode"] == "PAY_PER_REQUEST"
    assert client.requests[0][1]["ExclusiveStartTableName"] == "previous"
    assert {name for name, _ in client.requests} == {"ListTables", "DescribeTable"}


def test_cassandra_preserves_schema_keys_and_types():
    item = CassandraMetadataAdapter(CassandraClient()).discover().items[0]
    assert item.attributes["keyspace"] == "sales"
    assert item.attributes["partition_key"][0]["type"] == "text"
    assert item.attributes["clustering_key"][0]["name"] == "created_at"
    assert item.attributes["columns"][0]["type"] == "decimal"


def test_sharepoint_uses_metadata_only_and_normalizes_files():
    client = SharePointClient()
    item = SharePointMetadataAdapter(client, "site", "drive").discover(cursor="cursor").items[0]
    assert item.kind.value == "FILE" and item.attributes["mime_type"] == "application/pdf"
    request = next(value for name, value in client.requests if name == "children")
    assert request["cursor"] == "cursor"
    assert not any(
        "download" in name.lower() or "content" in name.lower() for name, _ in client.requests
    )


@pytest.mark.parametrize(
    "adapter",
    [
        DynamoDBMetadataAdapter(
            type(
                "Broken",
                (),
                {
                    "list_tables": lambda *_a, **_k: (_ for _ in ()).throw(
                        TimeoutError("token=secret")
                    ),
                    "close": lambda _s: None,
                },
            )()
        ),
        CassandraMetadataAdapter(
            type(
                "Broken",
                (),
                {
                    "list_keyspaces": lambda *_a, **_k: (_ for _ in ()).throw(
                        ConnectionError("password=secret")
                    ),
                    "close": lambda _s: None,
                },
            )()
        ),
        SharePointMetadataAdapter(
            type(
                "Broken",
                (),
                {
                    "get_site": lambda *_a, **_k: (_ for _ in ()).throw(
                        RuntimeError("credential rejected: secret")
                    ),
                    "close": lambda _s: None,
                },
            )(),
            "site",
            "drive",
        ),
    ],
)
def test_wave_b_failures_are_safe(adapter):
    facts, error = adapter.validate()
    assert not facts and error is not None
    assert "secret" not in error.message and error.cause_fingerprint
