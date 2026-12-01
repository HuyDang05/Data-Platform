"""Fail-closed callback adapter for the public M04 authority."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from data_platform.layer3_storage.m03_knowledge_graph.public.v1.materialization import (
    GraphCheckpointAcknowledgmentV1,
    GraphMaterializationTaskV1,
)


class M04MetadataAdapter:
    def __init__(
        self,
        *,
        validate: Callable[[GraphMaterializationTaskV1], bool] | None,
        acknowledge: Callable[[GraphCheckpointAcknowledgmentV1], None] | None,
        current_token: Callable[[str, str], str] | None,
    ) -> None:
        self._validate = validate
        self._acknowledge = acknowledge
        self._current_token = current_token

    @property
    def available(self) -> bool:
        return all(
            value is not None for value in (self._validate, self._acknowledge, self._current_token)
        )

    def validate_task(self, task: GraphMaterializationTaskV1) -> None:
        if self._validate is None or not self._validate(task):
            raise RuntimeError("WAITING_FOR_L3_M04")

    def acknowledge(self, acknowledgment: GraphCheckpointAcknowledgmentV1) -> None:
        if self._acknowledge is None:
            raise RuntimeError("WAITING_FOR_L3_M04")
        self._acknowledge(acknowledgment)

    def current_token(self, organization_id: str, scope_key: str) -> str:
        if self._current_token is None:
            raise RuntimeError("WAITING_FOR_L3_M04")
        return self._current_token(organization_id, scope_key)

    @classmethod
    def from_authority(cls, authority: Any) -> M04MetadataAdapter:
        return cls(
            validate=lambda task: bool(
                authority.validate_references(
                    organization_id=task.organization_id,
                    receipt_id=task.reference_receipt_id,
                    receipt_checksum=task.reference_receipt_checksum,
                    reference_set_root=task.owner_root,
                    reference_ids=(task.artifact_id,),
                )["valid"]
            ),
            acknowledge=lambda acknowledgment: authority.acknowledge_page(
                route_id=acknowledgment.route_id,
                organization_id=acknowledgment.organization_id,
                page_number=1,
                item_root=acknowledgment.graph_root,
            ),
            # M03 reads pin CURRENT to the head manifest checksum (GraphSnapshotSelectorV1).
            current_token=authority.current_manifest_checksum,
        )


__all__ = ["M04MetadataAdapter"]
