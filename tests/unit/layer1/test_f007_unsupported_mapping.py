"""US10: PDF/REST/MCP mapping is declared but P1 publish is unsupported."""

from __future__ import annotations

from pathlib import Path
from uuid import UUID, uuid4

import pytest

from data_platform.layer1.application.use_cases.enqueue_publication import EnqueuePublication
from data_platform.layer1.application.use_cases.execute_publication import ExecutePublication
from data_platform.layer1.contracts.errors import Layer1V7ErrorCode, PublicationContractError
from data_platform.layer1.domain.catalog_projection import (
    P3_DECLARED_MAPPING_KEYS,
    declared_catalog_mapping_intent,
    mapping_key_for_asset_type,
    p1_catalog_mapping_supported,
    require_p1_catalog_mapping,
)
from data_platform.layer1.domain.metadata import (
    ApiOperationIdentity,
    AssetType,
    CanonicalCapabilityMetadata,
    CanonicalFileMetadata,
    Checksum,
    ChecksumStatus,
    DataAsset,
    FileExternalIdentity,
    FileSourceProperties,
    McpToolIdentity,
    MetadataVersion,
    ObservationStatus,
    PdfProperties,
    ToolExecutionPolicy,
    ToolRiskClassification,
    ValidationStatus,
)
from data_platform.layer1.domain.publication import create_publication
from data_platform.layer1.domain.publication_eligibility import (
    PublicationEligibilityInput,
    assert_publication_eligible,
)
from data_platform.layer1.infrastructure.catalog.fake import FakeCatalog
from data_platform.layer1.infrastructure.catalog.openmetadata_rest import OpenMetadataRestCatalog
from data_platform.layer1.infrastructure.publication.file_policy import (
    FileCatalogMapping,
    FilePublicationPolicy,
)
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.test_f005_rule_only import NOW, SOURCE_ID, TENANT
from integration.layer1.test_f007_publish_sql import (
    _AllowPublishers,
    _context,
    _MemoryPublisher,
    _PubUnit,
    _Repo,
    _tbl24,
)

_BOOTSTRAP = (
    Path(__file__).resolve().parents[3] / "src" / "data_platform" / "bootstrap.py"
)
_VERIFIED = (
    {"status": "VERIFIED", "effective": True, "annotation_type": "OWNER", "verified_value": "hr"},
)


def _eligible(**overrides: object) -> PublicationEligibilityInput:
    payload = {
        "caller_tenant_id": "local-demo",
        "asset_tenant_id": "local-demo",
        "asset_version": 1,
        "asset_exists": True,
        "trust_state": "VERIFIED",
        "lifecycle": "ACTIVE",
        "glossary_approved": True,
        "unresolved_security_conflict": False,
        "asset_type": "TABLE",
        "mapping_supported": True,
        "allow_verified": True,
        "allow_provisional": False,
    }
    payload.update(overrides)
    return PublicationEligibilityInput(**payload)  # type: ignore[arg-type]


def _pdf_pair(asset_id: UUID) -> tuple[DataAsset, MetadataVersion]:
    identity = FileExternalIdentity("manuals/guide.pdf")
    metadata = CanonicalFileMetadata(
        identity=identity,
        display_name="guide.pdf",
        extension="pdf",
        size_bytes=42,
        declared_media_type="application/pdf",
        detected_media_type="application/pdf",
        checksum=Checksum(ChecksumStatus.AVAILABLE, "SHA-256", "a" * 64),
        validation_status=ValidationStatus.VALID,
        pdf=PdfProperties("1.7", 2, False, False, "Guide", None),
        source_properties=FileSourceProperties(NOW, '"etag"', "version-1"),
    )
    asset = DataAsset(
        id=asset_id,
        tenant_id=TENANT,
        source_id=SOURCE_ID,
        external_identity=identity,
        external_identity_fingerprint="a" * 64,
        display_name="guide.pdf",
        asset_type=AssetType.PDF_DOCUMENT,
        observation_status=ObservationStatus.ACTIVE,
        current_metadata_version_id=uuid4(),
        current_version_number=1,
        current_fingerprint="b" * 64,
        first_seen_at=NOW,
        last_observed_at=NOW,
        last_observed_run_id=uuid4(),
        row_version=1,
        current_validation_status=ValidationStatus.VALID,
    )
    version = MetadataVersion(
        id=uuid4(),
        tenant_id=TENANT,
        source_id=SOURCE_ID,
        asset_id=asset_id,
        version_number=1,
        fingerprint="c" * 64,
        predecessor_version_id=None,
        creating_run_id=uuid4(),
        canonical_metadata=metadata,
        structured_diff=(),
        observed_at=NOW,
        created_at=NOW,
    )
    return asset, version


