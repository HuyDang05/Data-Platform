"""Read committed page receipts before acknowledgment or replay."""

from data_platform.layer3_storage.m03_knowledge_graph.domain.integrity import graph_root
from data_platform.layer3_storage.m03_knowledge_graph.ports.graph import GraphRepository
from data_platform.layer3_storage.m03_knowledge_graph.public.v1.write import GraphPageReceiptV1


class ReconcileGraphArtifact:
    def __init__(self, repository: GraphRepository) -> None:
        self._repository = repository

    def execute(
        self,
        organization_id: str,
        route_id: str,
        page_keys: tuple[str, ...],
    ) -> tuple[tuple[GraphPageReceiptV1, ...], str]:
        receipts: list[GraphPageReceiptV1] = []
        for page_key in page_keys:
            receipt = self._repository.read_receipt(organization_id, route_id, page_key)
            if receipt is None:
                raise ValueError(f"missing graph page receipt: {page_key}")
            receipts.append(receipt)
        root = graph_root([receipt.graph_root for receipt in receipts])
        return tuple(receipts), root


__all__ = ["ReconcileGraphArtifact"]
