"""Ports of the thesis M08 quality workflow (inputs and owner effects)."""

from collections.abc import Callable
from typing import Any, Protocol

from data_platform.layer2_processing.m08_quality_review.public.v1.review import (
    AppliedReviewReceiptV1,
    ReviewOutcomeV1,
)
from data_platform.layer2_processing.m08_quality_review.public.v1.run_quality import (
    QualityRunCommandV1,
    RunQualityInputV1,
)

#: ``progress(phase, done, total)`` - where a long read is (best effort, for operators).
ProgressCallback = Callable[[str, int | None, int | None], None]


class RunInputReaderPort(Protocol):
    """Reads the exact producer outputs of one run through their public readers."""

    def __call__(
        self,
        command: QualityRunCommandV1,
        *,
        heartbeat: Callable[[], None] | None = None,
        progress: ProgressCallback | None = None,
    ) -> RunQualityInputV1: ...


class OwnerReviewApplierPort(Protocol):
    """Owner-side application of an M08 outcome (M06 for the thesis workflow)."""

    def apply(self, outcome: ReviewOutcomeV1, *, expected_root: str) -> AppliedReviewReceiptV1: ...

    def query(self, organization_id: str, outcome_id: str) -> AppliedReviewReceiptV1 | None: ...


class ThesisUnitOfWork(Protocol):
    quality_review: Any
    publication: Any
    messaging: Any
    records: Any

    def __enter__(self) -> "ThesisUnitOfWork": ...

    def __exit__(self, *args: object) -> None: ...

    def commit(self) -> None: ...

    def db_now(self) -> Any: ...


ThesisUnitOfWorkFactory = Callable[[], ThesisUnitOfWork]

__all__ = [
    "OwnerReviewApplierPort",
    "ProgressCallback",
    "RunInputReaderPort",
    "ThesisUnitOfWork",
    "ThesisUnitOfWorkFactory",
]
