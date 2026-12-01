from base64 import b64encode
from datetime import UTC, datetime
from typing import Any

import pytest
from bson import BSON

from data_platform.layer1_integration.contracts.v1 import (
    AssetReadDenied,
    StructuredAssetReadRequestV2,
)
from data_platform.layer1_integration.m01_source_registry.infrastructure.credentials import (
    UsernamePasswordMaterial,
)
from data_platform.layer1_integration.m02_connector_adapters.infrastructure.asset_readers import (
    MongoPublishedAssetReader,
)
from data_platform.layer2_processing.m02_ingestion.domain.errors import (
    BindingError,
    CursorError,
    PayloadLimitError,
    PermissionDeniedError,
    ReferenceInactiveError,
    SourceUnavailableError,
)
from data_platform.layer2_processing.m02_ingestion.infrastructure.layer1_reader import (
    _translate_reader_error,
)
from tests.layer1_integration.common.contract.test_l1_l2_contract_bridge import _publication


class Vault:
    def resolve_username_password(
        self, _reference: object, _organization: str
    ) -> UsernamePasswordMaterial:
        return UsernamePasswordMaterial("reader", "not-logged", "admin")


@pytest.mark.parametrize(
    ("owner_code", "expected"),
    [
        ("L1-ASSET-REFERENCE-INACTIVE", ReferenceInactiveError),
        ("L1-ASSET-CURSOR-INVALID", CursorError),
        ("L1-ASSET-PERMISSION-DENIED", PermissionDeniedError),
        ("L1-ASSET-TIMEOUT", SourceUnavailableError),
        ("L1-ASSET-SOURCE-UNAVAILABLE", SourceUnavailableError),
        ("L1-ASSET-RECORD-TOO-LARGE", PayloadLimitError),
        ("L1-ASSET-ID-TYPE-MISMATCH", BindingError),
        ("L1-ASSET-PUBLISHED-SCOPE-MISMATCH", BindingError),
    ],
)
def test_layer1_safe_failures_map_to_stable_m02_classes(
    owner_code: str, expected: type[Exception]
) -> None:
    assert isinstance(_translate_reader_error(AssetReadDenied(owner_code)), expected)


class Client:
    def __init__(self) -> None:
        self.after: list[object | None] = []

    def read_documents_keyset(
        self,
        database: str,
        collection: str,
        *,
        after_id: object | None,
        limit: int,
    ) -> tuple[dict[str, Any], ...]:
        assert (database, collection) == ("sales", "orders")
        self.after.append(after_id)
        values = ({"_id": "o-1", "n": 1}, {"_id": "o-2", "n": 2})
        return values if after_id is None else ()

    def observation_boundary(self) -> str:
        return "mongodb-operation-time:1"

    def close(self) -> None:
        return None


def request() -> tuple[StructuredAssetReadRequestV2, object, object]:
    payload = _publication().payload
    assert payload.kind == "MANIFEST_PUBLISHED"
    asset = payload.published_assets[0].model_copy(
        update={"provenance": {"provider": "mongodb", "id_bson_type": "string"}}
    )
    reference = payload.read_reference.model_copy(
        update={"expires_at": datetime(2026, 11, 27, tzinfo=UTC)}
    )
    return (
        StructuredAssetReadRequestV2(
            organization_id=asset.organization_id,
            source_id=asset.source_id,
            config_version_id=asset.config_version_id,
            manifest_id=asset.manifest_id,
            manifest_version=asset.manifest_version,
            reference_id=reference.reference_id,
            asset_id=asset.asset_id,
            adapter_pin=asset.adapter_pin,
            read_policy_version="1.0",
            max_records=1,
        ),
        reference,
        asset,
    )


@pytest.mark.contract
def test_v2_reader_uses_bound_keyset_and_lossless_bson() -> None:
    read, reference, asset = request()
    client = Client()
    reader = MongoPublishedAssetReader(
        Vault(),
        client_factory=lambda _host, _material: client,
        clock=lambda: datetime(2026, 10, 27, tzinfo=UTC),
    )
    first = reader.read_structured_batch_v2(read, reference, asset)  # type: ignore[arg-type]
    assert first.next_cursor and first.raw_bson_bytes == len(first.records[0].raw_bson)
    assert BSON(first.records[0].raw_bson).decode()["_id"] == "o-1"
    resumed = reader.read_structured_batch_v2(
        read.model_copy(update={"cursor": first.next_cursor}),
        reference,
        asset,  # type: ignore[arg-type]
    )
    assert resumed.next_cursor is None and client.after == [None, "o-1"]


@pytest.mark.contract
def test_v2_reader_auto_binding_accepts_supported_seeded_string_ids() -> None:
    read, reference, asset = request()
    asset = asset.model_copy(
        update={"provenance": {"id_bson_type": "auto", "id_bson_type_source": "EMPTY_COLLECTION"}}
    )
    reader = MongoPublishedAssetReader(
        Vault(),
        client_factory=lambda _host, _material: Client(),
        clock=lambda: datetime(2026, 10, 27, tzinfo=UTC),
    )

    batch = reader.read_structured_batch_v2(read, reference, asset)  # type: ignore[arg-type]

    assert batch.records and BSON(batch.records[0].raw_bson).decode()["_id"] == "o-1"


@pytest.mark.contract
def test_v2_reader_repairs_unobserved_legacy_object_id_default_without_data_rewrite() -> None:
    read, reference, asset = request()
    asset = asset.model_copy(update={"provenance": {"id_bson_type": "objectId"}})
    reader = MongoPublishedAssetReader(
        Vault(),
        client_factory=lambda _host, _material: Client(),
        clock=lambda: datetime(2026, 10, 27, tzinfo=UTC),
    )

    batch = reader.read_structured_batch_v2(read, reference, asset)  # type: ignore[arg-type]

    assert batch.records


@pytest.mark.contract
def test_v2_reader_keeps_observed_manifest_id_type_fail_closed() -> None:
    read, reference, asset = request()
    asset = asset.model_copy(
        update={
            "provenance": {
                "id_bson_type": "objectId",
                "id_bson_type_source": "OBSERVED_SAMPLE",
            }
        }
    )
    reader = MongoPublishedAssetReader(
        Vault(),
        client_factory=lambda _host, _material: Client(),
        clock=lambda: datetime(2026, 10, 27, tzinfo=UTC),
    )

    with pytest.raises(AssetReadDenied, match="L1-ASSET-ID-TYPE-MISMATCH"):
        reader.read_structured_batch_v2(read, reference, asset)  # type: ignore[arg-type]


@pytest.mark.contract
def test_v2_cursor_binding_and_current_revocation_fail_closed() -> None:
    read, reference, asset = request()
    reader = MongoPublishedAssetReader(
        Vault(),
        client_factory=lambda _host, _material: Client(),
        current_authorizer=lambda _request: (
            reference.model_copy(
                update={
                    "status": "REVOKED",
                    "revoked_at": datetime(2026, 10, 27, tzinfo=UTC),
                    "revoke_reason": "REVOKED",
                }
            ),
            asset,
        ),
        clock=lambda: datetime(2026, 10, 27, tzinfo=UTC),
    )
    with pytest.raises(AssetReadDenied, match="REFERENCE-INACTIVE"):
        reader.read_structured_batch_v2(read, reference, asset)  # type: ignore[arg-type]


def test_base64_fixture_represents_raw_bson_not_stringified_json() -> None:
    raw = BSON.encode({"_id": "o-1", "n": 1})
    assert b64encode(raw) and BSON(raw).decode()["n"] == 1
