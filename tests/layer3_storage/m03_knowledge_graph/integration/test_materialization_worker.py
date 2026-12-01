from collections.abc import Iterable

import pytest

from data_platform.layer3_storage.m03_knowledge_graph.application import MaterializeGraphPage
from data_platform.layer3_storage.m03_knowledge_graph.infrastructure.neo4j.repositories import (
    InMemoryGraphRepository,
)
from data_platform.layer3_storage.m03_knowledge_graph.public.v1.common import EvidencePointerV1
from data_platform.layer3_storage.m03_knowledge_graph.public.v1.materialization import (
    GraphCheckpointAcknowledgmentV1,
    GraphMaterializationTaskV1,
)
from data_platform.layer3_storage.m03_knowledge_graph.public.v1.write import (
    GraphEntityV1,
    GraphWritePageV1,
)
from data_platform.layer3_storage.m03_knowledge_graph.workers.tasks import GraphArtifactMaterializer

SHA = "a" * 64


def _task() -> GraphMaterializationTaskV1:
    return GraphMaterializationTaskV1(
        organization_id="org-1",
        route_id="route-1",
        scope_key="scope-1",
        manifest_id="manifest-1",
        manifest_version=1,
        manifest_checksum=SHA,
        group="ENTITY_RESOLUTION",
        producer_module="L2-M05",
        artifact_id="artifact-1",
        artifact_version=1,
        artifact_checksum=SHA,
        owner_root=SHA,
        reference_receipt_id="receipt-1",
        reference_receipt_checksum=SHA,
    )


def _page() -> GraphWritePageV1:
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
        page_checksum=SHA,
        idempotency_key="key-1",
        reference_receipt={
            "receipt_id": "receipt-1",
            "receipt_checksum": SHA,
            "reference_set_root": SHA,
        },
        entities=(
            GraphEntityV1(
                stable_id="customer-1",
                entity_type="CUSTOMER",
                snapshot_id="snapshot-1",
                snapshot_version=1,
                snapshot_checksum=SHA,
                materialized_checksum=SHA,
                evidence=EvidencePointerV1(evidence_root=SHA, reference_ids=("evidence-1",)),
            ),
        ),
    )


class _Source:
    def pages(self, _task: GraphMaterializationTaskV1) -> Iterable[GraphWritePageV1]:
        yield _page()


class _Metadata:
    def __init__(self) -> None:
        self.fail_ack = True
        self.acknowledgments: list[GraphCheckpointAcknowledgmentV1] = []

    def validate_task(self, _task: GraphMaterializationTaskV1) -> None:
        return None

    def acknowledge(self, acknowledgment: GraphCheckpointAcknowledgmentV1) -> None:
        if self.fail_ack:
            self.fail_ack = False
            raise RuntimeError("simulated crash after commit")
        self.acknowledgments.append(acknowledgment)

    def current_token(self, _organization_id: str, _scope_key: str) -> str:
        return SHA


@pytest.mark.integration
def test_crash_after_commit_before_ack_replays_unchanged_without_duplicate() -> None:
    repository = InMemoryGraphRepository()
    metadata = _Metadata()
    worker = GraphArtifactMaterializer(
        source=_Source(),
        materialize=MaterializeGraphPage(repository),
        metadata=metadata,
    )
    with pytest.raises(RuntimeError, match="after commit"):
        worker.run(_task())
    outcome = worker.run(_task())
    assert outcome.status == "COMPLETED"
    assert (outcome.pages_committed, outcome.pages_unchanged) == (0, 1)
    assert len(repository.pages) == 1
    assert len(metadata.acknowledgments) == 1
