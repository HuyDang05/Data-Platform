"""L3-M04 Celery tasks. Each task delegates to a transactional use case (no shared session).

Flow: manifest sync (L2-M08 cursor) → intake → materialize (coordinator, re-kicks itself while
it owes work) → outbox relay → store workers → route-result. Kicks are best-effort; the periodic
schedule (``layer3_beat_schedule``) recovers anything a lost kick leaves behind.
"""

import logging
import os
import socket
from collections.abc import Callable, Mapping
from typing import Any, cast

from celery import Celery

from ..composition import MetadataLineageComposition
from ..public.v1.intake import ManifestIntakeRequestV1
from ..public.v1.lifecycle import ManifestLifecycleCommandV1, ManifestSyncCommandV1
from ..public.v1.resync import ResyncCommandV1
from ..public.v1.route import RouteResultV1

INTAKE_TASK = "layer3.m04.manifest-intake.v1"
RECONCILE_TASK = "layer3.m04.reconcile.v1"
MATERIALIZE_TASK = "layer3.m04.materialize.v1"
LIFECYCLE_TASK = "layer3.m04.lifecycle.v1"
OUTBOX_TASK = "layer3.m04.outbox.v1"
RESYNC_TASK = "layer3.m04.resync.v1"
ROUTE_RESULT_TASK = "layer3.m04.route-result.v1"
ROUTE_RESULTS_TASK = "layer3.m04.route-results.v1"
SYNC_TASK = "layer3.m04.manifest-sync.v1"
RESYNC_PROCESS_TASK = "layer3.m04.resync-process.v1"
PUBLISH_HEADS_TASK = "layer3.m04.publish-heads.v1"
RESOLVE_SOURCES_TASK = "layer3.m04.resolve-sources.v1"
M04_QUEUE = "layer3.m04.v1"
LOGGER = logging.getLogger("data_platform.layer3_storage.m04_metadata_lineage.workers")

_BASE_OPTIONS: dict[str, Any] = {
    # Bound to the app it is registered on (no cross-app "shared" task with a stale closure).
    "shared": False,
    "queue": M04_QUEUE,
    "acks_late": True,
    "ignore_result": True,
    "autoretry_for": (Exception,),
    "retry_backoff": True,
    "retry_kwargs": {"max_retries": 5},
    "soft_time_limit": 30,
    "time_limit": 45,
}
#: Intake inserts every manifest entry in one transaction (tens of thousands for Mongo runs).
_INTAKE_OPTIONS: dict[str, Any] = {**_BASE_OPTIONS, "soft_time_limit": 120, "time_limit": 150}


def worker_owner() -> str:
    return f"m04-{socket.gethostname()}-{os.getpid()}"[:256]


