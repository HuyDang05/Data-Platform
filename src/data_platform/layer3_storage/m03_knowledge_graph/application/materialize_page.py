"""Verify and materialize one exact graph page."""

from data_platform.layer3_storage.m03_knowledge_graph.domain.relations import (
    DirectedRelation,
    EntityType,
    RelationType,
    validate_endpoints,
)
from data_platform.layer3_storage.m03_knowledge_graph.ports.graph import GraphRepository
from data_platform.layer3_storage.m03_knowledge_graph.public.v1.write import (
    GraphWritePageV1,
    GraphWriteResultV1,
)


class MaterializeGraphPage:
    def __init__(self, repository: GraphRepository) -> None:
        self._repository = repository

    def execute(self, page: GraphWritePageV1) -> GraphWriteResultV1:
        endpoint_types = {item.stable_id: EntityType(item.entity_type) for item in page.entities}
        for value in page.relations:
            relation = DirectedRelation(
                relation_id=value.relation_id,
                relation_version=value.relation_version,
                relation_type=RelationType(value.relation_type),
                source_stable_id=value.source_stable_id,
                source_type=EntityType(value.source_type),
                target_stable_id=value.target_stable_id,
                target_type=EntityType(value.target_type),
                checksum=value.relation_checksum,
            )
            validate_endpoints(relation, endpoint_types)
        return self._repository.write_page(page)


__all__ = ["MaterializeGraphPage"]
