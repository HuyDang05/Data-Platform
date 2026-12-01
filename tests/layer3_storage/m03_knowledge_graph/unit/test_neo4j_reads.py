"""Neo4j bounded reads: manifest selection, membership-scoped hops, cursor and path order.

The transaction is scripted per fixed Cypher family; the Cypher text itself is exercised against
a real Neo4j only in the real-target lane.
"""

from typing import Any

import pytest

from data_platform.layer3_storage.m03_knowledge_graph.infrastructure.neo4j import queries
from data_platform.layer3_storage.m03_knowledge_graph.infrastructure.neo4j.repositories import (
    Neo4jGraphRepository,
)
from data_platform.layer3_storage.m03_knowledge_graph.public.v1.read import GraphReadRequestV1

pytestmark = pytest.mark.unit
TOKEN = "a" * 64
AUTH = {
    "principal_id": "user-1",
    "roles": ["GRAPH_READ"],
    "data_scopes": ["scope-1"],
    "purpose_code": "support",
    "policy_version": "1",
}


def _sha(value: str) -> str:
    return (value.encode().hex() * 64)[:64]


ENTITIES = {name: ("CUSTOMER" if name.startswith("c") else "ORDER") for name in ("c1", "o1", "o2")}
RELATIONS = {"r1": ("c1", "o1"), "r2": ("c1", "o2"), "r3": ("o1", "o2")}


class Tx:
    def __init__(self, *, projection: Any = "default", pinned_visible: bool = True) -> None:
        self.projection = (
            {"manifest_id": "m1", "manifest_checksum": TOKEN, "revoked": False}
            if projection == "default"
            else projection
        )
        self.pinned_visible = pinned_visible
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def run(self, query: str, **params: Any) -> Any:
        name = next(
            (key for key in dir(queries) if getattr(queries, key) is query),
            next((f"PATH_{d}" for d, text in queries.PATH_QUERIES.items() if text is query), "?"),
        )
        self.calls.append((name, params))
        return _Result(self._rows(name, params))

    def _rows(self, name: str, params: dict[str, Any]) -> list[dict[str, Any]]:
        if name == "READ_PROJECTION":
            return [] if self.projection is None else [self.projection]
        if name == "MANIFEST_MATERIALIZED":
            return [{"found": 1}]
        if name == "PINNED_VISIBLE":
            return [{"state": "HISTORICAL"}] if self.pinned_visible else []
        if name == "NEIGHBORS":
            rows = [
                {"relation_id": rid, "relation_checksum": _sha(rid), "relation_state": "CURRENT",
                 "stable_id": target if source == params["anchor_stable_id"] else source,
                 "checksum": _sha(target), "state": "CURRENT"}
                for rid, (source, target) in sorted(RELATIONS.items())
                if params["anchor_stable_id"] in (source, target) and rid > params["after"]
            ]  # fmt: skip
            return rows[: params["limit"]]
        if name == "READ_ENTITY_MEMBERSHIPS":
            return [{"stable_id": key, "checksum": _sha(key), "state": "CURRENT"}
                    for key in params["stable_ids"] if key in ENTITIES]  # fmt: skip
        if name == "READ_ENTITY_DETAILS":
            return [{"stable_id": item["stable_id"], "entity_type": ENTITIES[item["stable_id"]],
                     "snapshot_id": f"snap-{item['stable_id']}", "snapshot_checksum": _sha("s"),
                     "materialized_checksum": _sha("m"), "evidence_reference_ids": ["ev-1"]}
                    for item in params["items"]]  # fmt: skip
        if name == "READ_RELATION_DETAILS":
            return [{"relation_id": item["relation_id"], "relation_type": "PLACED",
                     "relation_version": 1, "relation_checksum": item["checksum"],
                     "source_stable_id": RELATIONS[item["relation_id"]][0],
                     "source_type": ENTITIES[RELATIONS[item["relation_id"]][0]],
                     "target_stable_id": RELATIONS[item["relation_id"]][1],
                     "target_type": ENTITIES[RELATIONS[item["relation_id"]][1]],
                     # r2 is a version written before l3m03_0004 backfilled its pointer.
                     "evidence_reference_ids": [] if item["relation_id"] == "r2"
                     else [item["relation_id"]]}
                    for item in params["items"]]  # fmt: skip
        if name == "PATH_1":
            return [_path(("c1", "o2"), ("r2",))]
        if name == "PATH_2":
            return [_path(("c1", "o1", "o2"), ("r1", "r3"))][: params["limit"]]
        raise AssertionError(name)


def _path(nodes: tuple[str, ...], relations: tuple[str, ...]) -> dict[str, Any]:
    return {
        "node_ids": list(nodes),
        "node_checksums": [_sha(n) for n in nodes],
        "node_states": ["CURRENT"] * len(nodes),
        "relation_ids": list(relations),
        "relation_checksums": [_sha(r) for r in relations],
        "relation_states": ["CURRENT"] * len(relations),
    }


