"""M04 authority boundary; M03 never fabricates these facts."""

from typing import Protocol

from data_platform.layer3_storage.m03_knowledge_graph.public.v1.materialization import (
    GraphCheckpointAcknowledgmentV1,
    GraphMaterializationTaskV1,
)


class MetadataAuthority(Protocol):
    def validate_task(self, task: GraphMaterializationTaskV1) -> None: ...

    def acknowledge(self, acknowledgment: GraphCheckpointAcknowledgmentV1) -> None: ...

    def current_token(self, organization_id: str, scope_key: str) -> str: ...


__all__ = ["MetadataAuthority"]
