"""Entity, member and relation reads through the repository port."""

from data_platform.layer3_storage.m01_curated_store.ports import CuratedReadRepository
from data_platform.layer3_storage.m01_curated_store.public.v1 import (
    CuratedReadRequestV1,
    CuratedReadResponseV1,
)

from ..authorization import authorize_read


class _ReadQuery:
    query_kinds: frozenset[str]

    def __init__(self, repository: CuratedReadRepository) -> None:
        self._repository = repository

    def execute(self, request: CuratedReadRequestV1) -> CuratedReadResponseV1:
        if request.query.query_kind not in self.query_kinds:
            raise ValueError("query kind is not supported by this reader")
        decision = authorize_read(
            request.organization_id,
            request.authorization,
            request.visibility,
            classification="PUBLIC",
        )
        if not decision.allowed:
            raise PermissionError("L3-M01-FORBIDDEN")
        page = self._repository.read(request)
        return CuratedReadResponseV1(
            organization_id=request.organization_id,
            correlation_id=request.correlation_id,
            status="OK",
            items=page.items,
            next_cursor=page.next_cursor,
        )


class ReadEntities(_ReadQuery):
    query_kinds = frozenset({"GET_ENTITY", "LIST_MEMBERS", "LIST_RELATIONS", "LOOKUP_ENTITY"})


__all__ = ["ReadEntities"]
