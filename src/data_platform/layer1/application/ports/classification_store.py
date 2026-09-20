"""Persistence boundary for classification runs and proposal artifacts."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Protocol
from uuid import UUID

from data_platform.layer1.domain.classification import ClassificationRun
from data_platform.layer1.domain.metadata import DataAsset, MetadataVersion


class ClassificationStore(Protocol):
    def load_asset(self, tenant_id: str, asset_id: UUID) -> DataAsset | None: ...

    def load_asset_version(
        self, tenant_id: str, asset_id: UUID, version_number: int
    ) -> MetadataVersion | None: ...

    def load_classification_run(
        self, tenant_id: str, run_id: UUID
    ) -> ClassificationRun | None: ...

    def persist_classification_run(self, run: ClassificationRun) -> None: ...

    def persist_rule_signals(
        self,
        tenant_id: str,
        run_id: UUID,
        signals: Sequence[Mapping[str, object]],
    ) -> None: ...

    def persist_semantic_claims(
        self,
        tenant_id: str,
        run_id: UUID,
        claims: Sequence[Mapping[str, object]],
    ) -> None: ...
