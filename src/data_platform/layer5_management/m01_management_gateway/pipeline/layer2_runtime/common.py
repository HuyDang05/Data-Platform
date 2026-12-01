"""Constants and decorators shared by the facade views."""

from __future__ import annotations

import logging
from collections.abc import Callable
from functools import wraps
from typing import TYPE_CHECKING, Any, cast

M01_QUEUE = "layer2.processing-workflow.v1"


#: Whole-batch M04 summaries are immutable per (organization, batch, root); keep
#: a small bounded cache so repeated views do not rescan every sealed page.
NORMALIZED_SUMMARY_CACHE_SIZE = 64


CONSUME_MANIFEST_TASK = "layer2.m01.consume_manifest"


#: Modules whose per-run step counts the run projection reports (pipeline diagram, overview).
PROGRESS_MODULES = ("L2-M02", "L2-M03", "L2-M04", "L2-M05", "L2-M06", "L2-M07", "L2-M08")


RUNNING_STEP_STATES = frozenset({"RUNNING"})


QUEUED_STEP_STATES = frozenset({"READY", "DISPATCHED", "RETRY_WAIT"})


FAILED_STEP_STATES = frozenset({"FAILED", "QUARANTINED", "BLOCKED"})


_TERMINAL_STEP_STATES = frozenset(
    {"SUCCEEDED", "FAILED", "SKIPPED", "CANCELLED", "QUARANTINED", "BLOCKED"}
)


_TERMINAL_RUN_STATES = frozenset({"SUCCEEDED", "FAILED", "CANCELLED"})


def _run_timing(store: Any, organization_id: str, run: Any) -> dict[str, Any]:
    """Run timing from M01 row columns: created (start), last update and terminal finish.

    Stores without the read (in-memory twins) report ``None`` rather than a guess.
    """
    read = getattr(store, "run_timestamps", None)
    stamps = read(organization_id, (run.run_id,)) if callable(read) else {}
    return _timing_from_stamp(stamps.get(run.run_id), run)


def _timing_from_stamp(stamp: tuple[Any, Any] | None, run: Any) -> dict[str, Any]:
    created_at, updated_at = stamp or (None, None)
    finished_at = updated_at if updated_at and run.state in _TERMINAL_RUN_STATES else None
    return {
        "started_at": created_at.isoformat() if created_at else None,
        "updated_at": updated_at.isoformat() if updated_at else None,
        "finished_at": finished_at.isoformat() if finished_at else None,
        "duration_seconds": (
            round((finished_at - created_at).total_seconds(), 3)
            if finished_at and created_at
            else None
        ),
    }


def _invalidates_run_projection[**P, R](method: Callable[P, R]) -> Callable[P, R]:
    """Drop the cached run projection after a command that changes runs, steps or lineages."""

    @wraps(method)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        facade = cast("Layer2ManagementFacade", args[0])
        try:
            return method(*args, **kwargs)
        finally:
            facade.invalidate_reads()

    return wrapper


if TYPE_CHECKING:
    from .facade import Layer2ManagementFacade

_LOG = logging.getLogger(__name__)


#: Heavy per-organization read views polled by several screens at once.  Their results are
#: shared through ``_reads`` (fresh for the TTL, then served while a background refresh runs).
_SHARED_READS = (
    "overview",
    "entity_resolution_readiness",
    "entity_resolution_progress",
    "semantic_enrichment_readiness",
    "semantic_enrichment_progress",
    "semantic_enrichment_summary",
    "chunking_embedding_readiness",
    "chunking_embedding_progress",
    "chunking_embedding_summary",
    "quality_review_readiness",
)


def _share_reads[C: type](cls: C) -> C:
    for name in _SHARED_READS:
        original = getattr(cls, name)

        def shared(original: Callable[..., Any], name: str) -> Callable[..., Any]:
            @wraps(original)
            def method(self: Any, organization_id: str) -> Any:
                return self._reads.get_or_compute(
                    (name, organization_id), lambda: original(self, organization_id)
                )

            return method

        setattr(cls, name, shared(original, name))
    return cls
