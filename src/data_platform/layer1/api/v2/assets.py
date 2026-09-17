"""Tenant-scoped v2 asset query endpoints."""

from __future__ import annotations

from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request

from data_platform.layer1.api.router import require_layer1_access
from data_platform.layer1.application.use_cases.queries import (
    AssetTypeFilterV2,
    GetDataAssetV2,
    ListAssetIssuesV2,
    ListAssetVersionsV2,
    ListDataAssetsV2,
    ObservationStatusFilter,
    ValidationStatusFilter,
)
from data_platform.layer1.contracts.v2.assets import (
    AssetDetailV2,
    AssetIssueV2,
    AssetSummaryV2,
    MetadataVersionV2,
)
from data_platform.shared.contracts.access import AccessContext

router = APIRouter(tags=["Assets v2"])


@router.get(
    "/asset-issues",
    operation_id="listAssetIssuesV2",
    response_model=list[AssetIssueV2],
)
def list_asset_issues_v2(
    request: Request,
    source_id: Annotated[UUID | None, Query()] = None,
    run_id: Annotated[UUID | None, Query()] = None,
    asset_id: Annotated[UUID | None, Query()] = None,
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> tuple[AssetIssueV2, ...]:
    return cast(ListAssetIssuesV2, request.app.state.list_asset_issues_v2).execute(
        context,
        source_id=source_id,
        run_id=run_id,
        asset_id=asset_id,
    )


@router.get("/assets", operation_id="listDataAssetsV2", response_model=list[AssetSummaryV2])
def list_assets_v2(
    request: Request,
    source_id: Annotated[UUID | None, Query()] = None,
    asset_type: Annotated[AssetTypeFilterV2 | None, Query()] = None,
    observation_status: Annotated[ObservationStatusFilter | None, Query()] = None,
    validation_status: Annotated[ValidationStatusFilter | None, Query()] = None,
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> tuple[AssetSummaryV2, ...]:
    return cast(ListDataAssetsV2, request.app.state.list_assets_v2).execute(
        context,
        source_id=source_id,
        asset_type=asset_type,
        observation_status=observation_status,
        validation_status=validation_status,
    )


@router.get("/assets/{asset_id}", operation_id="getDataAssetV2", response_model=AssetDetailV2)
def get_asset_v2(
    asset_id: UUID,
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> AssetDetailV2:
    return cast(GetDataAssetV2, request.app.state.get_asset_v2).execute(asset_id, context)


@router.get(
    "/assets/{asset_id}/versions",
    operation_id="listAssetVersionsV2",
    response_model=list[MetadataVersionV2],
)
def list_asset_versions_v2(
    asset_id: UUID,
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> tuple[MetadataVersionV2, ...]:
    return cast(ListAssetVersionsV2, request.app.state.list_asset_versions_v2).execute(
        asset_id, context
    )
