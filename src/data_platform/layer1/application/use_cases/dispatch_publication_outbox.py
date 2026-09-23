"""In-process publication outbox dispatcher. No Kafka; no catalog recreate."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from uuid import UUID

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.application.ports.publication_outbox import PublicationOutboxSink
from data_platform.layer1.contracts.errors import Layer1V7ErrorCode, PublicationContractError
from data_platform.layer1.domain.publication_outbox import PublicationOutboxEvent
from data_platform.layer1.domain.publication_states import OutboxState, PublicationStatus


@dataclass(frozen=True, slots=True)
class DispatchPublicationOutboxResult:
    sent: tuple[PublicationOutboxEvent, ...]
    failed: tuple[PublicationOutboxEvent, ...]


class InProcessPublicationOutboxSink:
    def __init__(self) -> None:
        self.delivered: list[dict[str, object]] = []

    def deliver(self, event_type: str, payload: Mapping[str, object]) -> None:
        self.delivered.append({"event_type": event_type, "payload": dict(payload)})


class DispatchPublicationOutbox:
    def __init__(
        self,
        repository: CatalogRepository,
        sink: PublicationOutboxSink,
    ) -> None:
        self._repository = repository
        self._sink = sink

    def execute(self, tenant_id: str, publication_id: UUID) -> DispatchPublicationOutboxResult:
        sent: list[PublicationOutboxEvent] = []
        failed: list[PublicationOutboxEvent] = []
        with self._repository.transaction() as unit:
            publication = unit.get_publication(tenant_id, publication_id)
            if publication is None:
                raise PublicationContractError(
                    Layer1V7ErrorCode.ASSET_VERSION_NOT_FOUND,
                    "Publication was not found",
                )
            if publication.status is not PublicationStatus.SUCCEEDED:
                return DispatchPublicationOutboxResult((), ())
            pending = unit.list_publication_outbox(
                tenant_id,
                publication_id,
                states=(OutboxState.PENDING, OutboxState.FAILED),
            )
            for event in pending:
                claimed = unit.claim_publication_outbox(event.event_id)
                try:
                    self._sink.deliver(claimed.event_type, dict(claimed.payload))
                except Exception:
                    marked = unit.mark_publication_outbox_failed(claimed.event_id)
                    failed.append(marked)
                    continue
                marked = unit.mark_publication_outbox_sent(claimed.event_id)
                sent.append(marked)
        return DispatchPublicationOutboxResult(tuple(sent), tuple(failed))
