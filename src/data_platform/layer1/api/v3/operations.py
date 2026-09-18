"""Authorized v3 operation dispatch and run endpoints for Layer 1."""

from __future__ import annotations

from typing import Annotated, Any, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request, Response, status

from data_platform.layer1.api.router import require_layer1_access
from data_platform.layer1.application.use_cases.cancel_operation import CancelOperation
from data_platform.layer1.application.use_cases.queries import GetOperationRunV3
from data_platform.layer1.application.use_cases.start_operation import (
    StartConnectionTest,
    StartDiscovery,
    StartOperationResult,
)
from data_platform.layer1.contracts.v3.common import V3ErrorEnvelope
from data_platform.layer1.contracts.v3.operations import OperationRunV3
from data_platform.shared.contracts.access import AccessContext

router = APIRouter(tags=["Operations v3"])
_ERROR_RESPONSE: dict[str, Any] = {"model": V3ErrorEnvelope}


def _operation_response(outcome: StartOperationResult, response: Response) -> OperationRunV3:
    if not outcome.created:
        response.status_code = status.HTTP_200_OK
    return OperationRunV3.from_domain(outcome.run)


@router.post(
    "/sources/{source_id}/connection-tests",
    operation_id="startConnectionTestV3",
    response_model=OperationRunV3,
    status_code=status.HTTP_202_ACCEPTED,
    responses={
        status.HTTP_200_OK: {"model": OperationRunV3},
        status.HTTP_202_ACCEPTED: {"model": OperationRunV3},
        status.HTTP_404_NOT_FOUND: _ERROR_RESPONSE,
        status.HTTP_409_CONFLICT: _ERROR_RESPONSE,
    },
)
def start_connection_test_v3(
    source_id: UUID,
    request: Request,
    response: Response,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=128)],
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> OperationRunV3:
    outcome = cast(StartConnectionTest, request.app.state.start_connection_test_v3).execute(
        source_id,
        idempotency_key=idempotency_key,
        context=context,
    )
    return _operation_response(outcome, response)


@router.post(
    "/sources/{source_id}/discoveries",
    operation_id="startDiscoveryV3",
    response_model=OperationRunV3,
    status_code=status.HTTP_202_ACCEPTED,
    responses={
        status.HTTP_200_OK: {"model": OperationRunV3},
        status.HTTP_202_ACCEPTED: {"model": OperationRunV3},
        status.HTTP_404_NOT_FOUND: _ERROR_RESPONSE,
        status.HTTP_409_CONFLICT: _ERROR_RESPONSE,
    },
)
def start_discovery_v3(
    source_id: UUID,
    request: Request,
    response: Response,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=128)],
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> OperationRunV3:
    outcome = cast(StartDiscovery, request.app.state.start_discovery_v3).execute(
        source_id,
        idempotency_key=idempotency_key,
        context=context,
    )
    return _operation_response(outcome, response)


@router.get(
    "/operation-runs/{run_id}",
    operation_id="getOperationRunV3",
    response_model=OperationRunV3,
    status_code=status.HTTP_200_OK,
    responses={status.HTTP_404_NOT_FOUND: _ERROR_RESPONSE},
)
def get_operation_run_v3(
    run_id: UUID,
    request: Request,
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> OperationRunV3:
    return cast(GetOperationRunV3, request.app.state.get_operation_run_v3).execute(run_id, context)


@router.post(
    "/operation-runs/{run_id}/cancellations",
    operation_id="requestOperationCancellationV3",
    response_model=OperationRunV3,
    status_code=status.HTTP_202_ACCEPTED,
    responses={
        status.HTTP_200_OK: {"model": OperationRunV3},
        status.HTTP_202_ACCEPTED: {"model": OperationRunV3},
        status.HTTP_404_NOT_FOUND: _ERROR_RESPONSE,
        status.HTTP_409_CONFLICT: _ERROR_RESPONSE,
    },
)
def request_operation_cancellation_v3(
    run_id: UUID,
    request: Request,
    response: Response,
    context: Annotated[AccessContext, Depends(require_layer1_access)] = None,  # type: ignore[assignment]
) -> OperationRunV3:
    outcome = cast(CancelOperation, request.app.state.cancel_operation_v3).execute(run_id, context)
    if not outcome.requested:
        response.status_code = status.HTTP_200_OK
    return OperationRunV3.from_domain(outcome.run)