def register_metadata_lineage_tasks(
    celery: Celery,
    composition: MetadataLineageComposition,
    *,
    reconcile: Callable[[Mapping[str, object]], object] | None = None,
    materialize: Callable[[Mapping[str, object]], object] | None = None,
    lifecycle: Callable[[Mapping[str, object]], object] | None = None,
    publish_outbox: Callable[[], object] | None = None,
    owner: Callable[[], str] = worker_owner,
    organization_ids: tuple[str, ...] = (),
) -> None:
    """``organization_ids`` are the tenants whose L2-M08 manifests the sync task reconciles."""
    if (
        composition.status != "AVAILABLE"
        or composition.register_manifest is None
        or composition.resync_manifest is None
        or composition.coordinate is None
        or composition.record_route_result is None
        or composition.reconcile is None
        or composition.publish_outbox is None
    ):
        raise ValueError("available L3-M04 composition is required")
    register_manifest = composition.register_manifest
    resync_manifest = composition.resync_manifest
    coordinate = composition.coordinate
    record_route_result = composition.record_route_result
    record_route_results = composition.record_route_results
    reconcile_jobs = composition.reconcile
    outbox = composition.publish_outbox
    apply_lifecycle = composition.apply_lifecycle
    sync_manifests = composition.sync_manifests
    process_resyncs = composition.process_resyncs
    publish_heads = composition.publish_heads

    def kick(task_name: str) -> None:
        try:
            celery.send_task(task_name, queue=M04_QUEUE, ignore_result=True)
        except Exception:
            LOGGER.warning("m04_kick_failed task=%s", task_name)

    @celery.task(name=INTAKE_TASK, **_INTAKE_OPTIONS)  # type: ignore[untyped-decorator]
    def intake(raw: Mapping[str, object]) -> dict[str, object]:
        request = ManifestIntakeRequestV1.model_validate(raw)
        result = register_manifest.execute(request)
        if result.status in {"REGISTERED", "UNCHANGED"}:
            kick(MATERIALIZE_TASK)
        return dict(result.model_dump(mode="json"))

    @celery.task(name=MATERIALIZE_TASK, **_BASE_OPTIONS)  # type: ignore[untyped-decorator]
    def materialize_task(raw: Mapping[str, object] | None = None) -> object:
        if materialize is not None:
            return materialize(raw or {})
        summary = coordinate.execute(owner())
        if summary.queued_routes and outbox.configured:
            kick(OUTBOX_TASK)
        if summary.more_work or summary.status == "PROGRESSED":
            # More batches of this job, or another job may be waiting behind it.
            kick(MATERIALIZE_TASK)
        return summary.as_dict()

    @celery.task(name=OUTBOX_TASK, **_BASE_OPTIONS)  # type: ignore[untyped-decorator]
    def outbox_task() -> object:
        if publish_outbox is not None:
            return publish_outbox()
        result = outbox.execute()
        if result.get("more_work"):
            kick(OUTBOX_TASK)
        return result

    @celery.task(name=ROUTE_RESULT_TASK, **_BASE_OPTIONS)  # type: ignore[untyped-decorator]
    def route_result_task(raw: Mapping[str, object]) -> dict[str, object]:
        ack = record_route_result.execute(RouteResultV1.model_validate(raw))
        if ack.job_phase == "DISPATCHING":
            kick(MATERIALIZE_TASK)  # held routes (e.g. embeddings after chunks) were released
        elif ack.job_phase == "DONE" and ack.status == "ACCEPTED":
            kick(PUBLISH_HEADS_TASK)  # a completed receipt may advance the scope head
        return dict(ack.model_dump(mode="json"))

    if record_route_results is not None:
        bulk = record_route_results

        @celery.task(name=ROUTE_RESULTS_TASK, **_BASE_OPTIONS)  # type: ignore[untyped-decorator]
        def route_results_task(raw: list[Mapping[str, object]]) -> dict[str, object]:
            outcome = bulk.execute([RouteResultV1.model_validate(item) for item in raw])
            phases = set(cast(dict[str, str], outcome["phases"]).values())
            if "DISPATCHING" in phases:
                kick(MATERIALIZE_TASK)
            if "DONE" in phases:
                kick(PUBLISH_HEADS_TASK)
            return outcome

    @celery.task(name=RECONCILE_TASK, **_BASE_OPTIONS)  # type: ignore[untyped-decorator]
    def reconcile_task(raw: Mapping[str, object] | None = None) -> object:
        if reconcile is not None:
            return reconcile(raw or {})
        result = reconcile_jobs.execute(raw)
        if result.get("timed_out_routes") or result.get("closed_jobs"):
            kick(MATERIALIZE_TASK)
        return result

    @celery.task(name=LIFECYCLE_TASK, **_BASE_OPTIONS)  # type: ignore[untyped-decorator]
    def lifecycle_task(raw: Mapping[str, object]) -> object:
        if lifecycle is not None:
            return lifecycle(raw)
        if apply_lifecycle is None:
            raise RuntimeError("L3_M04_LIFECYCLE_HANDLER_NOT_CONFIGURED")
        result = apply_lifecycle.execute(ManifestLifecycleCommandV1.model_validate(raw))
        if result.status == "APPLIED":
            kick(PUBLISH_HEADS_TASK)  # a revoked head must be revoked in the stores
        return dict(result.model_dump(mode="json"))

    @celery.task(name=RESYNC_TASK, **_BASE_OPTIONS)  # type: ignore[untyped-decorator]
    def resync_task(raw: Mapping[str, object]) -> dict[str, object]:
        command = ResyncCommandV1.model_validate(raw)
        result = resync_manifest.execute(command)
        kick(RESYNC_PROCESS_TASK)
        return dict(result.model_dump(mode="json"))

    @celery.task(name=RESYNC_PROCESS_TASK, **_BASE_OPTIONS)  # type: ignore[untyped-decorator]
    def resync_process_task(raw: Mapping[str, object] | None = None) -> object:
        if process_resyncs is None:
            raise RuntimeError("L3_M04_RESYNC_PROCESSOR_NOT_CONFIGURED")
        counts = process_resyncs.execute()
        if counts.get("repaired"):
            kick(MATERIALIZE_TASK)
        return counts

    @celery.task(name=PUBLISH_HEADS_TASK, **_BASE_OPTIONS)  # type: ignore[untyped-decorator]
    def publish_heads_task(raw: Mapping[str, object] | None = None) -> object:
        if publish_heads is None:
            raise RuntimeError("L3_M04_HEAD_PUBLISHER_NOT_CONFIGURED")
        return publish_heads.execute()

    resolve_sources = composition.resolve_sources
    if resolve_sources is not None:

        @celery.task(name=RESOLVE_SOURCES_TASK, **_BASE_OPTIONS)  # type: ignore[untyped-decorator]
        def resolve_sources_task(raw: Mapping[str, object] | None = None) -> object:
            return resolve_sources.execute()

    @celery.task(name=SYNC_TASK, **_BASE_OPTIONS)  # type: ignore[untyped-decorator]
    def sync_task(raw: Mapping[str, object] | None = None) -> object:
        if sync_manifests is None:
            return {"status": "NO_MANIFEST_FEED"}
        command = ManifestSyncCommandV1.model_validate(raw or {})
        summary = sync_manifests.execute(organization_ids, full=command.full)
        if summary.registered or summary.lifecycle_applied:
            kick(MATERIALIZE_TASK)
        if summary.lifecycle_applied:
            kick(PUBLISH_HEADS_TASK)
        if summary.more_work:  # deadline reached: continue from the durable cursor
            kick(SYNC_TASK)
        return summary.as_dict()


