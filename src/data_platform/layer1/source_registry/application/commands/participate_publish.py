"""M01-owned source publication participant."""

from __future__ import annotations

from data_platform.layer1.source_registry.application.ports.publication import (
    SourcePublicationResult,
)
from data_platform.layer1.validation_discovery.contracts.v1 import M03PublicationFactV1


class ParticipateSourcePublication:
    """Validate exact facts while keeping persistence ownership inside M01."""

    def prepare(self, fact: M03PublicationFactV1, transaction: object) -> SourcePublicationResult:
        prepare = getattr(transaction, "prepare_source_publication", None)
        if not callable(prepare):
            raise TypeError("transaction does not support the M01 publication participant")
        revision = int(prepare(fact))
        return SourcePublicationResult(
            fact.source_id,
            fact.config_version_id,
            revision,
            True,
        )
