"""Reference-only catalog_publish dispatch. Not an OperationType publisher."""

from __future__ import annotations

from typing import Protocol
from uuid import UUID

from data_platform.layer1.application.ports.operation_publisher import DispatchOutcome
from data_platform.layer1.contracts.v7.publication import CatalogPublicationTaskV7


class CatalogPublishPublisher(Protocol):
    def publish(self, message: CatalogPublicationTaskV7) -> DispatchOutcome: ...

    def publish_id(self, publication_id: UUID) -> str:
        return str(publication_id)
