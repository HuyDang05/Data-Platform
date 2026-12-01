"""The management facade used by the gateway routes."""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from typing import Any

from data_platform.layer5_management.m01_management_gateway.pipeline.chunking_view import (
    ChunkingEmbeddingViews,
)
from data_platform.layer5_management.m01_management_gateway.pipeline.quality_view import (
    QualityReviewViews,
)

from .common import _LOG, _SHARED_READS
from .runs import RunViews


class Layer2ManagementFacade(RunViews, ChunkingEmbeddingViews, QualityReviewViews):
    """The management facade used by the gateway routes."""

    def prewarm(self, organization_ids: Sequence[str]) -> None:
        """Fill the caches of the heavy views once, off the request path (API start-up).

        Every step is best effort: a missing optional module simply has nothing to warm.
        """
        for organization_id in organization_ids:
            steps: list[tuple[str, Callable[..., Any], tuple[Any, ...]]] = [
                ("runs", self.runs, (organization_id,)),
                *((name, getattr(self, name), (organization_id,)) for name in _SHARED_READS),
                ("m06-head-index", self._semantic_head_index, (organization_id,)),
                ("m05-batches", self._prewarm_m05_batches, (organization_id,)),
            ]
            for name, step, args in steps:
                started = time.monotonic()
                try:
                    step(*args)
                except Exception as error:  # warming must never fail start-up
                    _LOG.info("prewarm %s skipped: %s", name, type(error).__name__)
                else:
                    _LOG.info("prewarm %s %.1fs", name, time.monotonic() - started)
