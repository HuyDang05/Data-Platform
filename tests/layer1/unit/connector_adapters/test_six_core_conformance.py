# ruff: noqa: ANN001, ANN201

import pytest

from data_platform.layer1.connector_adapters.infrastructure.wave_a import (
    GoogleDriveMetadataAdapter,
    MongoDBMetadataAdapter,
    S3MetadataAdapter,
)
from data_platform.layer1.connector_adapters.infrastructure.wave_b import (
    CassandraMetadataAdapter,
    DynamoDBMetadataAdapter,
    SharePointMetadataAdapter,
)
from tests.layer1.unit.connector_adapters.test_wave_a_adapters import (
    DriveClient,
    MongoClient,
    S3Client,
)
from tests.layer1.unit.connector_adapters.test_wave_b_adapters import (
    CassandraClient,
    DynamoClient,
    SharePointClient,
)


@pytest.mark.parametrize(
    ("key", "factory"),
    [
        ("mongodb", lambda: MongoDBMetadataAdapter(MongoClient())),
        ("dynamodb", lambda: DynamoDBMetadataAdapter(DynamoClient())),
        ("cassandra", lambda: CassandraMetadataAdapter(CassandraClient())),
        ("s3-compatible", lambda: S3MetadataAdapter(S3Client(), "thesis")),
        ("google-drive", lambda: GoogleDriveMetadataAdapter(DriveClient())),
        ("sharepoint", lambda: SharePointMetadataAdapter(SharePointClient(), "site", "drive")),
    ],
)
def test_all_six_core_adapters_share_metadata_conformance(key, factory):
    adapter = factory()
    facts, failure = adapter.validate()
    page = adapter.discover(page_size=25)
    adapter.close()

    assert key
    assert failure is None and facts and facts[0].status == "AVAILABLE"
    assert page.items and isinstance(page.operations, tuple)
    assert all(item.qualified_name and item.kind.value for item in page.items)
    assert all(
        "payload" not in item.attributes and "records" not in item.attributes for item in page.items
    )