def _capability_pair(
    asset_id: UUID,
    *,
    asset_type: AssetType,
    identity: ApiOperationIdentity | McpToolIdentity,
    display_name: str,
) -> tuple[DataAsset, MetadataVersion]:
    metadata = CanonicalCapabilityMetadata(
        asset_type=asset_type,
        identity=identity,
        display_name=display_name,
        metadata={"safety": "HUMAN_APPROVAL_REQUIRED"} if asset_type is AssetType.MCP_TOOL else {},
        provenance={"listed_only": True},
    )
    extra: dict[str, object] = {}
    if asset_type is AssetType.MCP_TOOL:
        extra["current_tool_risk"] = ToolRiskClassification.SIDE_EFFECTING
        extra["current_execution_policy"] = ToolExecutionPolicy.HUMAN_APPROVAL_REQUIRED
    asset = DataAsset(
        id=asset_id,
        tenant_id=TENANT,
        source_id=SOURCE_ID,
        external_identity=identity,
        external_identity_fingerprint="a" * 64,
        display_name=display_name,
        asset_type=asset_type,
        observation_status=ObservationStatus.ACTIVE,
        current_metadata_version_id=uuid4(),
        current_version_number=1,
        current_fingerprint="b" * 64,
        first_seen_at=NOW,
        last_observed_at=NOW,
        last_observed_run_id=uuid4(),
        row_version=1,
        **extra,  # type: ignore[arg-type]
    )
    version = MetadataVersion(
        id=uuid4(),
        tenant_id=TENANT,
        source_id=SOURCE_ID,
        asset_id=asset_id,
        version_number=1,
        fingerprint="c" * 64,
        predecessor_version_id=None,
        creating_run_id=uuid4(),
        canonical_metadata=metadata,
        structured_diff=(),
        observed_at=NOW,
        created_at=NOW,
    )
    return asset, version


def _enqueue_unsupported(asset: DataAsset, version: MetadataVersion, catalog: FakeCatalog) -> None:
    unit = _PubUnit({asset.id: asset}, {(asset.id, 1): version}, verified=list(_VERIFIED))
    dispatcher = _MemoryPublisher()
    enqueue = EnqueuePublication(
        _Repo(unit),
        FileCatalogMapping(),
        FilePublicationPolicy().load(),
        _AllowPublishers(),
        dispatcher,
        FixedClock(NOW),
    )
    with pytest.raises(PublicationContractError) as error:
        enqueue.execute(
            asset.id,
            asset_version=1,
            expected_catalog_version=1,
            idempotency_key=f"f007-map-{asset.asset_type.value}",
            context=_context(),
        )
    assert error.value.code == Layer1V7ErrorCode.CATALOG_MAPPING_UNSUPPORTED.value
    assert dispatcher.messages == []
    assert catalog.upsert_count == 0
    assert catalog.entity_count() == 0
    assert unit.publications == {}


def test_p3_mapping_keys_are_declared_and_unsupported() -> None:
    mapping = FileCatalogMapping()
    loaded = mapping.load()["asset_types"]
    for key in P3_DECLARED_MAPPING_KEYS:
        assert key in loaded
        assert loaded[key]["supported"] is False
        intent = declared_catalog_mapping_intent(key)
        assert intent["supported"] is False
        assert mapping.is_supported(key) is False
        assert p1_catalog_mapping_supported(key) is False
    assert mapping.auto_invoke("MCP_TOOL") is False
    assert mapping.safety_policy("MCP_TOOL") == "HUMAN_APPROVAL_REQUIRED"
    pdf_intent = declared_catalog_mapping_intent("PDF_DOCUMENT")
    assert pdf_intent["catalog_kind"] == "CONTAINER"
    assert pdf_intent["embed_content"] is False
    rest_intent = declared_catalog_mapping_intent("API_OPERATION")
    assert rest_intent["catalog_kind"] == "API"
    assert rest_intent["invoke_endpoint"] is False
    mcp_intent = declared_catalog_mapping_intent("MCP_TOOL")
    assert mcp_intent["auto_invoke"] is False
    assert mcp_intent["safety_policy"] == "HUMAN_APPROVAL_REQUIRED"
    with pytest.raises(PublicationContractError) as error:
        require_p1_catalog_mapping("PDF_DOCUMENT")
    assert error.value.code == Layer1V7ErrorCode.CATALOG_MAPPING_UNSUPPORTED.value
    with pytest.raises(PublicationContractError) as unknown:
        declared_catalog_mapping_intent("UNKNOWN_KIND")
    assert unknown.value.code == Layer1V7ErrorCode.CATALOG_MAPPING_UNSUPPORTED.value
    assert mapping_key_for_asset_type("PDF_DOCUMENT") == "PDF"
    assert mapping.load()["unsupported_error_code"] == "CATALOG_MAPPING_UNSUPPORTED"


