"""Apply an M04-issued visibility command through graph-local CAS."""

from data_platform.layer3_storage.m03_knowledge_graph.ports.graph import GraphRepository
from data_platform.layer3_storage.m03_knowledge_graph.public.v1.visibility import (
    GraphVisibilityCommandV1,
    GraphVisibilityResultV1,
)


class ApplyGraphVisibility:
    def __init__(self, repository: GraphRepository) -> None:
        self._repository = repository

    def execute(self, command: GraphVisibilityCommandV1) -> GraphVisibilityResultV1:
        return self._repository.apply_visibility(command)


__all__ = ["ApplyGraphVisibility"]
