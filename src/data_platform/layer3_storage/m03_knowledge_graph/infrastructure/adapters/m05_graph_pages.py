"""Public M05 V2 batch → bounded graph pages where every relation carries both endpoints.

The whole sealed batch is read first (snapshots and relations may sit on different M05 pages),
then pages are packed deterministically: each relation travels with its two typed endpoint
entities (re-stating an entity on several pages is an idempotent MERGE), followed by pages of the
remaining entities. A relation whose typed endpoints are outside the graph allowlist is skipped
and counted, never coerced. A relation with an endpoint in another batch (M05 links entities
across batches and sources) is deferred: it is stored with the manifest and resolved, or
recorded as skipped, when the manifest is activated.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any
from uuid import UUID

from data_platform.layer2_processing.m05_entity_resolution.public.v2 import (
    EntityResolutionBatchReadRequestV2,
)
from data_platform.layer3_storage.m03_knowledge_graph.application.materialize_route import (
    GraphPageDraft,
    GraphSourceError,
)
from data_platform.layer3_storage.m03_knowledge_graph.domain.integrity import graph_root
from data_platform.layer3_storage.m03_knowledge_graph.domain.relations import (
    ALLOWED_ENDPOINTS,
    EntityType,
    RelationType,
)
from data_platform.layer3_storage.m03_knowledge_graph.ports.materialization_readers import (
    EntityMaterializationReader,
)
from data_platform.layer3_storage.m03_knowledge_graph.public.v1.common import (
    EvidencePointerV1,
    ReferenceValidationReceiptV1,
)
from data_platform.layer3_storage.m03_knowledge_graph.public.v1.write import (
    GraphDeferredRelationV1,
    GraphEntityV1,
    GraphRelationV1,
    GraphWritePageV1,
)
from data_platform.layer3_storage.m04_metadata_lineage.public.v1 import MaterializationRouteV1

PAGE_ITEMS = 500


def _entity(snapshot: Any) -> GraphEntityV1:
    entity_type = str(snapshot.entity_type.value)
    member_roots = sorted({item.member.evidence_root for item in snapshot.memberships})
    return GraphEntityV1(
        stable_id=snapshot.entity_id,
        entity_type=entity_type,  # type: ignore[arg-type]
        snapshot_id=snapshot.snapshot_id,
        snapshot_version=snapshot.snapshot_version,
        snapshot_checksum=snapshot.snapshot_checksum,
        materialized_checksum=graph_root(
            [snapshot.entity_id, entity_type, snapshot.snapshot_id, snapshot.snapshot_checksum]
        ),
        evidence=EvidencePointerV1(
            evidence_root=graph_root(member_roots), reference_ids=(snapshot.snapshot_id,)
        ),
    )


def _relation(relation: Any, source_type: str, target_type: str) -> GraphRelationV1:
    relation_type = str(relation.relation_type.value)
    return GraphRelationV1(
        relation_id=relation.relation_id,
        relation_version=1,
        relation_checksum=relation.relation_checksum,
        relation_type=relation_type,  # type: ignore[arg-type]
        source_stable_id=relation.source_entity_id,
        source_type=source_type,  # type: ignore[arg-type]
        target_stable_id=relation.target_entity_id,
        target_type=target_type,  # type: ignore[arg-type]
        materialized_checksum=graph_root(
            [
                relation.relation_id,
                relation_type,
                relation.source_entity_id,
                relation.target_entity_id,
            ]
        ),
        evidence=EvidencePointerV1(
            evidence_root=relation.evidence_root, reference_ids=(relation.relation_id,)
        ),
    )


def _deferred(relation: Any) -> GraphDeferredRelationV1:
    relation_type = str(relation.relation_type.value)
    return GraphDeferredRelationV1(
        relation_id=relation.relation_id,
        relation_version=1,
        relation_checksum=relation.relation_checksum,
        relation_type=relation_type,  # type: ignore[arg-type]
        source_stable_id=relation.source_entity_id,
        target_stable_id=relation.target_entity_id,
        materialized_checksum=graph_root(
            [
                relation.relation_id,
                relation_type,
                relation.source_entity_id,
                relation.target_entity_id,
            ]
        ),
        evidence=EvidencePointerV1(
            evidence_root=relation.evidence_root, reference_ids=(relation.relation_id,)
        ),
    )


class M05GraphPageSource:
    def __init__(
        self, reader: EntityMaterializationReader, *, page_items: int = PAGE_ITEMS
    ) -> None:
        if not 3 <= page_items <= PAGE_ITEMS:
            raise ValueError("invalid graph page size")
        self._reader = reader
        self._page_items = page_items
        self.skipped_relations = 0

    def _read_batch(self, route: MaterializationRouteV1) -> tuple[dict[str, Any], dict[str, Any]]:
        try:
            batch_id = UUID(route.artifact_id)
        except ValueError as error:
            raise GraphSourceError("L3-M03-SCHEMA-CONFLICT") from error
        request = EntityResolutionBatchReadRequestV2(
            organization_id=route.organization_id,
            consumer_module="L3-M03",
            batch_id=batch_id,
            batch_version=route.artifact_version,
            root_checksum=route.artifact_checksum,
            page_size=PAGE_ITEMS,
        )
        snapshots: dict[str, Any] = {}
        relations: dict[str, Any] = {}
        cursor: str | None = None
        while True:
            page = self._reader.read_page(request.model_copy(update={"cursor": cursor}))
            if page.organization_id != route.organization_id:
                raise GraphSourceError("L3-M03-TENANT-MISMATCH")
            if page.root_checksum != route.artifact_checksum:
                raise GraphSourceError("L3-M03-INTEGRITY-CONFLICT")
            for snapshot in page.snapshots:
                prior = snapshots.get(snapshot.entity_id)
                if prior is not None and prior.snapshot_checksum != snapshot.snapshot_checksum:
                    raise GraphSourceError("L3-M03-DUPLICATE-ENTITY-SNAPSHOT")
                snapshots[snapshot.entity_id] = snapshot
                for relation in snapshot.relations:
                    relations.setdefault(relation.relation_id, relation)
            for relation in page.relations:
                relations[relation.relation_id] = relation
            cursor = page.next_cursor
            if cursor is None:
                return snapshots, relations

    def pages(self, route: MaterializationRouteV1) -> Iterator[GraphPageDraft]:
        self.skipped_relations = 0
        snapshots, relations = self._read_batch(route)
        entities = {key: _entity(value) for key, value in sorted(snapshots.items())}
        kept: list[GraphRelationV1] = []
        deferred: list[GraphDeferredRelationV1] = []
        for relation_id in sorted(relations):
            relation = relations[relation_id]
            source = entities.get(relation.source_entity_id)
            target = entities.get(relation.target_entity_id)
            if source is None or target is None:
                deferred.append(_deferred(relation))
                continue
            allowed = ALLOWED_ENDPOINTS.get(RelationType(str(relation.relation_type.value)))
            if allowed != (EntityType(source.entity_type), EntityType(target.entity_type)):
                self.skipped_relations += 1
                continue
            kept.append(_relation(relation, source.entity_type, target.entity_type))

        number = 0
        emitted: set[str] = set()
        page_entities: dict[str, GraphEntityV1] = {}
        page_relations: list[GraphRelationV1] = []
        for relation in kept:
            needed = [
                key
                for key in dict.fromkeys((relation.source_stable_id, relation.target_stable_id))
                if key not in page_entities
            ]
            if len(page_entities) + len(page_relations) + len(needed) + 1 > self._page_items:
                number += 1
                yield self._draft(route, number, page_entities, page_relations)
                emitted.update(page_entities)
                page_entities, page_relations = {}, []
                needed = list(dict.fromkeys((relation.source_stable_id, relation.target_stable_id)))
            for key in needed:
                page_entities[key] = entities[key]
            page_relations.append(relation)
        emitted.update(page_entities)
        for key, entity in entities.items():
            if key in emitted:
                continue
            if len(page_entities) + len(page_relations) + 1 > self._page_items:
                number += 1
                yield self._draft(route, number, page_entities, page_relations)
                page_entities, page_relations = {}, []
            page_entities[key] = entity
        page_deferred: list[GraphDeferredRelationV1] = []
        for relation in deferred:
            if len(page_entities) + len(page_relations) + len(page_deferred) + 1 > (
                self._page_items
            ):
                number += 1
                yield self._draft(route, number, page_entities, page_relations, page_deferred)
                page_entities, page_relations, page_deferred = {}, [], []
            page_deferred.append(relation)
        if page_entities or page_relations or page_deferred:
            number += 1
            yield self._draft(route, number, page_entities, page_relations, page_deferred)

    @staticmethod
    def _draft(
        route: MaterializationRouteV1,
        number: int,
        entities: dict[str, GraphEntityV1],
        relations: list[GraphRelationV1],
        deferred: list[GraphDeferredRelationV1] | None = None,
    ) -> GraphPageDraft:
        body_entities = tuple(entities.values())
        body_relations = tuple(relations)
        body_deferred = tuple(deferred or ())
        page_key = f"{number:06d}"
        receipt = route.reference_validation_receipt
        body: dict[str, Any] = {
            "entities": [item.model_dump(mode="json") for item in body_entities],
            "relations": [item.model_dump(mode="json") for item in body_relations],
        }
        if body_deferred:  # pages without deferred relations keep their earlier checksum
            body["deferred_relations"] = [item.model_dump(mode="json") for item in body_deferred]
        checksum = graph_root(body)
        return GraphPageDraft(
            number,
            GraphWritePageV1(
                organization_id=route.organization_id,
                route_id=route.route_id,
                scope_key=route.scope_key,
                manifest_id=route.manifest_id,
                manifest_version=route.manifest_version,
                manifest_checksum=route.manifest_checksum,
                artifact_id=route.artifact_id,
                artifact_version=route.artifact_version,
                artifact_checksum=route.artifact_checksum,
                owner_root=route.artifact_checksum,
                page_key=page_key,
                page_checksum=checksum,
                idempotency_key=f"{route.route_id}:{page_key}",
                reference_receipt=ReferenceValidationReceiptV1(
                    receipt_id=receipt.receipt_id,
                    receipt_checksum=receipt.receipt_checksum,
                    reference_set_root=receipt.reference_set_root,
                ),
                entities=body_entities,
                relations=body_relations,
                deferred_relations=body_deferred,
            ),
        )


__all__ = ["PAGE_ITEMS", "M05GraphPageSource"]