def layer3_beat_schedule(
    *,
    sync_seconds: float = 60.0,
    full_sync_seconds: float = 3600.0,
    reconcile_seconds: float = 60.0,
    outbox_seconds: float = 30.0,
    resolve_sources_seconds: float | None = None,
) -> dict[str, dict[str, Any]]:
    """Periodic M04 recovery: manifest sync, full rescan, reconcile, outbox relay, resyncs."""

    def entry(task: str, every: float, kwargs: dict[str, object] | None = None) -> dict[str, Any]:
        options = {"queue": M04_QUEUE, "expires": max(1.0, every * 2)}
        value: dict[str, Any] = {"task": task, "schedule": every, "options": options}
        if kwargs:
            value["kwargs"] = kwargs
        return value

    schedule = {
        "layer3-m04-manifest-sync": entry(SYNC_TASK, sync_seconds),
        "layer3-m04-manifest-full-sync": entry(
            SYNC_TASK, full_sync_seconds, {"raw": {"full": True}}
        ),
        "layer3-m04-reconcile": entry(RECONCILE_TASK, reconcile_seconds),
        "layer3-m04-outbox": entry(OUTBOX_TASK, outbox_seconds),
        "layer3-m04-materialize": entry(MATERIALIZE_TASK, reconcile_seconds),
        "layer3-m04-resync-process": entry(RESYNC_PROCESS_TASK, reconcile_seconds),
        "layer3-m04-publish-heads": entry(PUBLISH_HEADS_TASK, reconcile_seconds),
    }
    if resolve_sources_seconds is not None:  # only where the task is registered (Layer 1 wired)
        schedule["layer3-m04-resolve-sources"] = entry(
            RESOLVE_SOURCES_TASK, resolve_sources_seconds
        )
    return schedule


__all__ = [
    "INTAKE_TASK",
    "LIFECYCLE_TASK",
    "M04_QUEUE",
    "MATERIALIZE_TASK",
    "OUTBOX_TASK",
    "PUBLISH_HEADS_TASK",
    "RECONCILE_TASK",
    "RESOLVE_SOURCES_TASK",
    "RESYNC_PROCESS_TASK",
    "RESYNC_TASK",
    "ROUTE_RESULTS_TASK",
    "ROUTE_RESULT_TASK",
    "SYNC_TASK",
    "layer3_beat_schedule",
    "register_metadata_lineage_tasks",
    "worker_owner",
]
