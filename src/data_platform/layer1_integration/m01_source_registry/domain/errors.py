"""Stable source-registry domain failures."""

from __future__ import annotations

from collections.abc import Mapping, Sequence


class SourceRegistryError(ValueError):
    """Safe failure that can cross the application boundary."""

    def __init__(
        self,
        code: str,
        detail: str,
        *,
        status: int = 409,
        retryable: bool = False,
        field_path: str | None = None,
        current_etag: str | None = None,
        failed_gates: Sequence[str] = (),
        safe_details: Mapping[str, str] | None = None,
    ) -> None:
        super().__init__(detail)
        self.code = code
        self.detail = detail
        self.status = status
        self.retryable = retryable
        self.field_path = field_path
        self.current_etag = current_etag
        self.failed_gates = tuple(failed_gates)
        self.safe_details = dict(safe_details or {})


def validation_error(code: str, detail: str, field_path: str) -> SourceRegistryError:
    return SourceRegistryError(code, detail, status=422, field_path=field_path)
