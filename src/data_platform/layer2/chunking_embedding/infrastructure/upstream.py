"""Exact-root public adapters for M04 and accepted M06 artifacts."""

from __future__ import annotations

from typing import Any


class ExactUpstreamAdapter:
    def __init__(self, reader: Any, *, organization_id: str, expected_root: str) -> None:
        self._reader, self._organization_id, self._expected_root = (
            reader,
            organization_id,
            expected_root,
        )

    def read_page(self, request: Any) -> Any:
        if (
            request.organization_id != self._organization_id
            or request.root_checksum != self._expected_root
        ):
            raise ValueError("upstream organization/root mismatch")
        page = self._reader.read_page(request)
        if (
            page.organization_id != self._organization_id
            or page.root_checksum != self._expected_root
        ):
            raise ValueError("upstream page binding mismatch")
        return page

    def read_accepted_page(self, request: Any) -> Any:
        page = self.read_page(request)
        artifacts = tuple(
            item
            for item in page.artifacts
            if item.acceptance_state == "ACCEPTED"
            and getattr(item, "acceptance_basis", None) in {None, "MACHINE", "HUMAN_REVIEWED"}
        )
        return page.model_copy(update={"artifacts": artifacts})


__all__ = ["ExactUpstreamAdapter"]
