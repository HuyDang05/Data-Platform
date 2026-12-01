"""Executable provider-boundary evidence using deterministic protocol emulators.

Live environments are optional; these tests prove the exact command surface, pagination and safe
projection independently from provider credentials.
"""

# ruff: noqa: ANN001, ANN003, ANN201, ANN204

from data_platform.layer1_integration.m02_connector_adapters.infrastructure.provider_adapters import (
    GoogleDriveMetadataAdapter,
    MongoDBMetadataAdapter,
    S3MetadataAdapter,
)


class MongoProtocolEmulator:
    def __init__(self):
        self.operations = []
        self.closed = False

    def command(self, name):
        self.operations.append(name)
        return {"ok": 1}

    def list_database_names(self):
        self.operations.append("listDatabaseNames")
        return ["sales"]

    def list_collections(self, database):
        self.operations.append("listCollections")
        return [{"name": "orders", "options": {}}]

    def list_indexes(self, database, collection):
        self.operations.append("listIndexes")
        return []

    def sample_ids(self, database, collection, limit=32):
        self.operations.append("sampleIds")
        return ["order-1"]

    def close(self):
        self.closed = True


class S3ProtocolEmulator:
    def __init__(self):
        self.operations = []

    def head_bucket(self, **kwargs):
        self.operations.append("HeadBucket")
        return {}

    def list_objects_v2(self, **kwargs):
        self.operations.append("ListObjectsV2")
        if kwargs.get("ContinuationToken"):
            return {"Contents": [{"Key": "b.pdf", "Size": 2}]}
        return {"Contents": [{"Key": "a.pdf", "Size": 1}], "NextContinuationToken": "page-2"}


class DriveProtocolEmulator:
    def __init__(self):
        self.operations = []

    def list_files(self, **kwargs):
        self.operations.append(("files.list", kwargs))
        return {"files": [{"id": "1", "name": "report.pdf", "mimeType": "application/pdf"}]}


def test_beta_provider_protocols_execute_identity_only_sampling_and_page_safely():
    mongo = MongoProtocolEmulator()
    mongo_adapter = MongoDBMetadataAdapter(mongo)
    assert mongo_adapter.validate()[1] is None and mongo_adapter.discover().items
    mongo_adapter.close()
    assert mongo.closed and "sampleIds" in mongo.operations
    assert not ({"findBusinessFields", "aggregate"} & set(mongo.operations))

    s3 = S3ProtocolEmulator()
    s3_adapter = S3MetadataAdapter(s3, "documents")
    first = s3_adapter.discover()
    second = s3_adapter.discover(first.next_cursor)
    assert first.next_cursor == "page-2" and second.next_cursor is None
    assert set(s3.operations) == {"ListObjectsV2"} and "GetObject" not in s3.operations

    drive = DriveProtocolEmulator()
    page = GoogleDriveMetadataAdapter(drive).discover()
    assert page.items[0].attributes["mime_type"] == "application/pdf"
    assert {operation for operation, _ in drive.operations} == {"files.list"}
    assert all("nextPageToken" in request["fields"] for _, request in drive.operations)
