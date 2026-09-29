"""Structured-processing counters and correlation-safe log extras. No PII or SQL values."""

from __future__ import annotations

import logging
from dataclasses import asdict, dataclass
from uuid import UUID

LOGGER = logging.getLogger("data_platform.layer2.structured")


@dataclass(slots=True)
class StructuredProcessingMetrics:
    batches_committed: int = 0
    records_extracted: int = 0
    records_accepted: int = 0
    records_warned: int = 0
    records_quarantined: int = 0
    quality_pass: int = 0
    quality_fail: int = 0

    def as_dict(self) -> dict[str, int]:
        return {str(key): int(value) for key, value in asdict(self).items()}

    def record_quality(
        self, *, disposition: str, accepted: int, warned: int, quarantined: int
    ) -> None:
        self.records_accepted = accepted
        self.records_warned = warned
        self.records_quarantined = quarantined
        if disposition == "FAIL":
            self.quality_fail += 1
        else:
            self.quality_pass += 1

    def log_complete(
        self,
        *,
        tenant_id: str,
        run_id: UUID,
        correlation_id: UUID,
        status: str,
        dataset_disposition: str | None,
    ) -> None:
        LOGGER.info(
            "layer2.structured.complete correlation_id=%s run_id=%s status=%s disposition=%s",
            correlation_id,
            run_id,
            status,
            dataset_disposition,
            extra={
                "correlation_id": str(correlation_id),
                "run_id": str(run_id),
                "tenant_id": tenant_id,
                "status": status,
                "dataset_disposition": dataset_disposition,
                **self.as_dict(),
            },
        )
