"""Resume from the last committed M02 checkpoint."""

from data_platform.layer2_processing.m02_ingestion.application.commands.ingest_next_batch import (
    IngestNextBatch,
)
from data_platform.layer2_processing.m02_ingestion.application.models import (
    IngestionResult,
)


class RecoverIngestion:
    def __init__(self, ingest: IngestNextBatch) -> None:
        self._ingest = ingest

    def __call__(self, organization_id: str, session_id: object) -> IngestionResult:
        return self._ingest(organization_id, session_id)


__all__ = ["RecoverIngestion"]
