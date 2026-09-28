"""Read ProcessingPlanView through a bootstrap-supplied callable. No HTTP loopback."""

from __future__ import annotations

from collections.abc import Callable
from uuid import UUID

from pydantic import ValidationError

from data_platform.layer1.contracts.errors import ResourceNotFoundError
from data_platform.layer1.contracts.v7.processing_plan import ProcessingPlanView
from data_platform.layer2.application.ports.processing_plan_reader import ProcessingPlanDocument
from data_platform.layer2.contracts.errors import Layer2Error, Layer2ErrorCode
from data_platform.layer2.infrastructure.layer1.plan_mapper import plan_document_from_view

PlanViewFetcher = Callable[[str, UUID, int], ProcessingPlanView | None]

_TRANSIENT_STATUS = frozenset({408, 429, 500, 502, 503, 504})
_PERMANENT_NOT_FOUND_STATUS = frozenset({401, 403, 404})
_CONTRACT_STATUS = frozenset({400, 409, 422})


def classify_plan_read_error(error: BaseException) -> Layer2Error:
    """Map plan-read failures to Layer 2 codes. Messages stay generic (redacted)."""
    if isinstance(error, Layer2Error):
        return error
    if isinstance(error, ResourceNotFoundError):
        return Layer2Error(
            Layer2ErrorCode.L2_PLAN_NOT_FOUND,
            "ProcessingPlan was not found for the published version",
        )
    if isinstance(error, ValidationError):
        return Layer2Error(
            Layer2ErrorCode.L2_CONTRACT_INVALID,
            "ProcessingPlan view failed contract validation",
        )
    status = _status_code(error)
    if status in _PERMANENT_NOT_FOUND_STATUS:
        return Layer2Error(
            Layer2ErrorCode.L2_PLAN_NOT_FOUND,
            "ProcessingPlan was not found for the published version",
        )
    if status in _CONTRACT_STATUS:
        return Layer2Error(
            Layer2ErrorCode.L2_CONTRACT_INVALID,
            "ProcessingPlan view failed contract validation",
        )
    if status in _TRANSIENT_STATUS or _is_transient_transport(error):
        return Layer2Error(
            Layer2ErrorCode.L2_PLAN_READ_UNAVAILABLE,
            "ProcessingPlan could not be read",
            retryable=True,
        )
    if isinstance(error, (ValueError, TypeError)):
        return Layer2Error(
            Layer2ErrorCode.L2_CONTRACT_INVALID,
            "ProcessingPlan view failed contract validation",
        )
    return Layer2Error(
        Layer2ErrorCode.L2_PLAN_READ_UNAVAILABLE,
        "ProcessingPlan could not be read",
        retryable=True,
    )


def _status_code(error: BaseException) -> int | None:
    for attribute in ("status_code", "http_status", "code"):
        raw = getattr(error, attribute, None)
        if isinstance(raw, int):
            return raw
        if isinstance(raw, str) and raw.isdigit():
            return int(raw)
    return None


def _is_transient_transport(error: BaseException) -> bool:
    if isinstance(error, (TimeoutError, ConnectionError, BrokenPipeError, ConnectionResetError)):
        return True
    name = type(error).__name__.lower()
    return "timeout" in name or "unavailable" in name


class ViewBackedProcessingPlanReader:
    def __init__(self, fetch_view: PlanViewFetcher) -> None:
        self._fetch_view = fetch_view

    def read(
        self,
        tenant_id: str,
        plan_id: UUID,
        *,
        version: int,
    ) -> ProcessingPlanDocument | None:
        try:
            view = self._fetch_view(tenant_id, plan_id, version)
        except Layer2Error:
            raise
        except Exception as error:
            raise classify_plan_read_error(error) from error
        if view is None:
            return None
        try:
            return plan_document_from_view(view)
        except (ValidationError, ValueError, TypeError) as error:
            raise classify_plan_read_error(error) from error
