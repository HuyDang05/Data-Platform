"""Authorized bounded neighbor reads."""

from data_platform.layer3_storage.m03_knowledge_graph.application.authorization import (
    authorize_scope,
)
from data_platform.layer3_storage.m03_knowledge_graph.ports.graph import GraphRepository
from data_platform.layer3_storage.m03_knowledge_graph.public.v1.read import (
    GraphReadRequestV1,
    GraphReadResultV1,
)


class ReadGraphNeighbors:
    def __init__(self, repository: GraphRepository) -> None:
        self._repository = repository

    def execute(self, request: GraphReadRequestV1) -> GraphReadResultV1:
        if request.query != "NEIGHBORS":
            raise ValueError("neighbor service accepts only NEIGHBORS")
        authorize_scope(request.authorization, request.selector.scope_key)
        return self._repository.read(request)


__all__ = ["ReadGraphNeighbors"]
