import pytest

from data_platform.layer3_storage.m03_knowledge_graph.application import (
    MaterializeGraphPage,
    ReconcileGraphArtifact,
)
from data_platform.layer3_storage.m03_knowledge_graph.infrastructure.neo4j.repositories import (
    InMemoryGraphRepository,
)
from data_platform.layer3_storage.m03_knowledge_graph.public.v1.common import EvidencePointerV1
from data_platform.layer3_storage.m03_knowledge_graph.public.v1.write import (
    GraphEntityV1,
    GraphWritePageV1,
)

SHA = "a" * 64


def _page(checksum: str = SHA) -> GraphWritePageV1:
    entity = GraphEntityV1(
        stable_id="customer-1",
        entity_type="CUSTOMER",
        snapshot_id="snapshot-1",
        snapshot_version=1,
        snapshot_checksum=SHA,
        materialized_checksum=SHA,
        evidence=EvidencePointerV1(evidence_root=SHA, reference_ids=("evidence-1",)),
    )
    return GraphWritePageV1(
        organization_id="org-1",
        route_id="route-1",
        scope_key="scope-1",
        manifest_id="manifest-1",
        manifest_version=1,
        manifest_checksum=SHA,
        artifact_id="artifact-1",
        artifact_version=1,
        artifact_checksum=SHA,
        owner_root=SHA,
        page_key="page-1",
        page_checksum=checksum,
        idempotency_key="key-1",
        reference_receipt={
            "receipt_id": "receipt-1",
            "receipt_checksum": SHA,
            "reference_set_root": SHA,
        },
        entities=(entity,),
    )


@pytest.mark.unit
def test_page_replay_conflict_and_reconciliation() -> None:
    repository = InMemoryGraphRepository()
    service = MaterializeGraphPage(repository)
    first = service.execute(_page())
    replay = service.execute(_page())
    conflict = service.execute(_page("b" * 64))
    assert (first.status, replay.status, conflict.status) == (
        "INSERTED",
        "UNCHANGED",
        "CONFLICT",
    )
    receipts, root = ReconcileGraphArtifact(repository).execute("org-1", "route-1", ("page-1",))
    assert len(receipts) == 1 and len(root) == 64
