"""Authorized v2 operation dispatch and run endpoints for Layer 1."""

from __future__ import annotations

from typing import Annotated, Any, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request, Response, status

from data_platform.layer1.api.router import require_layer1_access
from data_platform.layer1.application.use_cases.queries import GetOperationRunV2
from data_platform.layer1.application.use_cases.start_operation import (
    StartConnectionTest,
    StartDiscovery,
    StartOperationResult,
)
from data_platform.layer1.contracts.v2.common import V2ErrorEnvelope
from data_platform.layer1.contracts.v2.operations import OperationRunV2
from data_platform.shared.contracts.access import AccessContext

router = APIRouter(tags=["Operations v2"])
_ERROR_RESPONSE: dict[str, Any] = {"model": V2ErrorEnvelope}


def _operation_response(outcome: StartOperationResult, response: Response) -> OperationRunV2:
    """Project the shared start result into stable 202-new/200-reused HTTP semantics."""
    if not outcome.created:
        response.status_code = status.HTTP_200_OK
    return OperationRunV2.from_domain(outcome.run)


@router.post(
    "/sources/{source_id}/connection-tests",
    operation_id="startConnectionTestV2",
    response_model=OperationRunV2,
    status_code=status.HTTP_202_ACCEPTED,
    responses={
        status.HTTP_200_OK: {
            "model": OperationRunV2,
            "description": "Existing/active logical run.",
        },
        status.HTTP_202_ACCEPTED: {"model": OperationRunV2, "description": "New queued run."},
        status.HTTP_404_NOT_FOUND: _ERROR_RESPONSE,
        status.HTTP_409_CONFLICT: _ERROR_RESPONSE,
    },
)
def start_connection_test_v2(
    source_id: UUID,
    request: Request,
    response: Response,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=128)],
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> OperationRunV2:
    outcome = cast(StartConnectionTest, request.app.state.start_connection_test_v2).execute(
        source_id,
        idempotency_key=idempotency_key,
        context=context,
    )
    return _operation_response(outcome, response)


@router.post(
    "/sources/{source_id}/discoveries",
    operation_id="startDiscoveryV2",
    response_model=OperationRunV2,
    status_code=status.HTTP_202_ACCEPTED,
    responses={
        status.HTTP_200_OK: {"model": OperationRunV2},
        status.HTTP_202_ACCEPTED: {"model": OperationRunV2},
        status.HTTP_404_NOT_FOUND: _ERROR_RESPONSE,
        status.HTTP_409_CONFLICT: _ERROR_RESPONSE,
    },
)
def start_discovery_v2(
    source_id: UUID,
    request: Request,
    response: Response,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=128)],
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> OperationRunV2:
    outcome = cast(StartDiscovery, request.app.state.start_discovery_v2).execute(
        source_id,
        idempotency_key=idempotency_key,
        context=context,
    )
    return _operation_response(outcome, response)


@router.get(
    "/operation-runs/{run_id}",
    operation_id="getOperationRunV2",
    response_model=OperationRunV2,
    status_code=status.HTTP_200_OK,
    responses={status.HTTP_404_NOT_FOUND: _ERROR_RESPONSE},
)
def get_operation_run_v2(
    run_id: UUID,
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> OperationRunV2:
    return cast(GetOperationRunV2, request.app.state.get_operation_run_v2).execute(run_id, context)
