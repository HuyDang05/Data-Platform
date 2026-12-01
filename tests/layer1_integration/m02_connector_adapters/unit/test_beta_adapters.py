# ruff: noqa: ANN001, ANN003, ANN201, ANN202, RUF012

from bson import ObjectId

from data_platform.layer1_integration.m02_connector_adapters.infrastructure.provider_adapters import (
    GoogleDriveMetadataAdapter,
    MongoDBMetadataAdapter,
    S3MetadataAdapter,
)


class MongoClient:
    closed = False

    def command(self, name):
        return {"ok": 1, "command": name}

    def list_database_names(self):
        return ["shop"]

    def list_collections(self, database):
        return [
            {
                "name": "orders",
                "options": {"validator": {"$jsonSchema": {"bsonType": "object"}}},
                "estimatedDocumentCount": 12,
            }
        ]

    def list_indexes(self, database, collection):
        return [{"name": "_id_", "key": {"_id": 1}}]

    def sample_ids(self, database, collection, limit=32):
        assert (database, collection, limit) == ("shop", "orders", 32)
        return ["order-1", "order-2"]

    def close(self):
        self.closed = True


class S3Client:
    calls = []

    def head_bucket(self, **kwargs):
        self.calls.append(("HeadBucket", kwargs))
        return {}

    def list_objects_v2(self, **kwargs):
        self.calls.append(("ListObjectsV2", kwargs))
        return {
            "Contents": [
                {"Key": "reports/a.pdf", "Size": 42, "ETag": "v1", "ContentType": "application/pdf"}
            ]
        }


class DriveClient:
    calls = []

    def get_file(self, **kwargs):
        self.calls.append(kwargs)
        return {
            "id": kwargs["fileId"],
            "name": "root",
            "mimeType": "application/vnd.google-apps.folder",
            "trashed": False,
        }

    def list_files(self, **kwargs):
        self.calls.append(kwargs)
        return {
            "files": [{"id": "f1", "name": "a.pdf", "mimeType": "application/pdf", "size": "42"}]
        }


def test_mongodb_observes_only_bounded_ids_and_closes():
    client = MongoClient()
    adapter = MongoDBMetadataAdapter(client)
    facts, error = adapter.validate()
    page = adapter.discover()
    adapter.close()
    assert error is None and facts[0].status == "AVAILABLE"
    assert [item.kind.value for item in page.items] == ["COLLECTION", "INDEX"]
    collection = next(item for item in page.items if item.kind.value == "COLLECTION")
    assert collection.attributes["id_bson_type"] == "string"
    assert collection.attributes["id_bson_type_source"] == "OBSERVED_SAMPLE"
    assert "sampleIds:shop.orders" in page.operations
    assert client.closed


def test_mongodb_uses_auto_for_mixed_supported_collection_ids():
    client = MongoClient()
    client.sample_ids = lambda *_args, **_kwargs: [ObjectId(), "legacy-id"]

    collection = next(
        item
        for item in MongoDBMetadataAdapter(client, id_bson_type="auto").discover().items
        if item.kind.value == "COLLECTION"
    )

    assert collection.attributes["id_bson_type"] == "auto"
    assert collection.attributes["id_bson_type_source"] == "MIXED_SAMPLE"


def test_s3_never_exposes_object_read_operation():
    client = S3Client()
    adapter = S3MetadataAdapter(client, "thesis")
    assert adapter.validate()[1] is None
    page = adapter.discover()
    assert page.items[0].attributes["mime_type"] == "application/pdf"
    assert {name for name, _ in client.calls} == {"HeadBucket", "ListObjectsV2"}


def test_drive_uses_files_list_with_bounded_fields():
    client = DriveClient()
    adapter = GoogleDriveMetadataAdapter(client)
    assert adapter.validate()[1] is None
    page = adapter.discover()
    assert page.items[0].attributes["file_id"] == "f1"
    assert all("fields" in call and "content" not in call["fields"] for call in client.calls)
    list_calls = [call for call in client.calls if "q" in call]
    assert all(
        call["supportsAllDrives"] and call["includeItemsFromAllDrives"] for call in list_calls
    )
    assert all("trashed = false" in call["q"] for call in list_calls)


def test_failures_are_normalized_without_secret_text():
    class Broken(S3Client):
        def head_bucket(self, **kwargs):
            raise TimeoutError("credential=secret")

    facts, error = S3MetadataAdapter(Broken(), "x").validate()
    assert not facts and error is not None and error.code == "L1-PROVIDER-TIMEOUT"
    assert "secret" not in error.message
