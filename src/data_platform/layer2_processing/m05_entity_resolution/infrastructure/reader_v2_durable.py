"""Durable M05 V2 reader over the persisted resolution graph.

M05 seals one V1 batch per workflow step, and a V1 batch lists only what that
step changed.  A downstream consumer (M06) needs the graph around those
entities as it is now: the current snapshot of every entity of the batch, all
relations touching them (relations are often written by a *later* step, e.g. a
PDF mention resolved after the customer it names), and the one-hop neighbour
entities those relations point at.  This store projects exactly that view from
the durable M05 collections into the exact V2 contracts:

* ``resolve``/``read_page`` are keyed by the sealed V1 batch identity and root;
* ``lookup_exact`` resolves any member, entity snapshot or relation of the
  organization, verified by checksum, so a consumer can follow the graph
  beyond one hop without guessing.

Golden-record attribute bindings are not projected (``attributes=()``): their
values live in M04 outputs, which every member references exactly.
"""

from __future__ import annotations

import threading
from collections import OrderedDict, defaultdict
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from data_platform.layer2_processing.m01_processing_workflow.public.v2.references import ExactRefV1
from data_platform.layer2_processing.m05_entity_resolution.domain import digest
from data_platform.layer2_processing.m05_entity_resolution.ports import UnitOfWorkFactory
from data_platform.layer2_processing.m05_entity_resolution.public.v1 import (
    EntityResolutionBatchReadRequestV1,
    EntityType,
    RelationType,
)
from data_platform.layer2_processing.m05_entity_resolution.public.v2 import (
    CanonicalEntitySnapshotV2,
    EntityMembershipV2,
    EntityResolutionBatchPageV2,
    EntityResolutionBatchReadRequestV2,
    EntityResolutionBatchReferenceV2,
    ExactEntityLookupRequestV2,
    ExactEntityMemberRefV2,
    UpstreamEntityRelationRefV2,
)

_PAGE_SIZE = 500
_CACHE_SIZE = 16


def _plain(value: Any) -> dict[str, Any]:
    if hasattr(value, "model_dump"):
        return dict(value.model_dump(mode="json"))
    return dict(value)


def _all(store: Any, collection: str, organization_id: str) -> tuple[dict[str, Any], ...]:
    reader = getattr(store, "list_raw_collection", None)
    rows = (
        reader(collection, organization_id)
        if callable(reader)
        else store.list_collection(collection, organization_id, limit=10_000_000)
    )
    return tuple(_plain(row) for row in rows)


@dataclass(frozen=True, slots=True)
class _Graph:
    """Organization-wide relation and membership indexes (cached by size)."""

    signature: tuple[int, ...]
    relations: dict[str, dict[str, Any]]
    by_entity: dict[str, tuple[str, ...]]
    membership: dict[tuple[str, str], dict[str, Any]]


@dataclass(frozen=True, slots=True)
class _View:
    reference: EntityResolutionBatchReferenceV2
    pages: tuple[EntityResolutionBatchPageV2, ...]


