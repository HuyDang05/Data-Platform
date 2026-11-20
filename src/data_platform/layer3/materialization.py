"""Bounded group routing for exact M04/M05/M06 materialization pages."""

from collections.abc import Callable

from data_platform.layer3.curated_store.public.v1 import (
    CuratedWritePortV1,
    CuratedWriteRequestV1,
    CuratedWriteResultV1,
)

_GROUP_OWNER = {
    "NORMALIZED_RECORDS": "L2-M04",
    "NORMALIZED_TEXT": "L2-M04",
    "ENTITY_RESOLUTION": "L2-M05",
    "SEMANTIC_ARTIFACTS": "L2-M06",
}


class MaterializationRouter:
    def __init__(
        self,
        writer: CuratedWritePortV1,
        *,
        on_result: Callable[[CuratedWriteResultV1], None] | None = None,
    ) -> None:
        self._writer = writer
        self._on_result = on_result

    def materialize(self, request: CuratedWriteRequestV1) -> CuratedWriteResultV1:
        if len(request.items) > 500:
            raise ValueError("materialization page exceeds 500 items")
        if _GROUP_OWNER[request.group_kind] != request.producer_module:
            raise ValueError("materialization group is routed to the wrong producer")
        result = self._writer.write(request)
        if self._on_result is not None:
            self._on_result(result)
        return result


__all__ = ["MaterializationRouter"]
