"""Tenant-scoped v3 asset query endpoints."""

from __future__ import annotations

from typing import Annotated, Literal, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request

from data_platform.layer1.api.router import require_layer1_access
from data_platform.layer1.application.use_cases.queries import (
    CompareAssetVersionsV3,
    GetDataAssetV3,
    ListAssetIssuesV3,
    ListAssetVersionsV3,
    ListDataAssetsV3,
)
from data_platform.layer1.contracts.v3.assets import (
    AssetDetailV3,
    AssetIssueV3,
    AssetSummaryV3,
    MetadataVersionV3,
    VersionComparisonV3,
)
from data_platform.layer1.domain.metadata import (
    AssetType,
    ObservationStatus,
    ToolExecutionPolicy,
    ToolRiskClassification,
)
from data_platform.shared.contracts.access import AccessContext

router = APIRouter(tags=["Assets v3"])
AssetTypeFilterV3 = Literal[
    "TABLE",
    "VIEW",
    "PDF_DOCUMENT",
    "API_OPERATION",
    "MCP_RESOURCE",
    "MCP_TOOL",
]
LifecycleFilterV3 = Literal["ACTIVE", "MISSING", "DEPRECATED"]
ToolRiskFilterV3 = Literal["READ_ONLY_CANDIDATE", "SIDE_EFFECTING", "UNKNOWN"]
ExecutionPolicyFilterV3 = Literal[
    "DENY_AUTO_INVOKE", "READ_ONLY_ALLOWED", "HUMAN_APPROVAL_REQUIRED"
]


@router.get("/asset-issues", operation_id="listAssetIssuesV3", response_model=list[AssetIssueV3])
def list_asset_issues_v3(
    request: Request,
    source_id: Annotated[UUID | None, Query()] = None,
    run_id: Annotated[UUID | None, Query()] = None,
    asset_id: Annotated[UUID | None, Query()] = None,
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> tuple[AssetIssueV3, ...]:
    return cast(ListAssetIssuesV3, request.app.state.list_asset_issues_v3).execute(
        context,
        source_id=source_id,
        run_id=run_id,
        asset_id=asset_id,
    )


@router.get("/assets", operation_id="listDataAssetsV3", response_model=list[AssetSummaryV3])
def list_assets_v3(
    request: Request,
    source_id: Annotated[UUID | None, Query()] = None,
    asset_type: Annotated[AssetTypeFilterV3 | None, Query()] = None,
    lifecycle: Annotated[LifecycleFilterV3 | None, Query()] = None,
    tool_risk: Annotated[ToolRiskFilterV3 | None, Query()] = None,
    execution_policy: Annotated[ExecutionPolicyFilterV3 | None, Query()] = None,
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> tuple[AssetSummaryV3, ...]:
    observation = None
    if lifecycle == "ACTIVE":
        observation = ObservationStatus.ACTIVE
    elif lifecycle == "DEPRECATED":
        observation = ObservationStatus.DEPRECATED
    elif lifecycle == "MISSING":
        observation = ObservationStatus.NOT_OBSERVED
    return cast(ListDataAssetsV3, request.app.state.list_assets_v3).execute(
        context,
        source_id=source_id,
        asset_type=AssetType(asset_type) if asset_type else None,
        observation_status=observation,
        tool_risk=ToolRiskClassification(tool_risk) if tool_risk else None,
        execution_policy=ToolExecutionPolicy(execution_policy) if execution_policy else None,
    )


@router.get("/assets/{asset_id}", operation_id="getDataAssetV3", response_model=AssetDetailV3)
def get_asset_v3(
    asset_id: UUID,
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> AssetDetailV3:
    return cast(GetDataAssetV3, request.app.state.get_asset_v3).execute(asset_id, context)


@router.get(
    "/assets/{asset_id}/versions",
    operation_id="listAssetVersionsV3",
    response_model=list[MetadataVersionV3],
)
def list_asset_versions_v3(
    asset_id: UUID,
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> tuple[MetadataVersionV3, ...]:
    return cast(ListAssetVersionsV3, request.app.state.list_asset_versions_v3).execute(
        asset_id, context
    )


@router.get(
    "/assets/{asset_id}/comparisons",
    operation_id="compareAssetVersionsV3",
    response_model=VersionComparisonV3,
)
def compare_asset_versions_v3(
    asset_id: UUID,
    request: Request,
    from_version: Annotated[int, Query(ge=1)],
    to_version: Annotated[int, Query(ge=1)],
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> VersionComparisonV3:
    return cast(CompareAssetVersionsV3, request.app.state.compare_asset_versions_v3).execute(
        asset_id,
        context,
        from_version=from_version,
        to_version=to_version,
    )