class DurableResolutionReaderV2Store:
    """``ResolutionReaderV2Store`` backed by the durable M05 unit of work."""

    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory
        self._lock = threading.Lock()
        self._graphs: dict[str, _Graph] = {}
        self._views: OrderedDict[tuple[str, str, str, tuple[int, ...]], _View] = OrderedDict()

    # -- graph indexes ----------------------------------------------------
    def _signature(self, store: Any, organization_id: str) -> tuple[int, ...]:
        counter = getattr(store, "count_collection", None)
        if not callable(counter):
            return (-1,)
        return tuple(
            int(counter(name, organization_id))
            for name in ("relations", "memberships", "entity_heads", "review_decisions")
        )

    def _graph(self, store: Any, organization_id: str) -> _Graph:
        signature = self._signature(store, organization_id)
        cached = self._graphs.get(organization_id)
        if cached is not None and cached.signature == signature and signature != (-1,):
            return cached
        relations = {
            str(row["relation_id"]): row for row in _all(store, "relations", organization_id)
        }
        touching: dict[str, list[str]] = defaultdict(list)
        for relation_id, row in sorted(relations.items()):
            touching[str(row["source_ref"])].append(relation_id)
            touching[str(row["target_ref"])].append(relation_id)
        membership: dict[tuple[str, str], dict[str, Any]] = {}
        for row in _all(store, "memberships", organization_id):
            membership[(str(row["snapshot_id"]), str(row["member_version_id"]))] = row
        graph = _Graph(
            signature,
            relations,
            {key: tuple(value) for key, value in touching.items()},
            membership,
        )
        self._graphs[organization_id] = graph
        return graph

    # -- V2 projections ---------------------------------------------------
    @staticmethod
    def _member(organization_id: str, stored: dict[str, Any]) -> ExactEntityMemberRefV2:
        member = stored["member"]
        return ExactEntityMemberRefV2(
            organization_id=organization_id,
            logical_member_id=member.get("logical_member_id") or member["member_version_id"],
            member_version_id=member["member_version_id"],
            entity_type=EntityType(member["entity_type"]),
            normalized_output=ExactRefV1(
                owner="L2-M04",
                # The member's slice of one exact M04 output version: the id is
                # M05's per-member slice digest, the checksum is the M04 output
                # checksum (join key for consumers).
                kind="NORMALIZED_OUTPUT_SLICE",
                organization_id=organization_id,
                object_id=member["normalized_output_id"],
                version=int(member["normalized_output_version"]),
                schema_name="data-platform.l2.m04.normalized-output",
                schema_version="1.0",
                checksum=member["normalized_output_checksum"],
            ),
            evidence_root=member["evidence_root"],
            member_checksum=member["member_checksum"],
        )

    @staticmethod
    def _relation(organization_id: str, row: dict[str, Any]) -> UpstreamEntityRelationRefV2:
        return UpstreamEntityRelationRefV2(
            organization_id=organization_id,
            relation_id=row["relation_id"],
            relation_type=RelationType(row["relation_type"]),
            source_entity_id=row["source_ref"],
            target_entity_id=row["target_ref"],
            evidence_root=row["evidence_root"],
            relation_checksum=row["relation_checksum"],
        )

    def _snapshot(
        self,
        organization_id: str,
        head: dict[str, Any],
        members: dict[str, ExactEntityMemberRefV2],
        graph: _Graph,
    ) -> tuple[CanonicalEntitySnapshotV2, tuple[EntityMembershipV2, ...]] | None:
        entity_id = str(head["entity_id"])
        snapshot_id = str(head["snapshot_id"])
        memberships: list[EntityMembershipV2] = []
        for member_id in head.get("member_version_ids", ()):
            member = members.get(str(member_id))
            if member is None:
                continue
            stored = graph.membership.get((snapshot_id, str(member_id)))
            decision_id = (
                str(stored["decision_id"])
                if stored is not None
                else digest("singleton-decision", str(member_id))
            )
            material = [entity_id, snapshot_id, member.member_checksum, decision_id, "ACTIVE"]
            memberships.append(
                EntityMembershipV2(
                    organization_id=organization_id,
                    entity_id=entity_id,
                    snapshot_id=snapshot_id,
                    member=member,
                    decision_id=decision_id,
                    state="ACTIVE",
                    membership_checksum=digest("v2-membership", material),
                )
            )
        if not memberships:
            return None
        relations = tuple(
            self._relation(organization_id, graph.relations[relation_id])
            for relation_id in graph.by_entity.get(entity_id, ())
        )[:500]
        snapshot = CanonicalEntitySnapshotV2(
            organization_id=organization_id,
            entity_id=entity_id,
            entity_type=EntityType(head["entity_type"]),
            snapshot_id=snapshot_id,
            snapshot_version=int(head.get("snapshot_version", 1)),
            memberships=tuple(memberships[:500]),
            attributes=(),
            relations=relations,
            policy_checksum=head["policy_checksum"],
            predecessor_snapshot_id=head.get("predecessor_snapshot_id"),
            snapshot_checksum=head["snapshot_checksum"],
        )
        return snapshot, tuple(memberships)

    def _snapshots_for(
        self, store: Any, organization_id: str, entity_ids: list[str], graph: _Graph
    ) -> tuple[
        list[CanonicalEntitySnapshotV2],
        list[EntityMembershipV2],
        dict[str, ExactEntityMemberRefV2],
    ]:
        heads = store.get_many("entity_heads", organization_id, tuple(entity_ids))
        plain_heads = {key: _plain(value) for key, value in heads.items()}
        member_ids = tuple(
            dict.fromkeys(
                str(member_id)
                for entity_id in entity_ids
                if entity_id in plain_heads
                for member_id in plain_heads[entity_id].get("member_version_ids", ())
            )
        )
        profiles = store.get_many("member_profiles", organization_id, member_ids)
        members = {
            key: self._member(organization_id, _plain(value)) for key, value in profiles.items()
        }
        snapshots: list[CanonicalEntitySnapshotV2] = []
        memberships: list[EntityMembershipV2] = []
        for entity_id in entity_ids:
            head = plain_heads.get(entity_id)
            if head is None:
                continue
            projected = self._snapshot(organization_id, head, members, graph)
            if projected is None:
                continue
            snapshots.append(projected[0])
            memberships.extend(projected[1])
        return snapshots, memberships, members

    def _view(self, organization_id: str, batch_id: str, root: str) -> _View | None:
        with self._lock, self._uow_factory() as uow:
            store = uow.store
            batch = store.get_batch(organization_id, batch_id)
            if batch is None or batch.root_checksum != root:
                return None
            graph = self._graph(store, organization_id)
            key = (organization_id, batch_id, root, graph.signature)
            cached = self._views.get(key)
            if cached is not None:
                self._views.move_to_end(key)
                return cached
            batch_entities: list[str] = []
            cursor: str | None = None
            while True:
                page = store.read_page(
                    EntityResolutionBatchReadRequestV1(
                        organization_id=organization_id,
                        consumer_module="L2-M06",
                        batch_id=UUID(batch_id),
                        root_checksum=root,
                        cursor=cursor,
                        page_size=500,
                    )
                )
                if page is None:
                    break
                batch_entities.extend(item.entity_id for item in page.snapshots)
                cursor = page.next_cursor
                if cursor is None:
                    break
            own = list(dict.fromkeys(batch_entities))
            own_set = set(own)
            relation_ids = tuple(
                dict.fromkeys(
                    relation_id
                    for entity_id in own
                    for relation_id in graph.by_entity.get(entity_id, ())
                )
            )
            neighbours = sorted(
                {
                    endpoint
                    for relation_id in relation_ids
                    for endpoint in (
                        str(graph.relations[relation_id]["source_ref"]),
                        str(graph.relations[relation_id]["target_ref"]),
                    )
                    if endpoint not in own_set
                }
            )
            snapshots, memberships, members = self._snapshots_for(
                store, organization_id, own + neighbours, graph
            )
            relations = [
                self._relation(organization_id, graph.relations[relation_id])
                for relation_id in relation_ids
            ]
            member_refs = sorted(members.values(), key=lambda item: item.member_version_id)
            collections = (member_refs, memberships, snapshots, relations)
            page_count = max(1, *(-(-len(items) // _PAGE_SIZE) for items in collections))
            pages: list[EntityResolutionBatchPageV2] = []
            for index in range(page_count):
                window = slice(index * _PAGE_SIZE, (index + 1) * _PAGE_SIZE)
                page_members = tuple(member_refs[window])
                page_memberships = tuple(memberships[window])
                page_snapshots = tuple(snapshots[window])
                page_relations = tuple(relations[window])
                pages.append(
                    EntityResolutionBatchPageV2(
                        organization_id=organization_id,
                        batch_id=UUID(batch_id),
                        batch_version=1,
                        root_checksum=root,
                        members=page_members,
                        memberships=page_memberships,
                        snapshots=page_snapshots,
                        relations=page_relations,
                        next_cursor=str(index + 1) if index + 1 < page_count else None,
                        page_checksum=digest(
                            "v2-batch-page",
                            [
                                batch_id,
                                root,
                                index,
                                [item.member_checksum for item in page_members],
                                [item.membership_checksum for item in page_memberships],
                                [item.snapshot_checksum for item in page_snapshots],
                                [item.relation_checksum for item in page_relations],
                            ],
                        ),
                    )
                )
            reference = EntityResolutionBatchReferenceV2(
                organization_id=organization_id,
                batch_id=UUID(batch_id),
                batch_version=1,
                member_count=len(member_refs),
                membership_count=len(memberships),
                snapshot_count=len(snapshots),
                relation_count=len(relations),
                review_requirement_count=0,
                root_checksum=root,
                terminal_checkpoint_checksum=digest(
                    "terminal-checkpoint", [str(batch.terminal_checkpoint_id), root]
                ),
            )
            view = _View(reference, tuple(pages))
            self._views[key] = view
            while len(self._views) > _CACHE_SIZE:
                self._views.popitem(last=False)
            return view

    # -- ResolutionReaderV2Store ------------------------------------------
    def get_batch_v2(
        self, request: EntityResolutionBatchReadRequestV2
    ) -> EntityResolutionBatchReferenceV2 | None:
        if request.batch_version != 1:
            return None
        view = self._view(request.organization_id, str(request.batch_id), request.root_checksum)
        return None if view is None else view.reference

    def read_page_v2(
        self, request: EntityResolutionBatchReadRequestV2
    ) -> EntityResolutionBatchPageV2 | None:
        if request.batch_version != 1:
            return None
        view = self._view(request.organization_id, str(request.batch_id), request.root_checksum)
        if view is None:
            return None
        try:
            index = 0 if request.cursor is None else int(request.cursor)
        except ValueError:
            return None
        return view.pages[index] if 0 <= index < len(view.pages) else None

    def lookup_exact_v2(
        self, request: ExactEntityLookupRequestV2
    ) -> ExactEntityMemberRefV2 | CanonicalEntitySnapshotV2 | UpstreamEntityRelationRefV2 | None:
        organization_id = request.organization_id
        with self._lock, self._uow_factory() as uow:
            store = uow.store
            if request.object_kind == "MEMBER":
                stored = store.get("member_profiles", organization_id, request.object_id)
                return None if stored is None else self._member(organization_id, _plain(stored))
            if request.object_kind == "RELATION":
                row = store.get("relations", organization_id, request.object_id)
                return None if row is None else self._relation(organization_id, _plain(row))
            graph = self._graph(store, organization_id)
            entity_id = request.object_id
            if store.get("entity_heads", organization_id, entity_id) is None:
                snapshot = store.get("snapshots", organization_id, request.object_id)
                if snapshot is None:
                    return None
                entity_id = str(_plain(snapshot)["entity_id"])
            snapshots, _, _ = self._snapshots_for(store, organization_id, [entity_id], graph)
            return snapshots[0] if snapshots else None


__all__ = ["DurableResolutionReaderV2Store"]