class _Result:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self._rows = rows

    def __iter__(self) -> Any:
        return iter(self._rows)

    def single(self, strict: bool = False) -> Any:
        if strict and not self._rows:
            raise AssertionError("strict single() on an empty result")
        return self._rows[0] if self._rows else None


def _request(**values: Any) -> GraphReadRequestV1:
    base: dict[str, Any] = {
        "query": "NEIGHBORS",
        "organization_id": "org-1",
        "authorization": AUTH,
        "selector": {"mode": "CURRENT", "scope_key": "scope-1", "current_token": TOKEN},
        "anchor_stable_id": "c1",
    }
    base.update(values)
    return GraphReadRequestV1(**base)


def _read(tx: Tx, request: GraphReadRequestV1) -> Any:
    return Neo4jGraphRepository._read(tx, request=request)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "projection",
    [None, {"manifest_id": "m1", "manifest_checksum": "f" * 64, "revoked": False},
     {"manifest_id": "m1", "manifest_checksum": TOKEN, "revoked": True}],
)  # fmt: skip
def test_current_read_fails_closed_unless_the_projection_shows_the_token(projection: Any) -> None:
    tx = Tx(projection=projection)
    result = _read(tx, _request())
    assert (result.status, result.error.code) == ("NOT_READY", "VISIBILITY_LAG")
    assert [name for name, _ in tx.calls] == ["READ_PROJECTION"]


def test_neighbors_are_scoped_to_the_current_manifest_and_paged_by_cursor() -> None:
    tx = Tx()
    first = _read(tx, _request(limit=1, direction="OUTGOING"))
    neighbors = next(params for name, params in tx.calls if name == "NEIGHBORS")
    assert neighbors["manifest_id"] == "m1" and neighbors["states"] == ["CURRENT"]
    assert neighbors["first"] == "SOURCE" and neighbors["limit"] == 2  # one extra row = more
    assert first.status == "READY" and [e.relation_id for e in first.edges] == ["r1"]
    assert [n.stable_id for n in first.nodes] == ["c1", "o1"]
    assert first.nodes[0].artifact_id == "snap-c1" and first.nodes[0].evidence_reference_ids
    assert first.edges[0].evidence_reference_ids == ("r1",)
    assert first.next_cursor is not None

    second = _read(Tx(), _request(limit=1, direction="OUTGOING", cursor=first.next_cursor))
    assert [e.relation_id for e in second.edges] == ["r2"] and second.next_cursor is None
    assert second.edges[0].evidence_reference_ids == ()  # absent pointer stays absent
    # The cursor only continues the identical read.
    other = _read(Tx(), _request(limit=1, direction="BOTH", cursor=first.next_cursor))
    assert (other.status, other.error.code) == ("NOT_READY", "CURSOR_MISMATCH")


def test_paths_expand_shortest_first_and_stop_at_the_limit() -> None:
    tx = Tx()
    result = _read(tx, _request(query="PATH", target_stable_id="o2", max_depth=3, limit=2))
    assert [[n.stable_id for n in p.nodes] for p in result.paths] == [
        ["c1", "o2"],
        ["c1", "o1", "o2"],
    ]
    assert [name for name, _ in tx.calls if name.startswith("PATH_")] == ["PATH_1", "PATH_2"]
    assert result.paths[1].edges[1].source_stable_id == "o1"


def test_pinned_read_needs_an_activated_unrevoked_manifest() -> None:
    selector = {
        "mode": "PINNED",
        "scope_key": "scope-1",
        "manifest_id": "m0",
        "manifest_version": 1,
        "manifest_checksum": "b" * 64,
    }
    hidden = _read(Tx(pinned_visible=False), _request(selector=selector))
    assert (hidden.status, hidden.error.code) == ("NOT_READY", "PINNED_NOT_VISIBLE")
    tx = Tx()
    assert _read(tx, _request(selector=selector)).status == "READY"
    params = next(params for name, params in tx.calls if name == "NEIGHBORS")
    assert params["manifest_id"] == "m0" and params["states"] == ["CURRENT", "HISTORICAL"]


def test_hop_cypher_walks_relation_nodes_in_both_stored_directions() -> None:
    # Regression: the old path query matched (entity)-[:SOURCE|TARGET*]->(entity), which can
    # never match because both relationships point from the relation version to the entities.
    for depth in (1, 2, 3):
        text = queries.path_query(depth)
        assert text.count("<-[a") == depth and text.count("]->(n") == depth
        assert text.count("object_kind = 'RELATION_VERSION'") == depth
        assert "$target_stable_id" in text and "*" not in text.replace("**", "")
