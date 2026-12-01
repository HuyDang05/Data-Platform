"""A Neo4j graph page is written with a few batched statements and verified row by row."""

from typing import Any

import pytest

from data_platform.layer3_storage.m03_knowledge_graph.infrastructure.neo4j import queries
from data_platform.layer3_storage.m03_knowledge_graph.infrastructure.neo4j.repositories import (
    Neo4jGraphRepository,
)
from data_platform.layer3_storage.m03_knowledge_graph.public.v1.common import EvidencePointerV1
from data_platform.layer3_storage.m03_knowledge_graph.public.v1.write import (
    GraphEntityV1,
    GraphRelationV1,
    GraphWritePageV1,
)

pytestmark = pytest.mark.unit
SHA = "a" * 64


def _page(entities: int = 300) -> GraphWritePageV1:
    evidence = EvidencePointerV1(evidence_root=SHA, reference_ids=("evidence-1",))
    nodes = tuple(
        GraphEntityV1(
            stable_id=f"customer-{index}",
            entity_type="CUSTOMER" if index % 2 else "ORDER",
            snapshot_id=f"snap-{index}",
            snapshot_version=1,
            snapshot_checksum=SHA,
            materialized_checksum=SHA,
            evidence=evidence,
        )
        for index in range(entities)
    )
    relations = tuple(
        GraphRelationV1(
            relation_id=f"relation-{index}",
            relation_version=1,
            relation_checksum=SHA,
            relation_type="PLACED",
            source_stable_id=f"customer-{index + 1}",
            source_type="CUSTOMER",
            target_stable_id=f"customer-{index}",
            target_type="ORDER",
            materialized_checksum=SHA,
            evidence=evidence,
        )
        for index in range(0, min(entities - 1, 150), 2)
    )
    return GraphWritePageV1(
        organization_id="org-1", route_id="route-1", scope_key="scope-1",
        manifest_id="manifest-1", manifest_version=1, manifest_checksum=SHA,
        artifact_id="artifact-1", artifact_version=1, artifact_checksum=SHA, owner_root=SHA,
        page_key="page-1", page_checksum=SHA, idempotency_key="idempotency-1",
        reference_receipt={"receipt_id": "r", "receipt_checksum": SHA, "reference_set_root": SHA},
        entities=nodes, relations=relations,
    )  # fmt: skip


class Tx:
    def __init__(self, *, drop: str | None = None, drift: str | None = None) -> None:
        self.calls: list[str] = []
        self.drop, self.drift = drop, drift

    def run(self, query: str, **params: Any) -> Any:
        name = next(key for key in dir(queries) if getattr(queries, key) is query)
        self.calls.append(name)
        self.params = getattr(self, "params", {})
        self.params[name] = params
        if name == "READ_PAGE_RECEIPT":
            return _Result([])
        if name in {"UPSERT_MANIFEST", "WRITE_PAGE_RECEIPT"}:
            return _Result([{"checksum": SHA, "page_checksum": SHA, "graph_root": SHA}])
        key_field = {"UPSERT_ENTITIES": "stable_id", "UPSERT_RELATIONS": "relation_id",
                     "UPSERT_MEMBERSHIPS": "object_key"}[name]  # fmt: skip
        rows = []
        for row in params["rows"]:
            key = row[key_field]
            if key == self.drop:
                continue  # e.g. an entity type conflict filters the row out
            checksum = "b" * 64 if key == self.drift else SHA
            rows.append({"key": key, "checksum": checksum})
        return _Result(rows)


class _Result:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self._rows = rows

    def __iter__(self) -> Any:
        return iter(self._rows)

    def single(self, strict: bool = False) -> Any:
        return self._rows[0] if self._rows else None


def _write(tx: Tx, page: GraphWritePageV1) -> Any:
    return Neo4jGraphRepository._write_page(tx, page=page)  # type: ignore[arg-type]


def test_a_page_costs_a_constant_number_of_statements() -> None:
    tx = Tx()
    result = _write(tx, _page())
    assert result.status == "INSERTED" and result.receipt.accepted_count == 375
    assert tx.calls == [
        "READ_PAGE_RECEIPT",
        "UPSERT_MANIFEST",
        "UPSERT_ENTITIES",
        "UPSERT_RELATIONS",
        "UPSERT_MEMBERSHIPS",
        "WRITE_PAGE_RECEIPT",
    ]
    # Relation versions keep their evidence pointer ids, as entity versions do.
    relation_rows = tx.params["UPSERT_RELATIONS"]["rows"]
    assert relation_rows and all(
        row["evidence_reference_ids"] == ["evidence-1"] for row in relation_rows
    )


@pytest.mark.parametrize(
    ("tx", "message"),
    [
        (Tx(drop="customer-7"), "entity write incomplete"),
        (Tx(drop="relation-4"), "relation write incomplete"),
        (Tx(drift="customer-3"), "entity immutable checksum conflict"),
    ],
)
def test_a_missing_or_drifted_row_fails_the_whole_page(tx: Tx, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        _write(tx, _page())
    assert "WRITE_PAGE_RECEIPT" not in tx.calls  # the transaction never commits a receipt