def test_eligibility_rejects_p3_types_without_silent_drop() -> None:
    for asset_type in ("PDF", "REST_OPERATION", "MCP_TOOL", "MCP_RESOURCE"):
        with pytest.raises(PublicationContractError) as error:
            assert_publication_eligible(_eligible(asset_type=asset_type, mapping_supported=False))
        assert error.value.code == Layer1V7ErrorCode.CATALOG_MAPPING_UNSUPPORTED.value
        with pytest.raises(PublicationContractError) as forced:
            assert_publication_eligible(_eligible(asset_type=asset_type, mapping_supported=True))
        assert forced.value.code == Layer1V7ErrorCode.CATALOG_MAPPING_UNSUPPORTED.value


def test_pdf_rest_mcp_enqueue_does_not_invoke_catalog() -> None:
    catalog = FakeCatalog()
    pdf_id = uuid4()
    rest_id = uuid4()
    mcp_id = uuid4()
    _enqueue_unsupported(*_pdf_pair(pdf_id), catalog)
    _enqueue_unsupported(
        *_capability_pair(
            rest_id,
            asset_type=AssetType.API_OPERATION,
            identity=ApiOperationIdentity("GET", "/customers/{id}"),
            display_name="getCustomer",
        ),
        catalog,
    )
    _enqueue_unsupported(
        *_capability_pair(
            mcp_id,
            asset_type=AssetType.MCP_TOOL,
            identity=McpToolIdentity("create_return"),
            display_name="create_return",
        ),
        catalog,
    )


def test_execute_pdf_does_not_upsert_or_call_rest_stub() -> None:
    asset, version = _pdf_pair(uuid4())
    unit = _PubUnit({asset.id: asset}, {(asset.id, 1): version}, verified=list(_VERIFIED))
    publication = create_publication(
        tenant_id=TENANT,
        asset_id=asset.id,
        asset_version=1,
        mapping_version="catalog-mapping-f007-v1",
        projection_fingerprint="d" * 64,
        correlation_id=_context().correlation_id,
        idempotency_key="f007-pdf-pending",
        actor_id="steward-hr",
        created_at=NOW,
    )
    unit.persist_publication(publication)
    catalog = FakeCatalog()
    rest = OpenMetadataRestCatalog()
    execute = ExecutePublication(
        _Repo(unit),
        catalog,
        FileCatalogMapping(),
        FilePublicationPolicy().load(),
        FixedClock(NOW),
    )
    with pytest.raises(PublicationContractError) as error:
        execute.execute(TENANT, publication.id)
    assert error.value.code == Layer1V7ErrorCode.CATALOG_MAPPING_UNSUPPORTED.value
    assert catalog.upsert_count == 0
    with pytest.raises(PublicationContractError) as rest_error:
        rest.upsert(
            tenant_id=TENANT,
            catalog_fqn="x",
            catalog_kind="CONTAINER",
            body={},
            etag=None,
        )
    assert rest_error.value.code == Layer1V7ErrorCode.CATALOG_UNAVAILABLE.value
    assert rest.http_call_count == 0


def test_openmetadata_rest_is_not_default_runtime_catalog() -> None:
    text = _BOOTSTRAP.read_text(encoding="utf-8")
    assert "OpenMetadataRestCatalog" not in text
    assert "FakeCatalog()" in text
    stub = OpenMetadataRestCatalog(enabled=True, base_url="http://om.example")
    with pytest.raises(PublicationContractError):
        stub.get_by_fqn(TENANT, "tenant.source.public.tbl")
    assert stub.http_call_count == 0


def test_sql_table_mapping_still_supported() -> None:
    mapping = FileCatalogMapping()
    assert mapping.is_supported("TABLE") is True
    assert p1_catalog_mapping_supported("TABLE") is True
    asset, version = _tbl24(uuid4())
    catalog = FakeCatalog()
    unit = _PubUnit({asset.id: asset}, {(asset.id, 1): version}, verified=list(_VERIFIED))
    dispatcher = _MemoryPublisher()
    enqueue = EnqueuePublication(
        _Repo(unit),
        mapping,
        FilePublicationPolicy().load(),
        _AllowPublishers(),
        dispatcher,
        FixedClock(NOW),
    )
    result = enqueue.execute(
        asset.id,
        asset_version=1,
        expected_catalog_version=1,
        idempotency_key="f007-sql-still-ok",
        context=_context(),
    )
    assert result.created
    assert dispatcher.messages
    ExecutePublication(
        _Repo(unit),
        catalog,
        mapping,
        FilePublicationPolicy().load(),
        FixedClock(NOW),
    ).execute(TENANT, result.publication.id)
    assert catalog.upsert_count == 1
