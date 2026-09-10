"""Correlation context middleware for every foundation HTTP response."""

from __future__ import annotations

from uuid import UUID, uuid4

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from data_platform.foundation.api.errors import standard_error_response
from data_platform.shared.kernel.clock import Clock


class CorrelationIdMiddleware(BaseHTTPMiddleware):
    """Propagate a valid UUID or generate one before request handling."""

    def __init__(self, app: object, *, clock: Clock) -> None:
        super().__init__(app)  # type: ignore[arg-type]
        self._clock = clock

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        supplied = request.headers.get("X-Correlation-ID")
        if supplied is None:
            correlation_id = uuid4()
        else:
            try:
                correlation_id = UUID(supplied)
            except ValueError:
                correlation_id = uuid4()
                request.state.correlation_id = correlation_id
                return standard_error_response(
                    code="INVALID_CORRELATION_ID",
                    message="X-Correlation-ID must be a valid UUID",
                    retryable=False,
                    status_code=400,
                    correlation_id=correlation_id,
                    clock=self._clock,
                    details={"field": "X-Correlation-ID"},
                )
        request.state.correlation_id = correlation_id
        response = await call_next(request)
        response.headers["X-Correlation-ID"] = str(correlation_id)
        return response
