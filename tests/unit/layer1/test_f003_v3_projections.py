"""v3 projections and query/cancel use cases for F003 coverage."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock
from uuid import UUID

import pytest

from data_platform.layer1.application.use_cases.cancel_operation import CancelOperation
from data_platform.layer1.application.use_cases.queries import (
    CompareAssetVersionsV3,
    GetDataAssetV3,
    GetOperationRunV3,
    GetSourceV3,
    ListAssetIssuesV3,
    ListAssetVersionsV3,
    ListDataAssetsV3,
    ListSourcesV3,
)
from data_platform.layer1.contracts.errors import ResourceNotFoundError
from data_platform.layer1.contracts.v3.assets import (
    ApiOperationIdentityV3,
    FileIdentityV3,
    McpResourceIdentityV3,
    McpToolIdentityV3,
    RelationalIdentityV3,
    asset_issue_v3,
    asset_summary_v3,
    identity_v3,
    metadata_version_v3,
)
from data_platform.layer1.contracts.v3.operations import OperationRunV3
from data_platform.layer1.contracts.v3.sources import SourceDetailV3
from data_platform.layer1.domain.metadata import (
    ApiOperationIdentity,
    AssetIssue,
    AssetType,
    CanonicalCapabilityMetadata,
    CanonicalMetadata,
    DataAsset,
    ExternalIdentity,
    FileExternalIdentity,
    IssueCode,
    IssueSeverity,
    IssueSubject,
    McpResourceIdentity,
    McpResourceKind,
    McpToolIdentity,
    MetadataVersion,
    ObservationStatus,
    ToolExecutionPolicy,
    ToolRiskClassification,
    canonicalize_capability_metadata,
)
from data_platform.layer1.domain.operation import OperationRun, OperationType
from data_platform.layer1.domain.source import RegisteredSource, SourceType
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import FixedClock

from .f003_mcp_support import mcp_http_configuration, mcp_scope, mcp_stdio_configuration
from .f003_openapi_support import api_scope, openapi_configuration

NOW = datetime(2026, 9, 18, 8, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
RUN_ID = UUID("22222222-2222-4222-8222-222222222222")
ASSET_ID = UUID("55555555-5555-4555-8555-555555555555")
VERSION_ID = UUID("66666666-6666-4666-8666-666666666666")
CONTEXT = AccessContext(
    "f001-test",
    "synthetic-tenant",
    "local-developer",
    UUID("33333333-3333-4333-8333-333333333333"),
)
FINGERPRINT = "a" * 64
COUNTERS = {
    "examined_count": 5,
    "included_count": 5,
    "excluded_count": 0,
    "added_count": 5,
    "unchanged_count": 0,
    "changed_count": 0,
    "reactivated_count": 0,
    "missing_count": 0,
    "deprecated_count": 0,
    "warning_count": 0,
    "invalid_count": 0,
}


def _repository(unit: MagicMock) -> MagicMock:
    repository = MagicMock()
    repository.transaction.return_value.__enter__.return_value = unit
    repository.transaction.return_value.__exit__.return_value = None
    return repository


def _source() -> RegisteredSource:
    return RegisteredSource.register(
        tenant_id="synthetic-tenant",
        name="returns-api",
        description="demo",
        endpoint_fingerprint=FINGERPRINT,
        created_at=NOW,
        source_id=SOURCE_ID,
        source_type=SourceType.REST_API,
    )


def _queued(*, operation_type: OperationType = OperationType.DISCOVERY) -> OperationRun:
    return OperationRun.queued(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        operation_type=operation_type,
        configuration_version=1,
        scope_version=1 if operation_type is OperationType.DISCOVERY else None,
        correlation_id=CONTEXT.correlation_id,
        created_at=NOW,
        deadline_at=NOW + timedelta(minutes=2),
        run_id=RUN_ID,
    )


def _succeeded(result: dict[str, object], *, operation_type: OperationType) -> OperationRun:
    return (
        _queued(operation_type=operation_type)
        .start(execution_token=RUN_ID, now=NOW)
        .succeed(
            result,
            now=NOW + timedelta(seconds=1),
        )
    )


def _asset(*, tool: bool = False) -> DataAsset:
    identity: ApiOperationIdentity | McpToolIdentity
    asset_type: AssetType
    risk = None
    policy = None
    if tool:
        identity = McpToolIdentity("search_customer")
        asset_type = AssetType.MCP_TOOL
        risk = ToolRiskClassification.READ_ONLY_CANDIDATE
        policy = ToolExecutionPolicy.READ_ONLY_ALLOWED
    else:
        identity = ApiOperationIdentity("GET", "/customers/{id}")
        asset_type = AssetType.API_OPERATION
    return DataAsset(
        id=ASSET_ID,
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        external_identity=identity,
        external_identity_fingerprint=FINGERPRINT,
        display_name="cataloged-capability",
        asset_type=asset_type,
        observation_status=ObservationStatus.ACTIVE,
        current_metadata_version_id=VERSION_ID,
        current_version_number=1,
        current_fingerprint=FINGERPRINT,
        first_seen_at=NOW,
        last_observed_at=NOW,
        last_observed_run_id=RUN_ID,
        row_version=1,
        current_tool_risk=risk,
        current_execution_policy=policy,
    )


def _version() -> MetadataVersion:
    candidate = canonicalize_capability_metadata(
        "synthetic-tenant",
        SOURCE_ID,
        CanonicalCapabilityMetadata(
            asset_type=AssetType.API_OPERATION,
            identity=ApiOperationIdentity("GET", "/customers/{id}"),
            display_name="GET /customers/{id}",
            metadata={
                "deprecated": False,
                "service": {"title": "Returns"},
                "specification": {"profile": "3.1.1"},
            },
            provenance={"raw_snapshot_ref": "fixture://f003/openapi/v1"},
        ),
    )
    return MetadataVersion(
        id=VERSION_ID,
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        asset_id=ASSET_ID,
        version_number=1,
        fingerprint=candidate.fingerprint,
        predecessor_version_id=None,
        creating_run_id=RUN_ID,
        canonical_metadata=candidate.metadata,
        structured_diff=(),
        observed_at=NOW,
        created_at=NOW,
        fingerprint_algorithm=candidate.fingerprint_algorithm,
    )


@pytest.mark.unit
def test_identity_and_asset_projections_cover_capability_kinds() -> None:
    assert isinstance(identity_v3(ApiOperationIdentity("POST", "/orders")), ApiOperationIdentityV3)
    assert isinstance(
        identity_v3(McpResourceIdentity(McpResourceKind.RESOURCE, "crm://orders")),
        McpResourceIdentityV3,
    )
    assert isinstance(identity_v3(McpToolIdentity("search_customer")), McpToolIdentityV3)
    assert isinstance(identity_v3(FileExternalIdentity("docs/a.pdf")), FileIdentityV3)
    assert isinstance(
        identity_v3(ExternalIdentity("crm", "public", "customers")),
        RelationalIdentityV3,
    )
    summary = asset_summary_v3(_asset())
    tool = asset_summary_v3(_asset(tool=True))
    assert summary.asset_type == "API_OPERATION"
    assert tool.tool_risk == "READ_ONLY_CANDIDATE"


@pytest.mark.unit
def test_operation_run_v3_projects_rest_mcp_connection_and_legacy_results() -> None:
    checksum = "b" * 64
    rest = _succeeded(
        {
            "result_type": "REST_DISCOVERY",
            "complete": True,
            "profile": "3.1.1",
            "document_checksum": checksum,
            "raw_snapshot_ref": "fixture://f003/openapi/v1",
            "service": {"title": "Returns"},
            "counters": COUNTERS,
        },
        operation_type=OperationType.DISCOVERY,
    )
    mcp = _succeeded(
        {
            "result_type": "MCP_DISCOVERY",
            "complete": True,
            "profile": "2025-11-25",
            "raw_snapshot_ref": "fixture://f003/mcp/v1",
            "server": {"name": "mcp"},
            "resource_count": 2,
            "template_count": 1,
            "tool_count": 4,
            "risk_counts": {},
            "policy_counts": {},
            "counters": COUNTERS,
        },
        operation_type=OperationType.DISCOVERY,
    )
    connected = _succeeded(
        {
            "result_type": "CONNECTION_TEST",
            "tested_at": NOW.isoformat(),
            "profile": "3.1.1",
            "server_identity": "openapi",
        },
        operation_type=OperationType.CONNECTION_TEST,
    )
    legacy = _succeeded(
        {"result_type": "RELATIONAL_DISCOVERY", "complete": True, "asset_count": 3},
        operation_type=OperationType.DISCOVERY,
    )
    inferred = _succeeded(
        {"examined_count": 2, "candidate_count": "1"},
        operation_type=OperationType.DISCOVERY,
    )

    assert OperationRunV3.from_domain(rest).result is not None
    assert OperationRunV3.from_domain(mcp).result is not None
    assert OperationRunV3.from_domain(connected).result is not None
    assert OperationRunV3.from_domain(legacy).result is not None
    assert OperationRunV3.from_domain(inferred).result is not None


@pytest.mark.unit
def test_v3_query_and_cancel_use_cases_project_catalog_rows() -> None:
    source = _source()
    run = _queued()
    cancelled_run = run.request_cancel(now=NOW)
    unit = MagicMock()
    unit.list_sources.return_value = (source,)
    unit.get_source.return_value = source
    unit.get_configuration.return_value = openapi_configuration()
    unit.get_scope.return_value = api_scope()
    unit.get_operation.return_value = run
    unit.request_cancel_operation.return_value = cancelled_run
    unit.list_assets.return_value = (_asset(),)
    unit.get_asset.return_value = _asset()
    unit.get_current_version.return_value = _version()
    unit.list_versions.return_value = (_version(),)
    unit.list_asset_issues.return_value = ()
    repository = _repository(unit)
    clock = FixedClock(NOW)

    listed = ListSourcesV3(repository).execute(CONTEXT, source_type=SourceType.REST_API)
    detail = GetSourceV3(repository).execute(SOURCE_ID, CONTEXT)
    projected_run = GetOperationRunV3(repository).execute(RUN_ID, CONTEXT)
    assets = ListDataAssetsV3(repository).execute(CONTEXT, source_id=SOURCE_ID)
    asset = GetDataAssetV3(repository).execute(ASSET_ID, CONTEXT)
    missing = CancelOperation(repository, clock)
    unit.get_operation.return_value = None
    with pytest.raises(ResourceNotFoundError):
        missing.execute(RUN_ID, CONTEXT)
    unit.get_operation.return_value = run
    cancelled = missing.execute(RUN_ID, CONTEXT)

    assert listed[0].source_id == SOURCE_ID
    assert detail.source.source_type == "REST_API"
    assert projected_run.state == "queued"
    assert assets[0].asset_type == "API_OPERATION"
    assert asset.asset.asset_id == ASSET_ID
    assert cancelled.requested is True
    versions = ListAssetVersionsV3(repository).execute(ASSET_ID, CONTEXT)
    compared = CompareAssetVersionsV3(repository).execute(
        ASSET_ID, CONTEXT, from_version=1, to_version=1
    )
    issues = ListAssetIssuesV3(repository).execute(CONTEXT, source_id=SOURCE_ID)
    assert versions[0].version_number == 1
    assert compared.asset_id == ASSET_ID
    assert issues == ()


@pytest.mark.unit
def test_v3_projections_cover_mcp_sources_failures_and_issue_subjects() -> None:

    mcp_source = RegisteredSource.register(
        tenant_id="synthetic-tenant",
        name="mcp-gold",
        description="demo",
        endpoint_fingerprint=FINGERPRINT,
        created_at=NOW,
        source_id=SOURCE_ID,
        source_type=SourceType.MCP,
    )
    http_detail = SourceDetailV3.from_domain(
        mcp_source, mcp_http_configuration(SOURCE_ID), mcp_scope(SOURCE_ID)
    )
    stdio_detail = SourceDetailV3.from_domain(
        mcp_source, mcp_stdio_configuration(SOURCE_ID), mcp_scope(SOURCE_ID)
    )
    failed = _queued().fail(
        code="CAPABILITY_CONTRACT_ERROR",
        message="blocked",
        retryable=False,
        now=NOW,
    )
    missing_asset = replace(_asset(), observation_status=ObservationStatus.NOT_OBSERVED)
    deprecated_asset = replace(_asset(), observation_status=ObservationStatus.DEPRECATED)
    resource = CanonicalCapabilityMetadata(
        asset_type=AssetType.MCP_RESOURCE,
        identity=McpResourceIdentity(McpResourceKind.RESOURCE, "crm://orders"),
        display_name="orders",
        metadata={"name": "orders", "mime_type": "application/json"},
        provenance={"raw_snapshot_ref": "fixture://f003/mcp/v1"},
    )
    tool = canonicalize_capability_metadata(
        "synthetic-tenant",
        SOURCE_ID,
        CanonicalCapabilityMetadata(
            asset_type=AssetType.MCP_TOOL,
            identity=McpToolIdentity("search_customer"),
            display_name="Search",
            metadata={"annotations": {"readOnlyHint": True}, "input_schema": {"type": "object"}},
            provenance={"policy_version": "f003-demo-v1"},
        ),
    ).metadata
    relational = CanonicalMetadata(
        asset_type=AssetType.TABLE,
        identity=ExternalIdentity("crm", "public", "customers"),
        object_comment=None,
        fields=(),
        relationships=(),
    )
    resource_version = MetadataVersion(
        id=VERSION_ID,
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        asset_id=ASSET_ID,
        version_number=1,
        fingerprint=FINGERPRINT,
        predecessor_version_id=None,
        creating_run_id=RUN_ID,
        canonical_metadata=resource,
        structured_diff=(),
        observed_at=NOW,
        created_at=NOW,
        fingerprint_algorithm="sha256-jcs-f003-v1",
    )
    tool_version = replace(resource_version, canonical_metadata=tool)
    relational_version = replace(resource_version, canonical_metadata=relational)
    subject = IssueSubject.create("API_OPERATION", "GET /customers/{id}")
    issue = AssetIssue(
        id=VERSION_ID,
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        run_id=RUN_ID,
        asset_id=ASSET_ID,
        metadata_version_id=VERSION_ID,
        canonical_path="GET /customers/{id}",
        path_fingerprint=subject.fingerprint,
        code=IssueCode.OPENAPI_REFERENCE_BLOCKED,
        severity=IssueSeverity.WARNING,
        safe_message="blocked reference",
        retryable=False,
        occurred_at=NOW,
        subject=subject,
    )

    assert http_detail.configuration.configuration_kind == "MCP_STREAMABLE_HTTP"
    assert stdio_detail.configuration.configuration_kind == "MCP_TRUSTED_STDIO"
    assert OperationRunV3.from_domain(failed).error is not None
    assert asset_summary_v3(missing_asset).lifecycle == "MISSING"
    assert asset_summary_v3(deprecated_asset).lifecycle == "DEPRECATED"
    assert metadata_version_v3(resource_version).metadata.metadata_kind == "MCP_RESOURCE"
    assert metadata_version_v3(tool_version).metadata.metadata_kind == "MCP_TOOL"
    assert metadata_version_v3(relational_version).metadata.metadata_kind == "RELATIONAL"
    assert asset_issue_v3(issue).code == "OPENAPI_REFERENCE_BLOCKED"
