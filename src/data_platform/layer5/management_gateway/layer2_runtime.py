"""Layer 5 facade over public M01 contracts and immutable Layer 2 references."""

from __future__ import annotations

import logging
import threading
import time
from collections import Counter, defaultdict
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager, suppress
from datetime import UTC, datetime
from functools import wraps
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast
from uuid import UUID, uuid4

from celery import Celery

from data_platform.layer2.cleaning_normalization.domain.errors import NormalizationError
from data_platform.layer2.cleaning_normalization.public.v1 import (
    MappingPolicyV1,
    NormalizationBatchPageV1,
    NormalizationBatchReadRequestV1,
    NormalizationBatchReferenceV1,
    NormalizationBatchResolveRequestV1,
    NormalizationPolicyV1,
)
from data_platform.layer2.contracts.v1 import ImmutableArtifactReferenceV1
from data_platform.layer2.entity_resolution.public.v1 import (
    DecideEntityReviewRequestV1,
    EntityResolutionBatchReadRequestV1,
    EntityResolutionPolicyV1,
    EntityReviewAction,
    EntitySchemaAssignmentV1,
    GoldFixtureVersionV1,
    ResolutionPolicyRecordV1,
    ResolutionPolicyState,
    SegmentPromotionV1,
)
from data_platform.layer2.processing_workflow.composition import ProcessingWorkflowComposition
from data_platform.layer2.processing_workflow.domain.errors import WorkflowError
from data_platform.layer2.processing_workflow.public.v1 import (
    CorrelationV1,
    WorkflowControlCommandV1,
)
from data_platform.layer2.publication.composition import PublicationRuntime

from . import semantic_profiles
from .application import GatewayService, GatewayUnavailable
from .chunking_view import ChunkingEmbeddingViews
from .derived_cache import DerivedCache
from .entity_explorer import EntityExplorer, ExplorerAsset, ExplorerSources
from .layer2_capabilities import REASON_MESSAGES_VI
from .normalized_output_preview import (
    BatchSummary,
    decode_preview_cursor,
    encode_preview_cursor,
    project_output,
)
from .quality_view import QualityReviewViews
from .read_cache import SingleFlightTtlCache
from .run_read_cache import BoundedMap, RunReadCache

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


@_share_reads
class Layer2ManagementFacade(ChunkingEmbeddingViews, QualityReviewViews):
    """Safe management projection; document/record bodies never cross this boundary."""

    def __init__(
        self,
        workflow: ProcessingWorkflowComposition,
        celery: Celery,
        layer1_gateway: GatewayService,
        *,
        runtime_status: dict[str, str] | None = None,
        runtime_readiness: dict[str, Any] | None = None,
        dispatch_run: Callable[[str, UUID], None] | None = None,
        normalization_resolver: Callable[[NormalizationBatchResolveRequestV1], Any] | None = None,
        normalized_page_reader: (
            Callable[[NormalizationBatchReadRequestV1], NormalizationBatchPageV1] | None
        ) = None,
        upstream_source: Any | None = None,
        entity_batch_reader: Callable[[EntityResolutionBatchReadRequestV1], Any] | None = None,
        policy_registry: Any | None = None,
        resolution_policy_registry: Any | None = None,
        resolution_runtime: Any | None = None,
        publication_runtime: PublicationRuntime | None = None,
        environment_profile: str = "development",
        m07_reader: Any | None = None,
        semantic_runtime: Any | None = None,
        semantic_registry: Any | None = None,
        semantic_model: dict[str, Any] | None = None,
        explorer_cache_root: Path | None = None,
        chunking_runtime: Any | None = None,
        quality_runtime: Any | None = None,
        runs_cache_ttl_seconds: float = 0.0,
        source_cache_ttl_seconds: float = 0.0,
        read_stale_seconds: float = 0.0,
        derived_cache_root: Path | None = None,
    ) -> None:
        self._workflow = workflow
        # Concurrent screens derive overview/readiness/runs from the same ~8 MB run projection;
        # 0 (default) disables sharing, the composition root enables a few seconds.
        # Immutable snapshots and revision-checked steps for read projections (never commands).
        self._run_cache = RunReadCache()
        # Source display names/assets are looked up by every run view; share them briefly.
        self._source_cache: SingleFlightTtlCache[dict[str, Any]] = SingleFlightTtlCache(
            source_cache_ttl_seconds
        )
        # M06/M07/M08 readiness and progress all start from the same per-run step states.
        self._m06_cache: SingleFlightTtlCache[list[dict[str, Any]]] = SingleFlightTtlCache(
            runs_cache_ttl_seconds,
            stale_seconds=read_stale_seconds,
            copier=lambda entries: [dict(entry) for entry in entries],
        )
        # Whole read views (see ``_SHARED_READS``): screens poll them every few seconds.
        self._reads: SingleFlightTtlCache[Any] = SingleFlightTtlCache(
            runs_cache_ttl_seconds, stale_seconds=read_stale_seconds
        )
        # Summaries of immutable objects survive API restarts (local disk, metadata only).
        self._derived = DerivedCache(derived_cache_root)
        # Sealed M04 batch references never change.
        self._normalization_references = BoundedMap(8192)
        self._semantic_heads_lock = threading.Lock()
        self._semantic_index_lock = threading.Lock()
        # Index columns derived from immutable artifact bodies, for heads written without them.
        self._semantic_head_columns: dict[str, tuple[Any, Any, str]] = {}
        self._runs_cache: SingleFlightTtlCache[tuple[list[dict[str, Any]], str | None]] = (
            SingleFlightTtlCache(runs_cache_ttl_seconds, stale_seconds=read_stale_seconds)
        )
        self._celery = celery
        self._layer1 = layer1_gateway
        self._runtime_status = runtime_status or {
            "L2-M01": "AVAILABLE",
            "L2-M02": "NOT_CONFIGURED",
            "L2-M03": "NOT_CONFIGURED",
            "L2-M04": "NOT_CONFIGURED",
            "L2-M05": "NOT_CONFIGURED",
            "L2-M06": "NOT_CONFIGURED",
            "L2-M07": "NOT_CONFIGURED",
            "L2-M08": "NOT_CONFIGURED",
        }
        self._runtime_readiness = runtime_readiness or {}
        self._dispatch_run = dispatch_run
        self._normalization_resolver = normalization_resolver
        self._normalized_page_reader = normalized_page_reader
        self._upstream_source = upstream_source
        self._normalized_summaries: dict[tuple[str, str, str], dict[str, Any]] = {}
        self._entity_batch_reader = entity_batch_reader
        self._policy_registry = policy_registry
        self._resolution_policy_registry = resolution_policy_registry
        self._resolution_runtime = resolution_runtime
        self._m05_workloads: dict[str, int] = {}
        self._explorer = (
            EntityExplorer(
                resolution_runtime, self._explorer_sources, cache_root=explorer_cache_root
            )
            if resolution_runtime is not None
            else None
        )
        self._semantic_runtime = semantic_runtime
        self._semantic_registry = semantic_registry
        self._semantic_model = dict(semantic_model or {"status": "DISABLED", "mode": "RULE_ONLY"})
        self._semantic_heads: dict[str, tuple[int, list[dict[str, Any]]]] = {}
        self._m05_asset_names: dict[str, dict[str, dict[str, str]]] = {}
        self._semantic_index: dict[str, semantic_profiles.HeadIndex] = {}
        self._semantic_files: dict[str, tuple[tuple[str, ...], dict[str, str], dict[str, str]]] = {}
        self._m05_observations: dict[str, tuple[datetime, int, int]] = {}
        self._publication = publication_runtime
        self._environment_profile = environment_profile
        self._m07_reader = m07_reader
        self._chunking = chunking_runtime
        self._quality = quality_runtime

    def m07_chunk_metadata(self, request: Any) -> dict[str, Any]:
        if self._m07_reader is None:
            raise GatewayUnavailable("L2_M07_RUNTIME_UNAVAILABLE", "M07 reader unavailable", 503)
        chunk = self._m07_reader.read_chunk(request)
        data = cast(dict[str, Any], chunk.model_dump(mode="json", exclude={"text"}))
        data.pop("vector", None)
        return data

    def m07_citation_metadata(self, request: Any) -> dict[str, Any]:
        if self._m07_reader is None:
            raise GatewayUnavailable("L2_M07_RUNTIME_UNAVAILABLE", "M07 reader unavailable", 503)
        return cast(
            dict[str, Any], self._m07_reader.resolve_citation(request).model_dump(mode="json")
        )

    def m07_embedding_status(self, request: Any) -> dict[str, Any]:
        if self._m07_reader is None:
            raise GatewayUnavailable("L2_M07_RUNTIME_UNAVAILABLE", "M07 reader unavailable", 503)
        descriptor = self._m07_reader.read_embedding_descriptor(request)
        return cast(
            dict[str, Any],
            descriptor.model_dump(
                mode="json", exclude={"vector_ref", "row_checksum", "vector_checksum"}
            ),
        )

    def capability_snapshot(self) -> dict[str, dict[str, Any]]:
        """Expose code/configuration/worker readiness without private owner state."""
        modules = {f"L2-M{number:02d}" for number in range(1, 9)}
        result: dict[str, dict[str, Any]] = {}
        for module in sorted(modules):
            state = self._runtime_status.get(module, "NOT_REGISTERED")
            readiness = self._runtime_readiness.get(module)
            configured = bool(getattr(readiness, "ready", state in {"AVAILABLE", "READY"}))
            result[module] = {
                "implemented": True,
                "enabled": state != "DISABLED",
                "configured": configured,
                "worker_ready": state in {"AVAILABLE", "READY"},
                "state": state,
                "blocking_reason": getattr(readiness, "reason", None),
                "required_action": getattr(readiness, "action", None),
            }
        return result

    def platform_health(self, organization_id: str) -> dict[str, Any]:
        if self._publication is None:
            raise GatewayUnavailable(
                "L2_PUBLICATION_RUNTIME_UNAVAILABLE", "publication runtime unavailable"
            )
        snapshot = self._publication.operations.snapshot(organization_id, self._environment_profile)
        snapshot["latest_backup"] = self._publication.catalog.latest_backup(organization_id)
        snapshot["module_runtime_status"] = dict(self._runtime_status)
        snapshot["module_runtime_readiness"] = {
            module: {
                "state": readiness.state,
                "reason": readiness.reason,
                "action": readiness.action,
            }
            for module, readiness in self._runtime_readiness.items()
        }
        return snapshot

    def publication_artifacts(
        self, organization_id: str, *, limit: int = 100
    ) -> list[dict[str, Any]]:
        if self._publication is None:
            raise GatewayUnavailable(
                "L2_PUBLICATION_RUNTIME_UNAVAILABLE", "publication runtime unavailable"
            )
        return [
            item.model_dump(mode="json")
            for item in self._publication.catalog.list(organization_id, limit=min(limit, 200))
        ]

    def reconcile_publication(
        self,
        organization_id: str,
        *,
        dry_run: bool,
        limit: int = 200,
        actor_id: str = "system",
        idempotency_key: str = "dry-run",
    ) -> list[dict[str, Any]]:
        if self._publication is None:
            raise GatewayUnavailable(
                "L2_PUBLICATION_RUNTIME_UNAVAILABLE", "publication runtime unavailable"
            )
        result = list(
            self._publication.operations.reconcile(
                organization_id, dry_run=dry_run, limit=max(1, min(limit, 200))
            )
        )
        if not dry_run:
            self._publication.catalog.record_operation(
                organization_id,
                idempotency_key,
                actor_id,
                "RECONCILIATION_RECORD",
                {"anomaly_count": len(result)},
            )
        return result

    def create_publication_backup(
        self, organization_id: str, *, actor_id: str, idempotency_key: str
    ) -> dict[str, Any]:
        if self._publication is None:
            raise GatewayUnavailable(
                "L2_PUBLICATION_RUNTIME_UNAVAILABLE", "publication runtime unavailable"
            )
        result = self._publication.backups.create_manifest(organization_id)
        self._publication.catalog.record_operation(
            organization_id, idempotency_key, actor_id, "BACKUP_MANIFEST_CREATE", result
        )
        return result

    def run_restore_drill(
        self,
        organization_id: str,
        backup_id: str,
        *,
        actor_id: str,
        idempotency_key: str,
    ) -> dict[str, Any]:
        if self._publication is None:
            raise GatewayUnavailable(
                "L2_PUBLICATION_RUNTIME_UNAVAILABLE", "publication runtime unavailable"
            )
        try:
            result = self._publication.backups.restore_drill(organization_id, backup_id)
            self._publication.catalog.record_operation(
                organization_id, idempotency_key, actor_id, "RESTORE_DRILL", result
            )
            return result
        except ValueError as error:
            raise GatewayUnavailable("L2_RESTORE_DRILL_FAILED", str(error), 422) from error

    @staticmethod
    def _safe_projection(value: Any) -> dict[str, Any]:
        if isinstance(value, dict):
            return value
        if hasattr(value, "model_dump"):
            return cast(dict[str, Any], value.model_dump(mode="json"))
        raise GatewayUnavailable(
            "L2_M05_PROJECTION_INVALID", "entity-resolution projection is invalid", 500
        )

    def resolution_policies(self, organization_id: str) -> list[dict[str, Any]]:
        if self._resolution_policy_registry is None:
            raise GatewayUnavailable(
                "L2_M05_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        return cast(
            list[dict[str, Any]], self._resolution_policy_registry.list_policies(organization_id)
        )

    def create_resolution_policy(
        self, organization_id: str, payload: dict[str, Any], actor_id: str
    ) -> str:
        if self._resolution_policy_registry is None:
            raise GatewayUnavailable(
                "L2_M05_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        try:
            policy = EntityResolutionPolicyV1.model_validate(payload.get("policy", {}))
            record_payload = {
                **dict(payload.get("record", {})),
                "policy_id": policy.policy_id,
                "policy_version": policy.policy_version,
                "policy_checksum": policy.policy_checksum,
                "created_by": actor_id,
            }
            record = ResolutionPolicyRecordV1.model_validate(record_payload)
            if record.state != ResolutionPolicyState.DRAFT:
                raise ValueError("new policy versions must begin in DRAFT")
            self._resolution_policy_registry.register_policy(organization_id, record, policy)
        except ValueError as error:
            raise GatewayUnavailable("L2_M05_POLICY_INVALID", str(error), 422) from error
        return record.identity

    def resolution_policy_versions(
        self, organization_id: str, policy_id: str
    ) -> list[dict[str, Any]]:
        return [
            item
            for item in self.resolution_policies(organization_id)
            if item.get("policy_id") == policy_id
        ]

    def activate_resolution_policy(
        self, organization_id: str, policy_id: str, policy_version: str
    ) -> str:
        if self._resolution_policy_registry is None:
            raise GatewayUnavailable(
                "L2_M05_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        try:
            record = self._resolution_policy_registry.activate_policy(
                organization_id, policy_id, policy_version
            )
        except ValueError as error:
            raise GatewayUnavailable(
                "L2_M05_POLICY_ACTIVATION_REJECTED", str(error), 422
            ) from error
        return str(record.identity)

    def resolution_assignments(self, organization_id: str) -> list[dict[str, Any]]:
        if self._resolution_policy_registry is None:
            raise GatewayUnavailable(
                "L2_M05_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        return cast(
            list[dict[str, Any]], self._resolution_policy_registry.list_assignments(organization_id)
        )

    def create_resolution_assignment(self, organization_id: str, payload: dict[str, Any]) -> str:
        if self._resolution_policy_registry is None:
            raise GatewayUnavailable(
                "L2_M05_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        try:
            assignment = EntitySchemaAssignmentV1.model_validate(payload)
            self._resolution_policy_registry.register_schema_assignment(organization_id, assignment)
        except ValueError as error:
            raise GatewayUnavailable("L2_M05_ASSIGNMENT_INVALID", str(error), 422) from error
        return assignment.assignment_id

    def resolution_promotions(self, organization_id: str) -> list[dict[str, Any]]:
        if self._resolution_policy_registry is None:
            raise GatewayUnavailable(
                "L2_M05_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        return cast(
            list[dict[str, Any]], self._resolution_policy_registry.list_promotions(organization_id)
        )

    def resolution_gold_fixtures(self, organization_id: str) -> list[dict[str, Any]]:
        if self._resolution_policy_registry is None:
            raise GatewayUnavailable(
                "L2_M05_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        return cast(
            list[dict[str, Any]],
            self._resolution_policy_registry.list_gold_fixtures(organization_id),
        )

    def create_resolution_gold_fixture(self, organization_id: str, payload: dict[str, Any]) -> str:
        if self._resolution_policy_registry is None:
            raise GatewayUnavailable(
                "L2_M05_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        try:
            fixture = GoldFixtureVersionV1.model_validate(payload.get("fixture", {}))
            labels = dict(payload.get("labels", {}))
            self._resolution_policy_registry.register_gold_fixture(organization_id, fixture, labels)
        except ValueError as error:
            raise GatewayUnavailable("L2_M05_GOLD_FIXTURE_INVALID", str(error), 422) from error
        return fixture.fixture_checksum

    def promote_resolution_segment(
        self, organization_id: str, payload: dict[str, Any], operator_id: str
    ) -> str:
        if self._resolution_policy_registry is None:
            raise GatewayUnavailable(
                "L2_M05_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        try:
            promotion = SegmentPromotionV1.model_validate({**payload, "operator_id": operator_id})
            self._resolution_policy_registry.promote(organization_id, promotion)
        except ValueError as error:
            raise GatewayUnavailable("L2_M05_PROMOTION_REJECTED", str(error), 422) from error
        return promotion.promotion_id

    def evaluate_resolution_policy(
        self, organization_id: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        if self._resolution_policy_registry is None:
            raise GatewayUnavailable(
                "L2_M05_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        try:
            evaluation = self._resolution_policy_registry.evaluate_policy(organization_id, payload)
        except (KeyError, ValueError) as error:
            raise GatewayUnavailable("L2_M05_EVALUATION_REJECTED", str(error), 422) from error
        return self._safe_projection(evaluation)

    def resolution_collection(
        self, organization_id: str, collection: str, *, limit: int = 200
    ) -> list[dict[str, Any]]:
        allowed = {
            "members",
            "candidates",
            "features",
            "decisions",
            "review_requirements",
            "snapshots",
            "relations",
            "transitions",
            "evaluations",
        }
        if collection not in allowed or self._resolution_runtime is None:
            raise GatewayUnavailable(
                "L2_M05_RUNTIME_UNAVAILABLE", "entity-resolution runtime unavailable"
            )
        with self._resolution_runtime.uow_factory() as uow:
            values = uow.store.list_collection(collection, organization_id, limit=limit)
        return [self._safe_projection(value) for value in values]

    def resolution_candidate(self, organization_id: str, candidate_id: str) -> dict[str, Any]:
        if self._resolution_runtime is None:
            raise GatewayUnavailable(
                "L2_M05_RUNTIME_UNAVAILABLE", "entity-resolution runtime unavailable"
            )
        with self._resolution_runtime.uow_factory() as uow:
            head = uow.store.get("candidate_pair_heads", organization_id, candidate_id)
            candidate = (
                uow.store.get(
                    "candidates",
                    organization_id,
                    f"{candidate_id}:{head['candidate_version']}",
                )
                if isinstance(head, dict)
                else None
            )
            vectors = uow.store.list_collection("features", organization_id, limit=500)
            decisions = uow.store.list_collection("decisions", organization_id, limit=500)
            requirements = uow.store.list_collection(
                "review_requirements", organization_id, limit=500
            )
        if candidate is None:
            raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", "candidate was not found", 404)
        projected = self._safe_projection(candidate)
        version = projected.get("candidate_version")

        def matches(value: Any) -> bool:
            item = self._safe_projection(value)
            return (
                item.get("candidate_id") == candidate_id
                and item.get("candidate_version") == version
            )

        vector = next((self._safe_projection(item) for item in vectors if matches(item)), None)
        decision = next((self._safe_projection(item) for item in decisions if matches(item)), None)
        requirement = next(
            (self._safe_projection(item) for item in requirements if matches(item)), None
        )
        member_ids = [
            projected.get("left_member_version_id"),
            projected.get("right_member_version_id"),
        ]
        with self._resolution_runtime.uow_factory() as uow:
            member_summaries = [
                self._safe_projection(item)
                for member_id in member_ids
                if member_id
                and (item := uow.store.get("member_profiles", organization_id, str(member_id)))
                is not None
            ]
        return {
            **projected,
            "feature_vector": vector,
            "decision": decision,
            "review_requirement": requirement,
            "member_summaries": member_summaries,
        }

    def normalization_policies(self, organization_id: str) -> list[dict[str, Any]]:
        if self._policy_registry is None:
            raise GatewayUnavailable(
                "L2_M04_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        return cast(list[dict[str, Any]], self._policy_registry.list_policies(organization_id))

    def create_normalization_policy(
        self,
        organization_id: str,
        kind: str,
        payload: dict[str, Any],
        actor_id: str,
        change_reason: str,
    ) -> None:
        if self._policy_registry is None:
            raise GatewayUnavailable(
                "L2_M04_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        if kind == "NORMALIZATION":
            policy: NormalizationPolicyV1 | MappingPolicyV1 = NormalizationPolicyV1.model_validate(
                payload
            )
        elif kind == "MAPPING":
            policy = MappingPolicyV1.model_validate(payload)
        else:
            raise GatewayUnavailable("L2_M04_POLICY_KIND_INVALID", "invalid policy kind", 422)
        self._policy_registry.create_draft(
            organization_id,
            kind,
            policy,
            created_by=actor_id,
            change_reason=change_reason,
        )

    def normalization_assignments(self, organization_id: str) -> list[dict[str, Any]]:
        if self._policy_registry is None:
            raise GatewayUnavailable(
                "L2_M04_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        return cast(list[dict[str, Any]], self._policy_registry.list_assignments(organization_id))

    def normalization_baselines(self, organization_id: str) -> list[dict[str, Any]]:
        if self._policy_registry is None:
            raise GatewayUnavailable(
                "L2_M04_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        return cast(list[dict[str, Any]], self._policy_registry.list_baselines(organization_id))

    def normalization_observations(
        self,
        organization_id: str,
        *,
        cursor: str | None = None,
        limit: int = 50,
        run_id: str | None = None,
        source_id: str | None = None,
        asset_id: str | None = None,
        severity: str | None = None,
    ) -> tuple[list[dict[str, Any]], str | None]:
        if self._policy_registry is None:
            raise GatewayUnavailable(
                "L2_M04_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        try:
            return cast(
                tuple[list[dict[str, Any]], str | None],
                self._policy_registry.list_observations(
                    organization_id,
                    cursor=cursor,
                    limit=limit,
                    run_id=run_id,
                    source_id=source_id,
                    asset_id=asset_id,
                    severity=severity,
                ),
            )
        except ValueError as error:
            if str(error) == "L2-M04-OBSERVATION-CURSOR-INVALID":
                raise GatewayUnavailable(
                    "L2_M04_OBSERVATION_CURSOR_INVALID", "invalid observation cursor", 422
                ) from error
            raise

    def normalization_duplicate_groups(self, organization_id: str) -> list[dict[str, Any]]:
        if self._policy_registry is None:
            raise GatewayUnavailable(
                "L2_M04_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        return cast(
            list[dict[str, Any]], self._policy_registry.list_duplicate_groups(organization_id)
        )

    def _locate_normalization_artifact(
        self, organization_id: str, run_id: str, artifact_id: str
    ) -> tuple[ImmutableArtifactReferenceV1, dict[str, Any]]:
        """Find one M04 output artifact owned by a step of ``run_id``."""
        try:
            run_uuid = UUID(run_id)
            artifact_uuid = UUID(artifact_id)
        except ValueError as error:
            raise GatewayUnavailable(
                "MANAGEMENT_NOT_FOUND", "M04 output artifact was not found", 404
            ) from error
        with self._read_uow() as uow:
            run = uow.store.get_run(organization_id, run_uuid)
            if run is None:
                raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", "Layer 2 run was not found", 404)
            snapshot = uow.store.get_snapshot(organization_id, run.snapshot_id)
            if snapshot is None:
                raise GatewayUnavailable(
                    "MANAGEMENT_DEPENDENCY_FAILED", "workflow snapshot is unavailable", 503
                )
            run_steps = uow.store.list_steps(organization_id, run.run_id)
        nodes = {node.node_key: node for node in snapshot.nodes}
        assets = {asset.asset_id: asset for asset in snapshot.assets}
        for step in run_steps:
            node = nodes.get(step.node_key)
            if node is None or node.target_module != "L2-M04":
                continue
            for artifact in step.output_artifacts:
                if artifact.artifact_id != artifact_uuid:
                    continue
                context = self._asset_context(organization_id, snapshot).get(node.asset_id, {})
                asset = assets.get(node.asset_id)
                return artifact, {
                    "run_id": str(run.run_id),
                    "step_run_id": str(step.step_run_id),
                    "asset_id": node.asset_id,
                    "asset_display_name": context.get("display_name", node.asset_id),
                    "source_display_name": context.get("source_display_name"),
                    "data_kind": None if asset is None else asset.data_kind,
                    "artifact_id": str(artifact.artifact_id),
                    "artifact_checksum": artifact.checksum_sha256,
                }
        raise GatewayUnavailable(
            "MANAGEMENT_NOT_FOUND", "M04 output artifact was not found in this run", 404
        )

    def _normalization_reference(
        self, organization_id: str, artifact: ImmutableArtifactReferenceV1
    ) -> NormalizationBatchReferenceV1:
        if self._normalization_resolver is None or self._normalized_page_reader is None:
            raise GatewayUnavailable(
                "L2_M04_OUTPUT_READER_UNAVAILABLE", "M04 output reader unavailable", 503
            )
        if artifact.artifact_kind != "NORMALIZATION_BATCH":
            raise GatewayUnavailable(
                "L2_M04_OUTPUT_KIND_INVALID", "artifact is not an M04 normalization batch", 422
            )
        try:
            return self._resolve_reference(organization_id, artifact)
        except (NormalizationError, ValueError) as error:
            raise GatewayUnavailable(
                "L2_M04_OUTPUT_NOT_FOUND", "M04 normalized batch is not sealed", 404
            ) from error

    def _resolve_reference(
        self, organization_id: str, artifact: ImmutableArtifactReferenceV1
    ) -> NormalizationBatchReferenceV1:
        """Cached lookup of a sealed (immutable) M04 batch reference."""
        key = (organization_id, artifact.artifact_id, artifact.checksum_sha256)
        cached = self._normalization_references.get(key)
        if cached is None:
            if self._normalization_resolver is None:
                raise GatewayUnavailable(
                    "L2_M04_OUTPUT_READER_UNAVAILABLE", "M04 output reader unavailable", 503
                )
            cached = self._normalization_resolver(
                NormalizationBatchResolveRequestV1(
                    organization_id=organization_id, artifact=artifact
                )
            )
            self._normalization_references.put(key, cached)
        return cast(NormalizationBatchReferenceV1, cached)

    def _prime_normalization_references(
        self, organization_id: str, artifacts: Sequence[ImmutableArtifactReferenceV1]
    ) -> None:
        """Resolve every uncached M04 batch of a view in one round trip instead of one each."""
        resolve_many = getattr(self._normalization_resolver, "resolve_many", None)
        if not callable(resolve_many):
            return
        missing = [
            artifact
            for artifact in artifacts
            if artifact.artifact_kind == "NORMALIZATION_BATCH"
            and self._normalization_references.get(
                (organization_id, artifact.artifact_id, artifact.checksum_sha256)
            )
            is None
        ]
        if not missing:
            return
        # Best effort: anything left unresolved falls back to the single lookup and its errors.
        with suppress(NormalizationError, ValueError):
            for artifact_id, reference in resolve_many(organization_id, missing).items():
                self._normalization_references.put(
                    (organization_id, artifact_id, reference.root_checksum), reference
                )

    def _read_normalized_page(
        self,
        organization_id: str,
        reference: NormalizationBatchReferenceV1,
        page_cursor: str | None,
    ) -> NormalizationBatchPageV1:
        reader = self._normalized_page_reader
        if reader is None:
            raise GatewayUnavailable(
                "L2_M04_OUTPUT_READER_UNAVAILABLE", "M04 output reader unavailable", 503
            )
        try:
            return reader(
                NormalizationBatchReadRequestV1(
                    organization_id=organization_id,
                    consumer_module="L5-MANAGEMENT",
                    batch_id=reference.batch_id,
                    root_checksum=reference.root_checksum,
                    cursor=page_cursor,
                    page_size=500,
                )
            )
        except (NormalizationError, ValueError) as error:
            raise GatewayUnavailable(
                "L2_M04_OUTPUT_NOT_FOUND", "M04 normalized page was not found", 404
            ) from error

    @staticmethod
    def _batch_header(reference: NormalizationBatchReferenceV1) -> dict[str, Any]:
        return {
            "batch_id": str(reference.batch_id),
            "output_kind": str(reference.output_kind),
            "output_count": reference.output_count,
            "root_checksum": reference.root_checksum,
        }

    def normalized_output_page(
        self,
        organization_id: str,
        run_id: str,
        artifact_id: str,
        *,
        cursor: str | None,
        limit: int,
        include_source: bool = False,
    ) -> dict[str, Any]:
        """Return a window of verbatim M04 outputs from one sealed batch.

        With ``include_source`` every field/element also carries its pre-M04
        value read from the upstream M02/M03 artifact.
        """
        artifact, context = self._locate_normalization_artifact(
            organization_id, run_id, artifact_id
        )
        reference = self._normalization_reference(organization_id, artifact)
        page_cursor, offset, position = decode_preview_cursor(cursor)
        page = self._read_normalized_page(organization_id, reference, page_cursor)
        if offset > len(page.outputs):
            raise GatewayUnavailable("MANAGEMENT_CURSOR_INVALID", "invalid cursor", 422)
        selected = page.outputs[offset : offset + limit]
        end = offset + len(selected)
        next_position = position + len(selected)
        next_cursor: str | None = None
        if end < len(page.outputs):
            next_cursor = encode_preview_cursor(page_cursor, end, next_position)
        elif page.next_cursor is not None:
            next_cursor = encode_preview_cursor(page.next_cursor, 0, next_position)
        items = [project_output(item, position + index) for index, item in enumerate(selected)]
        source_error: str | None = None
        if include_source:
            if self._upstream_source is None:
                source_error = "UPSTREAM_READER_UNAVAILABLE"
            else:
                try:
                    self._upstream_source.enrich(organization_id, selected, items, position)
                except Exception as error:  # upstream view must not hide M04 output
                    source_error = type(error).__name__
        return {
            **context,
            **self._batch_header(reference),
            "position_start": position,
            "items": items,
            "next_cursor": next_cursor,
            "source_included": include_source and source_error is None,
            "source_error": source_error,
        }

    def normalized_output_summary(
        self, organization_id: str, run_id: str, artifact_id: str
    ) -> dict[str, Any]:
        """Scan every sealed page of one M04 batch and aggregate field states."""
        artifact, context = self._locate_normalization_artifact(
            organization_id, run_id, artifact_id
        )
        reference = self._normalization_reference(organization_id, artifact)
        key = (organization_id, str(reference.batch_id), reference.root_checksum)
        summary = self._normalized_summaries.get(key)
        if summary is None:
            accumulator = BatchSummary()
            page_cursor: str | None = None
            while True:
                page = self._read_normalized_page(organization_id, reference, page_cursor)
                for output in page.outputs:
                    accumulator.add(output)
                page_cursor = page.next_cursor
                if page_cursor is None:
                    break
            summary = accumulator.as_dict()
            if len(self._normalized_summaries) >= NORMALIZED_SUMMARY_CACHE_SIZE:
                self._normalized_summaries.pop(next(iter(self._normalized_summaries)))
            self._normalized_summaries[key] = summary
        return {**context, **self._batch_header(reference), **summary}

    def activate_normalization_policy(
        self, organization_id: str, kind: str, policy_id: str, version: str
    ) -> None:
        if self._policy_registry is None:
            raise GatewayUnavailable(
                "L2_M04_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        self._policy_registry.activate(organization_id, kind, policy_id, version)

    def assign_normalization_policy(self, organization_id: str, assignment: dict[str, str]) -> str:
        if self._policy_registry is None:
            raise GatewayUnavailable(
                "L2_M04_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        return cast(str, self._policy_registry.assign(organization_id, **assignment))

    def decide_normalization_baseline(
        self, organization_id: str, baseline_id: str, action: str
    ) -> None:
        if self._policy_registry is None:
            raise GatewayUnavailable(
                "L2_M04_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        self._policy_registry.decide_baseline(organization_id, baseline_id, action)

    def overview(self, organization_id: str) -> dict[str, Any]:
        runs, _ = self.runs(organization_id, limit=200)
        current = [item for item in runs if item["is_latest_attempt"]]
        states = [str(item["state"]) for item in current]
        current_outputs = [item for item in current if item["state"] == "SUCCEEDED"]
        quarantined_assets = sum(int(item["quarantined_asset_count"]) for item in current)
        attention = [
            {
                "kind": "FAILED_RUN",
                "run_id": item["run_id"],
                "source_display_name": item["source_display_name"],
                "message": "Attempt hiện hành đã kết thúc do lỗi.",
            }
            for item in current
            if item["state"] == "FAILED"
        ]
        if quarantined_assets:
            attention.append(
                {
                    "kind": "QUARANTINED_ASSET",
                    "count": quarantined_assets,
                    "message": "Có nhánh asset đã được cách ly an toàn.",
                }
            )
        return {
            "total_runs": len(current),
            "total_attempts": len(runs),
            "running_runs": sum(state in {"PLANNED", "RUNNING"} for state in states),
            "failed_runs": states.count("FAILED"),
            "completed_m01_m05_runs": states.count("SUCCEEDED"),
            "processed_assets": sum(int(item["asset_count"]) for item in current_outputs),
            "normalized_outputs": sum(int(item["normalized_outputs"]) for item in current_outputs),
            "entity_outputs": sum(int(item["entity_outputs"]) for item in current_outputs),
            "needs_review": sum(int(item["needs_review"]) for item in current_outputs),
            "quarantined_assets": quarantined_assets,
            "attention": attention,
            "runtime": self._runtime_status,
            "completion_label": "Ho\u00e0n th\u00e0nh ph\u1ea1m vi M01\u2013M05",
        }

    def semantic_artifacts(self, organization_id: str, *, limit: int = 100) -> list[dict[str, Any]]:
        """Return the safe M06 collection projection.

        The production profile does not enable M06 until its owner runtime is
        configured.  An unavailable optional stage therefore has no
        authoritative artifacts; it is an empty collection, not a failed
        management request.
        """
        del organization_id, limit
        return []

    def chunk_artifacts(self, organization_id: str, *, limit: int = 100) -> list[dict[str, Any]]:
        """Return the safe M07 collection projection without raw vectors."""
        del organization_id, limit
        return []

    def invalidate_reads(self) -> None:
        """Forget every shared read view: called after any management command."""
        self._runs_cache.invalidate()
        self._m06_cache.invalidate()
        self._reads.invalidate()
        self._source_cache.invalidate()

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

    def _prewarm_m05_batches(self, organization_id: str) -> None:
        if self._entity_batch_reader is None:
            return
        projected, _ = self.runs(organization_id, limit=200)
        run_ids = [
            UUID(str(item["run_id"])) for item in projected if item.get("is_latest_attempt", True)
        ]
        for _, _, steps in self._run_states(organization_id, run_ids):
            for step in steps:
                for artifact in step.output_artifacts:
                    if artifact.artifact_kind == "ENTITY_RESOLUTION_BATCH":
                        self._m05_batch_summary(organization_id, artifact)

    @contextmanager
    def _read_uow(self) -> Iterator[Any]:
        """Unit of work for read projections: same store with revision-checked caching.

        Keep the block short and call no other layer inside it: Layer 1, M04 and Layer 5 share
        one connection pool, so holding a connection while asking for a second one deadlocks it.
        """
        with self._workflow.uow_factory() as uow:
            yield SimpleNamespace(store=self._run_cache.reader(uow.store))

    def _run_states(
        self, organization_id: str, run_ids: Sequence[UUID]
    ) -> list[tuple[Any, Any, tuple[Any, ...]]]:
        """``(run, snapshot, steps)`` of several runs, read in one short unit of work."""
        ids = tuple(run_ids)
        with self._read_uow() as uow:
            prime = getattr(uow.store, "prime", None)
            if callable(prime):
                prime(organization_id, ids)
            runs = [
                run
                for run in (uow.store.get_run(organization_id, run_id) for run_id in ids)
                if run is not None
            ]
            states = []
            for run in runs:
                snapshot = uow.store.get_snapshot(organization_id, run.snapshot_id)
                if snapshot is not None:
                    steps = tuple(uow.store.list_steps(organization_id, run.run_id))
                    states.append((run, snapshot, steps))
        return states

    def runs(
        self, organization_id: str, *, cursor: str | None = None, limit: int = 50
    ) -> tuple[list[dict[str, Any]], str | None]:
        return self._runs_cache.get_or_compute(
            (organization_id, cursor, limit),
            lambda: self._runs_uncached(organization_id, cursor=cursor, limit=limit),
        )

    def _runs_uncached(
        self, organization_id: str, *, cursor: str | None = None, limit: int = 50
    ) -> tuple[list[dict[str, Any]], str | None]:
        page = self._workflow.read_runs(organization_id, cursor=cursor, limit=limit)
        runs: tuple[Any, ...] = tuple(page.items)
        if not runs:
            return [], page.next_cursor
        return self._annotate_lineages(self._project_runs(organization_id, runs)), page.next_cursor

    def _project_runs(self, organization_id: str, runs: Sequence[Any]) -> list[dict[str, Any]]:
        """Read workflow rows, release the connection, then add Layer 1 source names."""
        run_ids = tuple(run.run_id for run in runs)
        with self._read_uow() as uow:
            snapshots = uow.store.get_snapshots(
                organization_id, tuple({run.snapshot_id for run in runs})
            )
            steps_by_run = uow.store.list_steps_for_runs(organization_id, run_ids)
            read_stamps = getattr(uow.store, "run_timestamps", None)
            stamps = read_stamps(organization_id, run_ids) if callable(read_stamps) else {}
        source_ids = {
            str(snapshot.read_reference.source_id)
            for snapshot in snapshots.values()
            if snapshot.read_reference
        }
        sources = {
            source_id: self._source_projection(organization_id, source_id)
            for source_id in source_ids
        }
        return [
            self._run_projection(
                organization_id,
                run,
                snapshot=snapshots.get(run.snapshot_id),
                steps=steps_by_run.get(run.run_id, ()),
                timing=_timing_from_stamp(stamps.get(run.run_id), run),
                sources=sources,
            )
            for run in runs
        ]

    def entity_resolution_readiness(self, organization_id: str) -> dict[str, Any]:
        """Project current source runs that may participate in one M05 cohort."""
        projected, _ = self.runs(organization_id, limit=200)
        latest = [item for item in projected if item.get("is_latest_attempt", True)]
        items: list[dict[str, Any]] = []
        by_id = {UUID(str(item["run_id"])): item for item in latest}
        for run, snapshot, run_steps in self._run_states(organization_id, tuple(by_id)):
            run_id, item = run.run_id, by_id[run.run_id]
            nodes = {node.node_key: node for node in snapshot.nodes}
            steps = {step.node_key: step for step in run_steps}
            m04 = [steps[key] for key, node in nodes.items() if node.target_module == "L2-M04"]
            m05 = [steps[key] for key, node in nodes.items() if node.target_module == "L2-M05"]
            legacy = bool(m05) and any(
                nodes[step.node_key].activation_mode != "MANUAL" for step in m05
            )
            failed = sum(
                step.state in {"FAILED", "QUARANTINED", "BLOCKED", "CANCELLED"} for step in m04
            )
            m04_succeeded = sum(step.state == "SUCCEEDED" for step in m04)
            m05_started = sum(step.state != "PENDING" for step in m05)
            m05_pending = sum(step.state == "PENDING" for step in m05)
            m05_succeeded = sum(step.state == "SUCCEEDED" for step in m05)
            # Dispatched but not finished: the gate is open and work is in
            # flight.  A resumed attempt (Tiếp tục) instead carries the
            # reused SUCCEEDED steps plus PENDING ones: it must be opened
            # again, otherwise its remaining M05 work can never start.
            m05_in_flight = (
                m05_started
                - m05_succeeded
                - sum(
                    step.state in {"FAILED", "QUARANTINED", "BLOCKED", "CANCELLED", "SKIPPED"}
                    for step in m05
                )
            )
            ready = (
                bool(m04)
                and bool(m05)
                and not legacy
                and run.state == "RUNNING"
                and m04_succeeded == len(m04)
            )
            if legacy:
                reason = "LEGACY_RUN_RESTART_REQUIRED"
            elif failed:
                reason = "NORMALIZATION_FAILED"
            elif run.state != "RUNNING":
                reason = "RUN_NOT_ACTIVE"
            elif m04_succeeded != len(m04):
                reason = "NORMALIZATION_INCOMPLETE"
            elif m05_in_flight:
                reason = "ENTITY_RESOLUTION_STARTED"
            elif not m05_pending:
                reason = "ENTITY_RESOLUTION_COMPLETED"
            else:
                reason = None
            items.append(
                {
                    "run_id": str(run_id),
                    "source_id": item.get("source_id"),
                    "source_display_name": item.get("source_display_name") or item.get("source_id"),
                    "manifest_id": item.get("manifest_id"),
                    "manifest_version": item.get("manifest_version"),
                    "run_state": run.state,
                    "m04_total": len(m04),
                    "m04_succeeded": m04_succeeded,
                    "m04_failed": failed,
                    "m05_total": len(m05),
                    "m05_started": m05_started,
                    "m05_succeeded": m05_succeeded,
                    "m05_pending": m05_pending,
                    "resumable": bool(m05_succeeded and m05_pending),
                    "ready": ready and reason is None,
                    "blocking_reason": reason,
                }
            )
        return {
            "items": items,
            "minimum_sources": 2,
            "ready_sources": sum(bool(item["ready"]) for item in items),
        }

    _M05_ACTIVE_STATES = frozenset({"RUNNING"})
    _M05_QUEUED_STATES = frozenset({"READY", "DISPATCHED", "RETRY_WAIT", "REWORK_REQUIRED"})
    _M05_FAILED_STATES = frozenset({"FAILED", "QUARANTINED", "BLOCKED", "CANCELLED"})
    _M05_TOTALS = (
        ("members", "members"),
        ("entities", "entity_heads"),
        ("candidates", "candidates"),
        ("decisions", "decisions"),
        ("review_requirements", "review_requirements"),
        ("relations", "relations"),
    )

    def _m05_workload(self, organization_id: str, artifacts: list[Any]) -> int | None:
        """M04 normalized outputs one M05 step consumes (immutable, cached)."""
        total = 0
        for artifact in artifacts:
            key = str(artifact.artifact_id)
            if key not in self._m05_workloads:
                try:
                    self._m05_workloads[key] = self._normalization_reference(
                        organization_id, artifact
                    ).output_count
                except GatewayUnavailable:
                    return None
            total += self._m05_workloads[key]
        return total

    def entity_resolution_progress(self, organization_id: str) -> dict[str, Any]:
        """Live M05 progress of the started cohort: steps, M04 records and results.

        Everything is read from durable state (M01 steps, M05 terminal effects
        and row counts), so the view survives API restarts; only the rate used
        for the time estimate is observed by this process.
        """
        projected, _ = self.runs(organization_id, limit=200)
        latest = [item for item in projected if item.get("is_latest_attempt", True)]
        effect_keys: dict[str, str] = {}
        runs: list[dict[str, Any]] = []
        by_id = {UUID(str(item["run_id"])): item for item in latest}
        states = self._run_states(organization_id, tuple(by_id))
        self._prime_normalization_references(
            organization_id,
            [
                artifact
                for _, _, run_steps in states
                for s in run_steps
                for artifact in s.output_artifacts
            ],
        )
        for run, snapshot, steps in states:
            item = by_id[run.run_id]
            nodes = {node.node_key: node for node in snapshot.nodes}
            step_by_node = {step.node_key: step for step in steps}
            m05 = [step for step in steps if nodes[step.node_key].target_module == "L2-M05"]
            # A run joins the progress view once its M05 gate was opened at
            # least once; its PENDING steps are then work that has not
            # started yet (e.g. a resumed attempt), never "done".
            if not any(step.state != "PENDING" for step in m05):
                continue
            predecessors: dict[str, list[str]] = defaultdict(list)
            for edge in snapshot.edges:
                predecessors[edge.successor].append(edge.predecessor)
            # A workflow snapshot is immutable: resolve its asset names once.
            assets = self._m05_asset_names.get(str(run.snapshot_id))
            if assets is None:
                assets = self._asset_context(organization_id, snapshot)
                self._m05_asset_names[str(run.snapshot_id)] = assets
            step_items: list[dict[str, Any]] = []
            for step in m05:
                node = nodes[step.node_key]
                upstream = [
                    artifact
                    for predecessor in predecessors.get(step.node_key, [])
                    if predecessor in step_by_node
                    for artifact in step_by_node[predecessor].output_artifacts
                    if artifact.artifact_kind == "NORMALIZATION_BATCH"
                ]
                if step.state == "SUCCEEDED" and step.semantic_effect_key:
                    effect_keys[str(step.step_run_id)] = f"{step.semantic_effect_key}:terminal"
                step_items.append(
                    {
                        "step_run_id": str(step.step_run_id),
                        "asset_id": node.asset_id,
                        "asset_display_name": assets.get(node.asset_id, {}).get(
                            "display_name", node.asset_id
                        ),
                        "state": step.state,
                        "attempt": step.attempt,
                        "workload_outputs": self._m05_workload(organization_id, upstream),
                        "error_code": step.terminal_reason_code,
                        "error_message": REASON_MESSAGES_VI.get(
                            str(step.terminal_reason_code or ""), step.terminal_reason_code
                        ),
                    }
                )
            runs.append(
                {
                    "run_id": str(run.run_id),
                    "source_id": item.get("source_id"),
                    "source_display_name": item.get("source_display_name") or item.get("source_id"),
                    "steps": step_items,
                }
            )
        effects: dict[str, Any] = {}
        totals: dict[str, int | None] = {name: None for name, _ in self._M05_TOTALS}
        if self._resolution_runtime is not None:
            with self._resolution_runtime.uow_factory() as uow:
                if effect_keys:
                    effects = uow.store.get_many(
                        "effects", organization_id, tuple(effect_keys.values())
                    )
                counter = getattr(uow.store, "count_collection", None)
                if callable(counter):
                    totals = {
                        name: int(counter(collection, organization_id))
                        for name, collection in self._M05_TOTALS
                    }
        out_of_scope: dict[str, int] = defaultdict(int)
        purged: dict[str, int] = defaultdict(int)
        overall = {
            "steps": 0,
            "succeeded": 0,
            "running": 0,
            "queued": 0,
            "not_started": 0,
            "failed": 0,
        }
        workload_total = workload_done = 0
        for run_item in runs:
            summary = {
                "steps": 0,
                "succeeded": 0,
                "running": 0,
                "queued": 0,
                "not_started": 0,
                "failed": 0,
            }
            run_total = run_done = members = 0
            for step_item in run_item["steps"]:
                effect = effects.get(effect_keys.get(step_item["step_run_id"], ""))
                effect = effect if isinstance(effect, dict) else {}
                step_item["members"] = effect.get("members")
                step_item["out_of_scope"] = effect.get("out_of_scope") or {}
                for reason, count in step_item["out_of_scope"].items():
                    out_of_scope[str(reason)] += int(count)
                for code, count in (effect.get("purged_blocks") or {}).items():
                    purged[str(code)] += int(count)
                members += int(effect.get("members") or 0)
                state = step_item["state"]
                summary["steps"] += 1
                bucket = (
                    "succeeded"
                    if state == "SUCCEEDED"
                    else "running"
                    if state in self._M05_ACTIVE_STATES
                    else "failed"
                    if state in self._M05_FAILED_STATES
                    else "not_started"
                    if state == "PENDING"
                    else "queued"
                )
                summary[bucket] += 1
                workload = step_item["workload_outputs"]
                if workload is None:
                    continue
                run_total += workload
                if state == "SUCCEEDED":
                    run_done += workload
            run_item["summary"] = summary
            run_item["workload_total"] = run_total
            run_item["workload_done"] = run_done
            run_item["members"] = members
            run_item["percent"] = (
                round(run_done * 100 / run_total, 1)
                if run_total
                else round(summary["succeeded"] * 100 / summary["steps"], 1)
            )
            run_item["running_steps"] = [
                item for item in run_item["steps"] if item["state"] in self._M05_ACTIVE_STATES
            ]
            run_item["failed_steps"] = [
                item for item in run_item["steps"] if item["state"] in self._M05_FAILED_STATES
            ]
            run_item["steps"].sort(
                key=lambda item: (
                    {"RUNNING": 0, "FAILED": 1, "QUARANTINED": 1}.get(item["state"], 2),
                    str(item["asset_display_name"]).casefold(),
                )
            )
            for key in overall:
                overall[key] += summary[key]
            workload_total += run_total
            workload_done += run_done
        if not runs:
            state = "NOT_STARTED"
        elif overall["failed"]:
            pending = overall["running"] + overall["queued"]
            state = "RUNNING_WITH_FAILURES" if pending else "FAILED"
        elif overall["succeeded"] == overall["steps"]:
            state = "SUCCEEDED"
        elif not overall["running"] and not overall["queued"]:
            # Remaining steps exist but nothing is dispatched: the M05 gate
            # has to be opened (again) for them.
            state = "WAITING_FOR_START"
        else:
            state = "RUNNING"
        # Every source of the cohort must finish; one source's record volume
        # (60k Mongo records vs 120 documents) must not hide the other's.
        percent = (
            round(sum(float(item["percent"]) for item in runs) / len(runs), 1) if runs else 0.0
        )
        # One solo M05 worker serves every source in dispatch order, so each
        # source is estimated from its own observed rate and the cohort total
        # is their sum.  A source that has not progressed yet (still queued
        # behind another) has no rate: it is reported, never extrapolated
        # from another source's very different records-per-step.
        remaining_total = 0
        unknown_sources: list[str] = []
        for run_item in runs:
            summary = run_item["summary"]
            active = bool(summary["running"] or summary["queued"])
            run_estimate = self._m05_estimate(
                str(run_item["run_id"]),
                int(run_item["workload_done"]),
                int(run_item["workload_total"]),
                int(summary["succeeded"]),
                int(summary["steps"]),
                "RUNNING" if active else "IDLE",
            )
            run_estimate["queued_behind_other_sources"] = bool(
                active and not summary["running"] and run_estimate["remaining_seconds"] is None
            )
            run_item["estimate"] = run_estimate
            if not active:
                continue
            if run_estimate["remaining_seconds"] is None:
                unknown_sources.append(str(run_item["source_display_name"] or run_item["run_id"]))
            else:
                remaining_total += int(run_estimate["remaining_seconds"])
        estimate = {
            "remaining_seconds": remaining_total if remaining_total else None,
            "partial": bool(unknown_sources),
            "unknown_sources": unknown_sources,
        }
        return {
            "state": state,
            "percent": percent,
            "steps": overall,
            "workload_total": workload_total,
            "workload_done": workload_done,
            "totals": totals,
            "out_of_scope": dict(out_of_scope),
            "purged_blocks": dict(purged),
            "estimate": estimate,
            "runs": runs,
        }

    def _m05_estimate(
        self,
        cohort: str,
        done: int,
        total: int,
        steps_done: int,
        steps_total: int,
        state: str,
    ) -> dict[str, Any]:
        """Remaining-time estimate from the rate this process has observed."""
        now = datetime.now(UTC)
        if state not in {"RUNNING", "RUNNING_WITH_FAILURES"}:
            # Measure the rate only while work flows; a wait before (re)opening
            # the gate must not dilute it.
            self._m05_observations.pop(cohort, None)
            return {"observed_seconds": 0, "remaining_seconds": None}
        first = self._m05_observations.setdefault(cohort, (now, done, steps_done))
        started, done_at_first, steps_at_first = first
        elapsed = (now - started).total_seconds()
        if elapsed < 30:
            return {"observed_seconds": round(elapsed), "remaining_seconds": None}
        rate = (done - done_at_first) / elapsed
        step_rate = (steps_done - steps_at_first) / elapsed
        remaining: float | None = None
        if rate > 0 and total:
            remaining = (total - done) / rate
        elif step_rate > 0 and not total:
            remaining = (steps_total - steps_done) / step_rate
        return {
            "observed_seconds": round(elapsed),
            "remaining_seconds": None if remaining is None else round(remaining),
            "records_per_minute": round(rate * 60, 1),
            "steps_per_minute": round(step_rate * 60, 2),
        }

    def _explorer_sources(self, organization_id: str) -> ExplorerSources:
        """Assets, M04 batches and scope decisions of the cohort M05 consumed."""
        assets: dict[str, ExplorerAsset] = {}
        projected, _ = self.runs(organization_id, limit=200)
        by_id = {
            UUID(str(item["run_id"])): item
            for item in projected
            if item.get("is_latest_attempt", True)
        }
        states = self._run_states(organization_id, tuple(by_id))
        self._prime_normalization_references(
            organization_id,
            [
                artifact
                for _, _, run_steps in states
                for s in run_steps
                for artifact in s.output_artifacts
            ],
        )
        for run, snapshot, run_steps in states:
            item = by_id[run.run_id]
            nodes = {node.node_key: node for node in snapshot.nodes}
            kinds = {asset.asset_id: asset.data_kind for asset in snapshot.assets}
            context = self._m05_asset_names.get(str(run.snapshot_id))
            if context is None:
                context = self._asset_context(organization_id, snapshot)
                self._m05_asset_names[str(run.snapshot_id)] = context
            for step in run_steps:
                node = nodes.get(step.node_key)
                if node is None or node.target_module != "L2-M04" or node.asset_id in assets:
                    continue
                artifact = next(
                    (
                        output
                        for output in step.output_artifacts
                        if output.artifact_kind == "NORMALIZATION_BATCH"
                    ),
                    None,
                )
                names = context.get(node.asset_id, {})
                assets[node.asset_id] = ExplorerAsset(
                    asset_id=node.asset_id,
                    display_name=names.get("display_name", node.asset_id),
                    source_display_name=str(
                        item.get("source_display_name")
                        or names.get("source_display_name")
                        or item.get("source_id")
                    ),
                    data_kind=kinds.get(node.asset_id),
                    records=(
                        None
                        if artifact is None
                        else self._m05_workload(organization_id, [artifact])
                    ),
                    artifact=artifact,
                )
        out_of_scope: dict[str, int] = {}
        by_asset: dict[str, dict[str, int]] = {}
        with suppress(Exception):
            progress = self.entity_resolution_progress(organization_id)
            out_of_scope = dict(progress.get("out_of_scope", {}))
            for run_item in progress.get("runs", []):
                for step in run_item.get("steps", []):
                    if step.get("out_of_scope"):
                        by_asset[str(step["asset_id"])] = dict(step["out_of_scope"])

        def read_outputs(artifact: ImmutableArtifactReferenceV1) -> Iterator[Any]:
            reference = self._normalization_reference(organization_id, artifact)
            cursor: str | None = None
            while True:
                page = self._read_normalized_page(organization_id, reference, cursor)
                yield from page.outputs
                cursor = page.next_cursor
                if cursor is None:
                    return

        return ExplorerSources(
            assets=assets,
            read_outputs=read_outputs,
            out_of_scope=out_of_scope,
            out_of_scope_by_asset=by_asset,
        )

    def _require_explorer(self) -> EntityExplorer:
        if self._explorer is None:
            raise GatewayUnavailable(
                "L2_M05_RUNTIME_UNAVAILABLE", "entity-resolution runtime unavailable", 503
            )
        return self._explorer

    def entity_explorer_summary(self, organization_id: str) -> dict[str, Any]:
        return self._require_explorer().summary(organization_id)

    def review_decision_events(self, organization_id: str) -> dict[str, Any]:
        """Recorded human review decisions (M05 pairs, M08 semantic results) for the audit view.

        M05 decisions come from the explorer index only when it is already loaded; the audit
        view never triggers an explorer build.
        """
        m05 = None if self._explorer is None else self._explorer.decided_reviews(organization_id)
        m08: list[dict[str, Any]] | None = None
        if self._quality is not None:
            m08 = [
                {
                    key: item.get(key)
                    for key in (
                        "requirement_id",
                        "decision_id",
                        "artifact_id",
                        "asset_id",
                        "semantic_key",
                        "action",
                        "reason",
                        "actor_id",
                        "decided_at",
                        "effect_state",
                        "receipt_state",
                    )
                }
                for item in self._quality.queries.requirements(organization_id)
                if item.get("decided_at")
            ]
        return {"m05": m05, "m08": m08}

    def entity_explorer_entities(
        self,
        organization_id: str,
        *,
        entity_type: str | None,
        query: str | None,
        facet: str | None,
        offset: int,
        limit: int,
    ) -> dict[str, Any]:
        return self._require_explorer().entities(
            organization_id,
            entity_type=entity_type,
            query=query,
            facet=facet,
            offset=offset,
            limit=limit,
        )

    def entity_explorer_entity(self, organization_id: str, entity_id: str) -> dict[str, Any]:
        explorer = self._require_explorer()
        found = explorer.entity(organization_id, entity_id)
        if found is None:
            status = explorer.status(organization_id)
            if status["state"] != "READY":
                raise GatewayUnavailable(
                    "L2_M05_EXPLORER_BUILDING", "entity explorer is still loading", 503
                )
            raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", "entity was not found", 404)
        return found

    def entity_explorer_reviews(
        self,
        organization_id: str,
        *,
        offset: int,
        limit: int,
        review_status: str | None = None,
    ) -> dict[str, Any]:
        return self._require_explorer().reviews(
            organization_id, offset=offset, limit=limit, review_status=review_status
        )

    def decide_entity_review(
        self,
        organization_id: str,
        review_requirement_id: str,
        *,
        action: str,
        actor_id: str,
        note: str | None = None,
    ) -> dict[str, Any]:
        """Approve or reject one review group (every requirement of the entity pair)."""
        runtime = self._resolution_runtime
        decide = getattr(runtime, "decide_review", None)
        if runtime is None or decide is None:
            raise GatewayUnavailable(
                "L2_M05_RUNTIME_UNAVAILABLE", "entity-resolution runtime unavailable", 503
            )
        try:
            selected = EntityReviewAction(action)
        except ValueError as exc:
            raise GatewayUnavailable(
                "L2-M05-REVIEW-ACTION-INVALID", "action must be APPROVE or REJECT", 422
            ) from exc
        explorer = self._explorer
        group = (
            None
            if explorer is None
            else explorer.review_group(organization_id, review_requirement_id)
        )
        requirement_ids = (
            list(group.get("requirement_ids") or [review_requirement_id])
            if group is not None
            else [review_requirement_id]
        )
        if review_requirement_id not in requirement_ids:
            requirement_ids.insert(0, review_requirement_id)
        decisions: list[dict[str, Any]] = []
        created = 0
        for requirement_id in requirement_ids:
            try:
                outcome = decide(
                    DecideEntityReviewRequestV1(
                        organization_id=organization_id,
                        review_requirement_id=requirement_id,
                        action=selected,
                        actor_id=actor_id[:128],
                        note=(note or None) if note is None else note.strip()[:500] or None,
                    )
                )
            except ValueError as exc:
                code = str(getattr(exc, "code", "") or "L2-M05-REVIEW-INVALID")
                status = (
                    404
                    if code == "L2-M05-REVIEW-NOT-FOUND"
                    else 409
                    if code
                    in {
                        "L2-M05-REVIEW-ALREADY-DECIDED",
                        "L2-M05-REVIEW-STALE",
                        "L2-M05-REVIEW-MERGE-NOT-SUPPORTED",
                    }
                    else 422
                )
                raise GatewayUnavailable(code, REASON_MESSAGES_VI.get(code, code), status) from exc
            created += int(outcome.created)
            decisions.append(outcome.decision.model_dump(mode="json"))
        relation_ids = tuple(item["relation_id"] for item in decisions if item.get("relation_id"))
        relations: list[dict[str, Any]] = []
        if relation_ids:
            with runtime.uow_factory() as uow:
                found = uow.store.get_many("relations", organization_id, relation_ids)
            relations = [
                value.model_dump(mode="json") if hasattr(value, "model_dump") else dict(value)
                for value in found.values()
            ]
        review = (
            None
            if explorer is None
            else explorer.apply_review_decisions(organization_id, decisions, relations)
        )
        return {
            "action": selected.value,
            "requirements": len(decisions),
            "created": created,
            "relations_created": len(relations),
            "decisions": decisions,
            "review": review,
        }

    # -- L2-M06 semantic enrichment ------------------------------------------
    def _require_semantic(self) -> Any:
        if self._semantic_runtime is None:
            raise GatewayUnavailable(
                "L2-M06-NOT-CONFIGURED", "semantic enrichment runtime is not configured", 503
            )
        return self._semantic_runtime

    def _m06_runs(self, organization_id: str) -> list[dict[str, Any]]:
        """Latest attempts with their M05/M06 step states (shared by M06 views)."""
        return self._m06_cache.get_or_compute(
            organization_id, lambda: self._m06_runs_uncached(organization_id)
        )

    def _m06_runs_uncached(self, organization_id: str) -> list[dict[str, Any]]:
        projected, _ = self.runs(organization_id, limit=200)
        by_id = {
            UUID(str(item["run_id"])): item
            for item in projected
            if item.get("is_latest_attempt", True)
        }
        result: list[dict[str, Any]] = []
        for run, snapshot, steps in self._run_states(organization_id, tuple(by_id)):
            nodes = {node.node_key: node for node in snapshot.nodes}
            assets = self._m05_asset_names.get(str(run.snapshot_id))
            if assets is None:
                assets = self._asset_context(organization_id, snapshot)
                self._m05_asset_names[str(run.snapshot_id)] = assets
            result.append(
                {
                    "run": run,
                    "item": by_id[run.run_id],
                    "policy_id": snapshot.policy_id,
                    "nodes": nodes,
                    "m05": [s for s in steps if nodes[s.node_key].target_module == "L2-M05"],
                    "m06": [s for s in steps if nodes[s.node_key].target_module == "L2-M06"],
                    "m07": [s for s in steps if nodes[s.node_key].target_module == "L2-M07"],
                    "m08": [s for s in steps if nodes[s.node_key].target_module == "L2-M08"],
                    "assets": assets,
                }
            )
        return result

    def semantic_enrichment_readiness(self, organization_id: str) -> dict[str, Any]:
        items: list[dict[str, Any]] = []
        for entry in self._m06_runs(organization_id):
            run, nodes, m05, m06 = entry["run"], entry["nodes"], entry["m05"], entry["m06"]
            activation = {nodes[step.node_key].activation_mode for step in m06}
            m05_succeeded = sum(step.state == "SUCCEEDED" for step in m05)
            m06_pending = sum(step.state == "PENDING" for step in m06)
            m06_succeeded = sum(step.state == "SUCCEEDED" for step in m06)
            m06_active = sum(
                step.state in {"READY", "DISPATCHED", "RUNNING", "RETRY_WAIT"} for step in m06
            )
            mode = (
                "OPEN_GATE"
                if activation == {"MANUAL"} and run.state == "RUNNING"
                else "EXTEND_RUN"
                if "DISABLED" in activation
                and run.state in {"SUCCEEDED", "FAILED", "CANCELLED", "QUARANTINED"}
                else "RERUN_M06"
                if activation == {"MANUAL"}
                and run.state in {"SUCCEEDED", "FAILED", "CANCELLED", "QUARANTINED"}
                else None
            )
            if not m05:
                reason = "ENTITY_RESOLUTION_NOT_CONFIGURED"
            elif m05_succeeded != len(m05):
                reason = "ENTITY_RESOLUTION_INCOMPLETE"
            elif m06_active:
                reason = "SEMANTIC_ENRICHMENT_STARTED"
            elif m06 and m06_succeeded == len(m06) and mode != "RERUN_M06":
                reason = "SEMANTIC_ENRICHMENT_COMPLETED"
            elif mode is None:
                reason = "RUN_NOT_ELIGIBLE"
            else:
                reason = None
            items.append(
                {
                    "run_id": str(run.run_id),
                    "source_id": entry["item"].get("source_id"),
                    "source_display_name": entry["item"].get("source_display_name")
                    or entry["item"].get("source_id"),
                    "run_state": run.state,
                    "policy_id": entry["policy_id"],
                    "m05_total": len(m05),
                    "m05_succeeded": m05_succeeded,
                    "m06_total": len(m06),
                    "m06_pending": m06_pending,
                    "m06_succeeded": m06_succeeded,
                    "start_mode": mode,
                    "ready": reason is None,
                    "blocking_reason": reason,
                    # Re-run M05 (+ M06 afterwards) on a finished run, e.g. after
                    # an M05 policy change such as identifier aliases.
                    "can_refresh_m05": bool(m05)
                    and bool(m06)
                    and m05_succeeded == len(m05)
                    and not m06_active
                    and run.state in {"SUCCEEDED", "FAILED", "CANCELLED", "QUARANTINED"},
                }
            )
        registry = self._semantic_registry
        bindings: list[dict[str, Any]] = []
        if registry is not None:
            with suppress(Exception):
                bindings = registry.list_bindings(organization_id)
        return {
            "available": self._semantic_runtime is not None
            and getattr(self._workflow, "start_semantic_enrichment", None) is not None,
            "mode": self._semantic_model.get("mode", "RULE_ONLY"),
            "model": self._semantic_model,
            "items": items,
            "ready_sources": sum(bool(item["ready"]) for item in items),
            "bindings": bindings,
        }

    @_invalidates_run_projection
    def start_semantic_enrichment(
        self,
        organization_id: str,
        run_ids: tuple[str, ...],
        *,
        refresh_entity_resolution: bool = False,
    ) -> dict[str, Any]:
        self._require_semantic()
        start = getattr(self._workflow, "start_semantic_enrichment", None)
        if start is None:
            raise GatewayUnavailable(
                "L2-M06-NOT-CONFIGURED", "semantic enrichment gate is not composed", 503
            )
        try:
            identifiers = tuple(UUID(item) for item in run_ids)
            outcome = (
                start(organization_id, identifiers, refresh_entity_resolution=True)
                if refresh_entity_resolution
                else start(organization_id, identifiers)
            )
        except (ValueError, WorkflowError) as exc:
            code = exc.code if isinstance(exc, WorkflowError) else "L2-M06-INVALID-RUN-ID"
            raise GatewayUnavailable(code, REASON_MESSAGES_VI.get(code, code), 422) from exc
        if self._dispatch_run is not None:
            for run_id in outcome.run_ids:
                self._dispatch_run(organization_id, run_id)
        return {
            "cohort_id": outcome.cohort_id,
            "run_ids": [str(item) for item in outcome.run_ids],
            "extended": [
                {"from_run_id": str(old), "run_id": str(new)} for old, new in outcome.extended
            ],
            "dispatched_steps": outcome.dispatched_steps,
            "outcome": outcome.outcome,
        }

    def semantic_enrichment_progress(self, organization_id: str) -> dict[str, Any]:
        runtime = self._require_semantic()
        runs: list[dict[str, Any]] = []
        effect_keys: dict[str, str] = {}
        for entry in self._m06_runs(organization_id):
            m06, nodes = entry["m06"], entry["nodes"]
            if not m06 or all(nodes[step.node_key].activation_mode == "DISABLED" for step in m06):
                continue
            if all(step.state == "PENDING" for step in m06):
                continue
            step_items = []
            for step in m06:
                node = nodes[step.node_key]
                if step.state == "SUCCEEDED" and step.semantic_effect_key:
                    effect_keys[str(step.step_run_id)] = step.semantic_effect_key
                step_items.append(
                    {
                        "step_run_id": str(step.step_run_id),
                        "asset_id": node.asset_id,
                        "asset_display_name": entry["assets"]
                        .get(node.asset_id, {})
                        .get("display_name", node.asset_id),
                        "state": step.state,
                        "attempt": step.attempt,
                        "error_code": step.terminal_reason_code,
                        "error_message": REASON_MESSAGES_VI.get(
                            str(step.terminal_reason_code or ""), step.terminal_reason_code
                        ),
                    }
                )
            runs.append(
                {
                    "run_id": str(entry["run"].run_id),
                    "source_display_name": entry["item"].get("source_display_name")
                    or entry["item"].get("source_id"),
                    "steps": step_items,
                }
            )
        effects: dict[str, Any] = {}
        if effect_keys:
            with runtime.uow_factory() as uow:
                effects = uow.store.get_many(
                    "effects", organization_id, tuple(effect_keys.values())
                )
        overall: Counter[str] = Counter()
        artifacts: Counter[str] = Counter()
        dispositions: Counter[str] = Counter()
        tiers: Counter[str] = Counter()
        model_usage: Counter[str] = Counter()
        for run_item in runs:
            summary: Counter[str] = Counter()
            for step_item in run_item["steps"]:
                effect = effects.get(effect_keys.get(step_item["step_run_id"], ""))
                result = (effect or {}).get("summary", {}) if isinstance(effect, dict) else {}
                step_item["artifacts"] = result.get("artifacts")
                step_item["by_kind"] = result.get("by_kind", {})
                step_item["by_disposition"] = result.get("by_disposition", {})
                for key, value in (result.get("by_kind") or {}).items():
                    artifacts[str(key)] += int(value)
                for key, value in (result.get("by_disposition") or {}).items():
                    dispositions[str(key)] += int(value)
                for key, value in (result.get("by_tier") or {}).items():
                    tiers[str(key)] += int(value)
                model = result.get("model") or {}
                step_item["model"] = model or None
                for key in (
                    "asked",
                    "calls",
                    "cache_hits",
                    "skipped_budget",
                    "skipped_circuit",
                    "failures",
                    "rejected_items",
                    "input_tokens",
                    "output_tokens",
                ):
                    model_usage[key] += int(model.get(key, 0) or 0)
                state = step_item["state"]
                bucket = (
                    "succeeded"
                    if state == "SUCCEEDED"
                    else "running"
                    if state == "RUNNING"
                    else "failed"
                    if state in self._M05_FAILED_STATES
                    else "not_started"
                    if state == "PENDING"
                    else "queued"
                )
                summary[bucket] += 1
                summary["steps"] += 1
            run_item["summary"] = dict(summary)
            run_item["percent"] = (
                round(summary["succeeded"] * 100 / summary["steps"], 1) if summary["steps"] else 0.0
            )
            run_item["steps"].sort(
                key=lambda item: (
                    {"RUNNING": 0, "FAILED": 1}.get(item["state"], 2),
                    str(item["asset_display_name"]).casefold(),
                )
            )
            overall.update(summary)
        if not runs:
            state = "NOT_STARTED"
        elif overall["failed"]:
            state = "RUNNING_WITH_FAILURES" if overall["running"] + overall["queued"] else "FAILED"
        elif overall["succeeded"] == overall["steps"]:
            state = "SUCCEEDED"
        elif not overall["running"] and not overall["queued"]:
            state = "WAITING_FOR_START"
        else:
            state = "RUNNING"
        return {
            "state": state,
            "percent": round(overall["succeeded"] * 100 / overall["steps"], 1)
            if overall["steps"]
            else 0.0,
            "steps": {
                key: int(overall[key])
                for key in ("steps", "succeeded", "running", "queued", "not_started", "failed")
            },
            "artifacts_by_kind": dict(artifacts),
            "artifacts_by_disposition": dict(dispositions),
            "artifacts_by_tier": dict(tiers),
            "model": {**self._semantic_model, "usage": dict(model_usage)},
            "runs": runs,
        }

    def _semantic_head_rows(self, organization_id: str) -> list[dict[str, Any]]:
        runtime = self._require_semantic()
        # Tens of thousands of head rows: concurrent cold requests wait for one load.
        with self._semantic_heads_lock, runtime.uow_factory() as uow:
            count = int(uow.store.count_collection("artifact_heads", organization_id))
            cached = self._semantic_heads.get(organization_id)
            if cached is not None and cached[0] == count:
                return cached[1]
            rows = [
                dict(item)
                for item in uow.store.list_raw_collection("artifact_heads", organization_id)
                if isinstance(item, dict)
            ]
            rows.sort(key=lambda item: (str(item.get("kind")), str(item.get("semantic_key"))))
            self._semantic_heads[organization_id] = (count, rows)
        return rows

    def semantic_enrichment_summary(self, organization_id: str) -> dict[str, Any]:
        rows = self._semantic_head_rows(organization_id)
        by_key: Counter[str] = Counter()
        for row in rows:
            key = str(row.get("semantic_key") or "")
            parts = key.split(".")
            family = ".".join(parts[:2]) if key.startswith(("document.", "relation.")) else key
            by_key[family] += 1
        policy: dict[str, Any] | None = None
        registry = self._semantic_registry
        if registry is not None:
            with suppress(Exception):
                binding = registry.current("policy", organization_id)
                if binding is not None:
                    document = registry.document("policy", organization_id, binding.checksum)
                    policy = {
                        "object_id": binding.object_id,
                        "version": binding.version,
                        "checksum": binding.checksum,
                        "rule_pack": document.get("rule_pack"),
                        "topics": [item["code"] for item in document.get("topics", ())],
                        "claims": [item["predicate"] for item in document.get("claims", ())],
                        "document_types": [
                            item["code"] for item in document.get("document_types", ())
                        ],
                        "first_response_sla": document.get("first_response_sla", {}).get(
                            "threshold_minutes"
                        ),
                    }
        return {
            "artifacts": len(rows),
            "by_kind": dict(Counter(str(row.get("kind")) for row in rows)),
            "by_disposition": dict(Counter(str(row.get("disposition")) for row in rows)),
            "by_kind_disposition": dict(
                Counter(f"{row.get('kind')}:{row.get('disposition')}" for row in rows)
            ),
            "by_semantic_key": dict(by_key.most_common()),
            "by_tier": dict(Counter(str(row.get("tier") or "UNKNOWN") for row in rows)),
            "model": self._semantic_model,
            "policy": policy,
        }

    def semantic_enrichment_artifacts(
        self,
        organization_id: str,
        *,
        kind: str | None = None,
        disposition: str | None = None,
        key_prefix: str | None = None,
        subject_id: str | None = None,
        offset: int = 0,
        limit: int = 25,
    ) -> dict[str, Any]:
        runtime = self._require_semantic()
        rows = self._semantic_head_rows(organization_id)
        selected = [
            row
            for row in rows
            if (kind is None or row.get("kind") == kind)
            and (disposition is None or row.get("disposition") == disposition)
            and (key_prefix is None or str(row.get("semantic_key", "")).startswith(key_prefix))
        ]
        if subject_id is not None:
            # Subject filtering needs the artifact body; bounded by the filtered set.
            with runtime.uow_factory() as uow:
                bodies = uow.store.get_many(
                    "artifacts", organization_id, tuple(str(row["artifact_id"]) for row in selected)
                )
            selected = [
                row
                for row in selected
                if self._semantic_subject_id(bodies.get(str(row["artifact_id"]))) == subject_id
                or self._semantic_object_id(bodies.get(str(row["artifact_id"]))) == subject_id
            ]
        window = selected[offset : offset + limit]
        items = self._semantic_load(organization_id, [str(row["artifact_id"]) for row in window])
        return {
            "items": items,
            "total": len(selected),
            "next_offset": offset + limit if offset + limit < len(selected) else None,
        }

    def _semantic_load(self, organization_id: str, artifact_ids: list[str]) -> list[dict[str, Any]]:
        """Artifact projections (body + payload) in the order asked, one round trip each."""
        unique = list(dict.fromkeys(artifact_ids))
        if not unique:
            return []
        runtime = self._require_semantic()
        with runtime.uow_factory() as uow:
            bodies = uow.store.get_many("artifacts", organization_id, tuple(unique))
            payload_ids: list[str] = []
            for value in bodies.values():
                artifact = self._semantic_body(value).get("artifact", {})
                payload = artifact.get("payload") or {}
                if payload.get("payload_checksum"):
                    payload_ids.append(str(payload["payload_checksum"]))
            payloads = (
                uow.store.get_many("payloads", organization_id, tuple(payload_ids))
                if payload_ids
                else {}
            )
        return [
            self._semantic_projection(organization_id, self._semantic_body(bodies[item]), payloads)
            for item in unique
            if bodies.get(item) is not None
        ]

    # -- enriched profiles -------------------------------------------------
    def _semantic_file_map(self, organization_id: str) -> tuple[dict[str, str], dict[str, str]]:
        """(M04 batch id -> asset id, asset id -> file name) over the latest runs."""
        entries = self._m06_runs(organization_id)
        key = tuple(sorted(str(entry["run"].run_id) for entry in entries))
        cached = self._semantic_files.get(organization_id)
        if cached is not None and cached[0] == key:
            return cached[1], cached[2]
        batches: dict[str, str] = {}
        names: dict[str, str] = {}
        run_ids = tuple(entry["run"].run_id for entry in entries)
        with self._read_uow() as uow:
            steps_by_run = uow.store.list_steps_for_runs(organization_id, run_ids)
        for entry in entries:
            nodes = entry["nodes"]
            for step in steps_by_run.get(entry["run"].run_id, ()):
                node = nodes.get(step.node_key)
                if node is None or node.target_module != "L2-M04":
                    continue
                for artifact in step.output_artifacts:
                    batches[str(artifact.artifact_id)] = str(node.asset_id)
            for asset_id, asset in entry["assets"].items():
                name = str(asset.get("display_name") or asset_id)
                if name.lower().endswith(".pdf"):
                    names[str(asset_id)] = name
        self._semantic_files[organization_id] = (key, batches, names)
        return batches, names

    def _semantic_head_index(self, organization_id: str) -> semantic_profiles.HeadIndex:
        rows = self._semantic_head_rows(organization_id)
        batches, _ = self._semantic_file_map(organization_id)
        # One builder at a time: concurrent cold requests must not each download the bodies.
        with self._semantic_index_lock:
            cached = self._semantic_index.get(organization_id)
            if cached is not None and cached.count == len(rows):
                return cached
            missing = [row for row in rows if "subject_id" not in row]
            if missing:
                batches = dict(batches)
                self._fill_semantic_head_columns(organization_id, missing, batches)
            built = semantic_profiles.build_head_index(rows, batches, len(rows))
            self._semantic_index[organization_id] = built
        return built

    def _fill_semantic_head_columns(
        self, organization_id: str, rows: list[dict[str, Any]], batches: dict[str, str]
    ) -> None:
        """Heads written before the index columns existed: derive them from the bodies.

        Artifact bodies are immutable, so each one is read once per process even when new
        heads make the head list reload.
        """
        index = self._explorer_index(organization_id)
        assets_by_checksum = (
            {}
            if index is None
            else {
                member.output_checksum: str(member.asset_id)
                for member in index.members.values()
                if member.asset_id is not None
            }
        )
        runtime = self._require_semantic()
        for row in rows:
            artifact_id = str(row["artifact_id"])
            if artifact_id not in self._semantic_head_columns:
                stored = self._derived.get("m06-head-columns", organization_id, artifact_id)
                if isinstance(stored, list) and len(stored) == 3:
                    self._semantic_head_columns[artifact_id] = (stored[0], stored[1], stored[2])
        pending = [
            str(row["artifact_id"])
            for row in rows
            if str(row["artifact_id"]) not in self._semantic_head_columns
        ]
        derived: dict[str, Any] = {}
        for start in range(0, len(pending), 2_000):
            chunk = pending[start : start + 2_000]
            with runtime.uow_factory() as uow:
                bodies = uow.store.get_many("artifacts", organization_id, tuple(chunk))
            for artifact_id in chunk:
                body = bodies.get(artifact_id)
                if body is None:
                    continue
                artifact = self._semantic_body(body).get("artifact", {})
                subject = (artifact.get("subject") or {}).get("reference", {})
                self._semantic_head_columns[artifact_id] = (
                    subject.get("object_id"),
                    self._semantic_object_id(body)
                    or (artifact.get("linked_entity") or {}).get("object_id"),
                    str(subject.get("checksum")),
                )
                derived[artifact_id] = list(self._semantic_head_columns[artifact_id])
        self._derived.put_many("m06-head-columns", organization_id, derived)
        for row in rows:
            subject_id, object_id, checksum = self._semantic_head_columns.get(
                str(row["artifact_id"]), (None, None, "")
            )
            row["subject_id"] = subject_id
            row["object_id"] = object_id
            asset = assets_by_checksum.get(checksum)
            if asset is not None and "source_batch_id" not in row:
                row["source_batch_id"] = f"asset:{asset}"
                batches[f"asset:{asset}"] = asset

    def _explorer_index(self, organization_id: str) -> Any:
        explorer = self._explorer
        if explorer is None:
            return None
        return explorer._index(organization_id)

    def semantic_profile_search(self, organization_id: str, query: str) -> dict[str, Any]:
        self._require_semantic()
        _, names = self._semantic_file_map(organization_id)
        index = self._explorer_index(organization_id)
        return {
            "items": semantic_profiles.search(index, names, query),
            "explorer_ready": index is not None,
        }

    def semantic_entity_profile(self, organization_id: str, entity_id: str) -> dict[str, Any]:
        self._require_semantic()
        index = self._explorer_index(organization_id)
        if index is None:
            raise GatewayUnavailable(
                "L2-M05-EXPLORER-NOT-READY",
                "Chỉ mục thực thể M05 đang được dựng, hãy thử lại sau ít phút.",
                409,
            )
        heads = self._semantic_head_index(organization_id)
        _, names = self._semantic_file_map(organization_id)
        profile = semantic_profiles.entity_profile(
            index,
            entity_id,
            heads,
            lambda ids: self._semantic_load(organization_id, ids),
            names,
        )
        if profile is None:
            raise GatewayUnavailable("L2-M06-PROFILE-NOT-FOUND", "Không tìm thấy thực thể.", 404)
        return profile

    def semantic_document_profile(self, organization_id: str, asset_id: str) -> dict[str, Any]:
        self._require_semantic()
        heads = self._semantic_head_index(organization_id)
        _, names = self._semantic_file_map(organization_id)
        profile = semantic_profiles.document_profile(
            self._explorer_index(organization_id),
            asset_id,
            heads,
            lambda ids: self._semantic_load(organization_id, ids),
            names,
        )
        if profile is None:
            raise GatewayUnavailable("L2-M06-PROFILE-NOT-FOUND", "Không tìm thấy tài liệu.", 404)
        return profile

    @staticmethod
    def _semantic_body(value: Any) -> dict[str, Any]:
        if value is None:
            return {}
        if hasattr(value, "model_dump"):
            return dict(value.model_dump(mode="json"))
        return dict(value)

    def _semantic_subject_id(self, value: Any) -> str | None:
        artifact = self._semantic_body(value).get("artifact", {})
        found = (artifact.get("subject") or {}).get("reference", {}).get("object_id")
        return None if found is None else str(found)

    def _semantic_object_id(self, value: Any) -> str | None:
        artifact = self._semantic_body(value).get("artifact", {})
        found = ((artifact.get("object_subject") or {}).get("reference") or {}).get("object_id")
        return None if found is None else str(found)

    def _semantic_label(self, organization_id: str, reference: dict[str, Any]) -> str | None:
        explorer = self._explorer
        if explorer is None or not reference:
            return None
        index = explorer._indexes.get(organization_id)
        if index is None:
            return None
        object_id = str(reference.get("object_id"))
        if reference.get("owner") == "L2-M05" and reference.get("kind") == "ENTITY_SNAPSHOT":
            entity = index.entities.get(object_id)
            return None if entity is None else entity.title
        if reference.get("owner") == "L2-M05" and reference.get("kind") == "ENTITY_MEMBER":
            member = index.members.get(object_id)
            if member is None:
                return None
            return next(iter(member.values.values()), None)
        if reference.get("owner") == "L2-M04":
            checksum = reference.get("checksum")
            for member in index.members.values():
                if member.output_checksum == checksum and member.asset_id in index.assets:
                    return index.assets[str(member.asset_id)].display_name
        if reference.get("kind") == "POLICY_REFERENCE":
            return object_id
        return None

    def _semantic_projection(
        self, organization_id: str, body: dict[str, Any], payloads: dict[str, Any]
    ) -> dict[str, Any]:
        artifact = body.get("artifact", {})
        reference = body.get("reference", {})
        payload = artifact.get("payload") or {}
        stored = payloads.get(str(payload.get("payload_checksum") or ""))
        subject = (artifact.get("subject") or {}).get("reference", {})
        object_subject = (artifact.get("object_subject") or {}).get("reference") or {}
        linked = artifact.get("linked_entity") or {}
        confidence = artifact.get("confidence") or {}
        disposition = artifact.get("disposition") or {}
        return {
            "artifact_id": artifact.get("artifact_id"),
            "logical_id": artifact.get("logical_id"),
            "version": artifact.get("version"),
            "kind": artifact.get("artifact_kind"),
            "semantic_key": artifact.get("semantic_key"),
            "disposition": reference.get("disposition") or disposition.get("state"),
            "reason_codes": disposition.get("reason_codes", []),
            "score_bp": confidence.get("decision_score_bp"),
            "calibration_state": confidence.get("calibration_state"),
            "subject": {
                "kind": (artifact.get("subject") or {}).get("kind"),
                "owner": subject.get("owner"),
                "object_kind": subject.get("kind"),
                "object_id": subject.get("object_id"),
                "label": self._semantic_label(organization_id, subject),
            },
            "object": (
                {
                    "owner": object_subject.get("owner"),
                    "object_kind": object_subject.get("kind"),
                    "object_id": object_subject.get("object_id"),
                    "label": self._semantic_label(organization_id, object_subject),
                }
                if object_subject
                else None
            ),
            "linked_entity": (
                {
                    "object_id": linked.get("object_id"),
                    "label": self._semantic_label(organization_id, linked),
                }
                if linked
                else None
            ),
            "value": (stored or {}).get("value") if isinstance(stored, dict) else None,
            "processors": (
                ((stored or {}).get("value") or {}).get("processors")
                if isinstance(stored, dict) and isinstance(stored.get("value"), dict)
                else None
            ),
            "details": {
                key: artifact.get(key)
                for key in (
                    "metadata_type",
                    "value_state",
                    "datatype",
                    "derivation_formula",
                    "mention_type",
                    "link_state",
                    "predicate",
                    "polarity",
                    "modality",
                    "relation_type",
                    "conclusion_code",
                )
                if artifact.get(key) is not None
            },
            "evidence": [
                {
                    "owner": (item.get("evidence") or {}).get("owner"),
                    "kind": (item.get("evidence") or {}).get("kind"),
                    "object_id": (item.get("evidence") or {}).get("object_id"),
                    "support_role": item.get("support_role"),
                }
                for item in artifact.get("evidence", [])[:8]
            ],
            "evidence_count": len(artifact.get("evidence", [])),
            "created_at": artifact.get("created_at"),
        }

    @_invalidates_run_projection
    def start_entity_resolution(
        self,
        organization_id: str,
        run_ids: tuple[str, ...],
    ) -> dict[str, Any]:
        try:
            outcome = self._workflow.start_entity_resolution(
                organization_id, tuple(UUID(item) for item in run_ids)
            )
        except (ValueError, WorkflowError) as exc:
            code = exc.code if isinstance(exc, WorkflowError) else "L2-M05-INVALID-RUN-ID"
            raise GatewayUnavailable(code, str(code), 422) from exc
        if self._dispatch_run is not None:
            # The application use case has already created M05 intents.  This callback
            # flushes the durable outbox; its ordinary dispatch pass cannot reopen the gate.
            for run_id in outcome.run_ids:
                self._dispatch_run(organization_id, run_id)
        return {
            "cohort_id": outcome.cohort_id,
            "run_ids": [str(item) for item in outcome.run_ids],
            "dispatched_steps": outcome.dispatched_steps,
            "outcome": outcome.outcome,
        }

    def run(self, organization_id: str, run_id: str) -> dict[str, Any]:
        with self._read_uow() as uow:
            run = uow.store.get_run(organization_id, UUID(run_id))
            if run is None:
                raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", "Layer 2 run was not found", 404)
            lineage_runs = uow.store.list_lineage(organization_id, run.root_run_id)
        lineage = self._annotate_lineages(self._project_runs(organization_id, lineage_runs))
        return next(item for item in lineage if item["run_id"] == run_id)

    def steps(
        self,
        organization_id: str,
        run_id: str,
        *,
        include_outputs: bool = True,
    ) -> list[dict[str, Any]]:
        with self._read_uow() as uow:
            run = uow.store.get_run(organization_id, UUID(run_id))
            if run is None:
                raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", "Layer 2 run was not found", 404)
            snapshot = uow.store.get_snapshot(organization_id, run.snapshot_id)
            if snapshot is None:
                raise GatewayUnavailable(
                    "MANAGEMENT_DEPENDENCY_FAILED", "workflow snapshot is unavailable", 503
                )
            steps = uow.store.list_steps(organization_id, run.run_id)
            read_stamps = getattr(uow.store, "step_timestamps", None)
            stamps: dict[Any, Any] = (
                read_stamps(organization_id, run.run_id) if callable(read_stamps) else {}
            )
        nodes = {node.node_key: node for node in snapshot.nodes}
        step_by_node = {step.node_key: step for step in steps}
        if include_outputs:
            self._prime_normalization_references(
                organization_id,
                [artifact for step in steps for artifact in step.output_artifacts],
            )
        predecessors: dict[str, list[str]] = defaultdict(list)
        for edge in snapshot.edges:
            predecessors[edge.successor].append(edge.predecessor)
        asset_context = self._asset_context(organization_id, snapshot)
        projected: list[dict[str, Any]] = []
        for step in steps:
            node = nodes[step.node_key]
            updated_at = stamps.get(step.step_run_id)
            upstream = [
                artifact
                for predecessor in predecessors.get(step.node_key, [])
                for artifact in step_by_node[predecessor].output_artifacts
            ]
            outputs = (
                [
                    self._artifact_projection(
                        organization_id,
                        artifact,
                        run_id=str(run.run_id),
                        manifest_id=str(snapshot.read_reference.manifest_id),
                        manifest_version=snapshot.read_reference.manifest_version,
                        asset_id=node.asset_id,
                        asset_display_name=asset_context[node.asset_id]["display_name"],
                        module_owner=node.target_module,
                        step_run_id=str(step.step_run_id),
                        upstream=upstream,
                    )
                    for artifact in step.output_artifacts
                ]
                if include_outputs
                else []
            )
            projected.append(
                {
                    "step_run_id": str(step.step_run_id),
                    "node_key": step.node_key,
                    "asset_id": node.asset_id,
                    "asset_display_name": asset_context[node.asset_id]["display_name"],
                    "module_owner": node.target_module,
                    "operation": node.operation,
                    "activation_mode": node.activation_mode,
                    "pipeline_order": self._pipeline_order(node.target_module),
                    "state": step.state,
                    "attempt": step.attempt,
                    "fencing_token": step.fencing_token,
                    "checkpoint_reference_id": (
                        str(step.checkpoint_reference_id) if step.checkpoint_reference_id else None
                    ),
                    "effect_receipt_id": step.effect_receipt_id,
                    "output_count": len(step.output_artifacts),
                    "outputs": outputs,
                    "dependency_node_keys": sorted(predecessors.get(step.node_key, [])),
                    "safe_error_code": getattr(step, "terminal_reason_code", None),
                    "safe_error_message": REASON_MESSAGES_VI.get(
                        str(getattr(step, "terminal_reason_code", "")),
                        getattr(step, "terminal_reason_code", None),
                    ),
                    "blocked_by_step_run_id": (
                        str(getattr(step, "blocked_by_step_run_id", None))
                        if getattr(step, "blocked_by_step_run_id", None)
                        else None
                    ),
                    # M01 persists only the last transition time of a step: no start.
                    "started_at": None,
                    "updated_at": updated_at.isoformat() if updated_at else None,
                    "finished_at": (
                        updated_at.isoformat()
                        if updated_at and step.state in _TERMINAL_STEP_STATES
                        else None
                    ),
                    "duration_seconds": None,
                }
            )
        return sorted(
            projected,
            key=lambda item: (
                str(item["asset_display_name"]).casefold(),
                int(item["pipeline_order"]),
                str(item["node_key"]),
            ),
        )

    @staticmethod
    def _cursor_page(
        items: list[dict[str, Any]], *, cursor: str | None, limit: int
    ) -> tuple[list[dict[str, Any]], str | None]:
        try:
            offset = int(cursor) if cursor is not None else 0
        except ValueError as error:
            raise GatewayUnavailable("MANAGEMENT_CURSOR_INVALID", "invalid cursor", 422) from error
        if offset < 0:
            raise GatewayUnavailable("MANAGEMENT_CURSOR_INVALID", "invalid cursor", 422)
        page = items[offset : offset + limit]
        next_offset = offset + len(page)
        return page, str(next_offset) if next_offset < len(items) else None

    def step_page(
        self,
        organization_id: str,
        run_id: str,
        *,
        cursor: str | None,
        limit: int,
        module: str | None = None,
        state: str | None = None,
        asset_id: str | None = None,
    ) -> tuple[list[dict[str, Any]], str | None]:
        items = self.steps(organization_id, run_id, include_outputs=False)
        filtered = [
            item
            for item in items
            if (module is None or item["module_owner"] == module)
            and (state is None or item["state"] == state)
            and (asset_id is None or item["asset_id"] == asset_id)
        ]
        return self._cursor_page(filtered, cursor=cursor, limit=limit)

    def asset_page(
        self,
        organization_id: str,
        run_id: str,
        *,
        cursor: str | None,
        limit: int,
        state: str | None = None,
        module: str | None = None,
    ) -> tuple[list[dict[str, Any]], str | None]:
        items = self.assets(organization_id, run_id)
        filtered = [
            item
            for item in items
            if (state is None or item["branch_status"] == state)
            and (
                module is None
                or module in item["step_states"]
                or item["current_or_failed_module"] == module
            )
        ]
        return self._cursor_page(filtered, cursor=cursor, limit=limit)

    def output_page(
        self,
        organization_id: str,
        run_id: str,
        *,
        cursor: str | None,
        limit: int,
        module: str | None = None,
        asset_id: str | None = None,
    ) -> tuple[list[dict[str, Any]], str | None]:
        with self._read_uow() as uow:
            run = uow.store.get_run(organization_id, UUID(run_id))
            if run is None:
                raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", "Layer 2 run was not found", 404)
            snapshot = uow.store.get_snapshot(organization_id, run.snapshot_id)
            if snapshot is None:
                raise GatewayUnavailable(
                    "MANAGEMENT_DEPENDENCY_FAILED", "workflow snapshot is unavailable", 503
                )
            nodes = {node.node_key: node for node in snapshot.nodes}
            steps = uow.store.list_steps(organization_id, run.run_id)
            step_by_node = {step.node_key: step for step in steps}
            predecessors: dict[str, list[str]] = defaultdict(list)
            for edge in snapshot.edges:
                predecessors[edge.successor].append(edge.predecessor)
            lineage = uow.store.list_lineage(organization_id, run.root_run_id)
        asset_context = self._asset_context(organization_id, snapshot)
        candidates = [
            (step, nodes[step.node_key], artifact)
            for step in steps
            if step.node_key in nodes
            for artifact in step.output_artifacts
            if (module is None or nodes[step.node_key].target_module == module)
            and (asset_id is None or nodes[step.node_key].asset_id == asset_id)
        ]
        candidates.sort(
            key=lambda item: (
                asset_context[item[1].asset_id]["display_name"].casefold(),
                self._pipeline_order(item[1].target_module),
                str(item[2].artifact_id),
            )
        )
        try:
            offset = int(cursor) if cursor is not None else 0
        except ValueError as error:
            raise GatewayUnavailable("MANAGEMENT_CURSOR_INVALID", "invalid cursor", 422) from error
        if offset < 0:
            raise GatewayUnavailable("MANAGEMENT_CURSOR_INVALID", "invalid cursor", 422)
        selected = candidates[offset : offset + limit]
        is_current = not any(item.replay_of_run_id == run.run_id for item in lineage)
        self._prime_normalization_references(
            organization_id, [artifact for _, _, artifact in selected]
        )
        items = []
        for step, node, artifact in selected:
            upstream = [
                upstream_artifact
                for predecessor in predecessors.get(step.node_key, [])
                for upstream_artifact in step_by_node[predecessor].output_artifacts
            ]
            projected = self._artifact_projection(
                organization_id,
                artifact,
                run_id=str(run.run_id),
                manifest_id=str(snapshot.read_reference.manifest_id),
                manifest_version=snapshot.read_reference.manifest_version,
                asset_id=node.asset_id,
                asset_display_name=asset_context[node.asset_id]["display_name"],
                module_owner=node.target_module,
                step_run_id=str(step.step_run_id),
                upstream=upstream,
            )
            items.append(
                {
                    **projected,
                    "is_current_attempt": is_current,
                    "history_status": "CURRENT" if is_current else "HISTORICAL",
                }
            )
        next_offset = offset + len(selected)
        return items, str(next_offset) if next_offset < len(candidates) else None

    def assets(self, organization_id: str, run_id: str) -> list[dict[str, Any]]:
        with self._read_uow() as uow:
            run = uow.store.get_run(organization_id, UUID(run_id))
            if run is None:
                raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", "Layer 2 run was not found", 404)
            snapshot = uow.store.get_snapshot(organization_id, run.snapshot_id)
            if snapshot is None:
                return []
            steps = {
                step.node_key: step for step in uow.store.list_steps(organization_id, run.run_id)
            }
        context = self._asset_context(organization_id, snapshot)
        results: list[dict[str, Any]] = []
        for asset in snapshot.assets:
            nodes = [node for node in snapshot.nodes if node.asset_id == asset.asset_id]
            route = next(node.target_module for node in nodes if node.node_key.endswith(":read"))
            asset_steps = [steps[node.node_key] for node in nodes]
            states = [step.state for step in asset_steps]
            outputs = [
                (node.target_module, artifact)
                for node in nodes
                for artifact in steps[node.node_key].output_artifacts
            ]
            branch_status = self._branch_status(states)
            results.append(
                {
                    "asset_id": asset.asset_id,
                    "display_name": context[asset.asset_id]["display_name"],
                    "provider_asset_id": asset.provider_asset_id,
                    "safe_provider_path": context[asset.asset_id]["safe_provider_path"],
                    "source_display_name": context[asset.asset_id]["source_display_name"],
                    "data_kind": asset.data_kind,
                    "mime_type": asset.mime_type,
                    "provider_version": asset.provider_version,
                    "checksum": asset.checksum,
                    "size": asset.size,
                    "route": route,
                    "route_label": "MongoDB → M02" if route == "L2-M02" else "Tài liệu → M03",
                    "branch_status": branch_status,
                    "current_or_failed_module": next(
                        (
                            node.target_module
                            for node in nodes
                            if steps[node.node_key].state
                            in {
                                "READY",
                                "DISPATCHED",
                                "RUNNING",
                                "RETRY_WAIT",
                                "FAILED",
                                "QUARANTINED",
                            }
                        ),
                        None,
                    ),
                    "step_states": {
                        node.target_module: steps[node.node_key].state for node in nodes
                    },
                    "step_summary": [
                        {
                            "step_run_id": str(steps[node.node_key].step_run_id),
                            "module_owner": node.target_module,
                            "operation": node.operation,
                            "state": steps[node.node_key].state,
                            "output_count": len(steps[node.node_key].output_artifacts),
                        }
                        for node in sorted(
                            nodes, key=lambda item: self._pipeline_order(item.target_module)
                        )
                    ],
                    "output_count": len(outputs),
                    "normalized_output_count": sum(module == "L2-M04" for module, _ in outputs),
                    "entity_output_count": sum(module == "L2-M05" for module, _ in outputs),
                }
            )
        return sorted(results, key=lambda item: str(item["display_name"]).casefold())

    def outputs(self, organization_id: str, run_id: str) -> list[dict[str, Any]]:
        current = self.run(organization_id, run_id)
        return [
            {
                **output,
                "is_current_attempt": bool(current.get("is_latest_attempt")),
                "history_status": ("CURRENT" if current.get("is_latest_attempt") else "HISTORICAL"),
            }
            for step in self.steps(organization_id, run_id)
            for output in step["outputs"]
        ]

    @_invalidates_run_projection
    def process_manifest(self, organization_id: str, manifest_id: str) -> dict[str, Any]:
        payload = self._layer1.publication_event(manifest_id, organization_id)
        self._celery.send_task(
            CONSUME_MANIFEST_TASK,
            args=[payload.decode("utf-8")],
            queue=M01_QUEUE,
            ignore_result=True,
        )
        return {
            "manifest_id": manifest_id,
            "state": "QUEUED",
            "message": "\u0110\u00e3 x\u1ebfp h\u00e0ng x\u1eed l\u00fd b\u1eb1ng Layer 2 qua M01.",
        }

    @_invalidates_run_projection
    def control(
        self,
        organization_id: str,
        run_id: str,
        action: str,
        actor_id: str,
    ) -> dict[str, Any]:
        with self._workflow.uow_factory() as uow:
            current = uow.store.get_run(organization_id, UUID(run_id))
            lineage = (
                ()
                if current is None
                else uow.store.list_lineage(organization_id, current.root_run_id)
            )
        if current is None:
            raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", "Layer 2 run was not found", 404)
        referenced = {
            item.replay_of_run_id for item in lineage if item.replay_of_run_id is not None
        }
        leaves = [item for item in lineage if item.run_id not in referenced]
        if leaves:
            current = max(leaves, key=lambda item: str(item.run_id))
        command = WorkflowControlCommandV1(
            command_id=uuid4(),
            organization_id=organization_id,
            run_id=current.run_id,
            action="REPLAY" if action in {"retry", "restart"} else "CANCEL",
            expected_revision=current.revision,
            actor_id=actor_id,
            reason_code=(
                "L2-M01-OPERATOR-FRESH-RESTART"
                if action == "restart"
                else "L2-M01-OPERATOR-REQUEST"
            ),
            requested_at=datetime.now(UTC),
            correlation=CorrelationV1(correlation_id=uuid4()),
        )
        outcome = self._workflow.control_run(command)
        if action in {"retry", "restart"} and self._dispatch_run is not None:
            self._dispatch_run(organization_id, outcome.outcome_run_id)
        return {
            "run_id": str(outcome.outcome_run_id),
            "state": "QUEUED" if action in {"retry", "restart"} else "CANCELLED",
            "revision": outcome.resulting_revision,
            "restart_mode": (
                "FROM_SCRATCH"
                if action == "restart"
                else "REUSE_COMMITTED"
                if action == "retry"
                else None
            ),
        }

    @_invalidates_run_projection
    def delete_process(
        self,
        organization_id: str,
        run_id: str,
        actor_id: str,
    ) -> dict[str, Any]:
        try:
            with self._workflow.uow_factory() as uow:
                selected = uow.store.get_run(organization_id, UUID(run_id))
                if selected is None:
                    raise KeyError(run_id)
                lineage_run_ids = tuple(
                    str(item.run_id)
                    for item in uow.store.list_lineage(organization_id, selected.root_run_id)
                )
            root_run_id, deleted_attempts = self._workflow.delete_process(
                organization_id, UUID(run_id)
            )
        except (KeyError, ValueError):
            raise GatewayUnavailable(
                "MANAGEMENT_NOT_FOUND", "Layer 2 process was not found", 404
            ) from None
        deleted_observations = 0
        if self._policy_registry is not None:
            deleted_observations = int(
                self._policy_registry.delete_observations(organization_id, lineage_run_ids)
            )
        return {
            "root_run_id": str(root_run_id),
            "deleted_attempts": deleted_attempts,
            "deleted_normalization_observations": deleted_observations,
            "state": "DELETED",
            "deleted_by": actor_id,
        }

    def entities(
        self, organization_id: str, *, limit: int = 100, include_history: bool = False
    ) -> list[dict[str, Any]]:
        """Current canonical entities (read model over every M05 output)."""
        del include_history  # snapshots are superseded in place; heads are current
        page = self._require_explorer().entities(
            organization_id, entity_type=None, query=None, facet=None, offset=0, limit=limit
        )
        return [
            {
                "projection_kind": "CANONICAL_ENTITY",
                "entity_version": item["version"],
                "linked_record_count": item["member_count"],
                "history_status": "CURRENT",
                **item,
            }
            for item in page["items"]
        ]

    def entity(self, organization_id: str, entity_id: str) -> dict[str, Any]:
        return {
            "projection_kind": "CANONICAL_ENTITY",
            **self.entity_explorer_entity(organization_id, entity_id),
        }

    def entity_versions(self, organization_id: str, entity_id: str) -> list[dict[str, Any]]:
        return [self.entity(organization_id, entity_id)]

    @staticmethod
    def _pipeline_order(module_owner: str) -> int:
        return {
            "L2-M02": 10,
            "L2-M03": 10,
            "L2-M04": 20,
            "L2-M05": 30,
            "L2-M06": 40,
            "L2-M07": 50,
            "L2-M08": 60,
        }.get(module_owner, 99)

    @staticmethod
    def _branch_status(states: list[str]) -> str:
        for state in ("FAILED", "QUARANTINED", "RUNNING", "DISPATCHED", "RETRY_WAIT", "READY"):
            if state in states:
                return state
        if states and all(state in {"SUCCEEDED", "SKIPPED"} for state in states):
            return "SUCCEEDED"
        if "CANCELLED" in states:
            return "CANCELLED"
        return "PENDING"

    def _source_projection(self, organization_id: str, source_id: str | None) -> dict[str, Any]:
        if not source_id:
            return {}
        # Failures are not cached: the computation raises and the view degrades to no name.
        with suppress(Exception):
            return self._source_cache.get_or_compute(
                (organization_id, source_id),
                lambda: self._layer1.source(source_id, organization_id),
            )
        return {}

    def _asset_context(self, organization_id: str, snapshot: Any) -> dict[str, dict[str, str]]:
        source = self._source_projection(organization_id, str(snapshot.read_reference.source_id))
        source_assets = {
            str(item.get("asset_id")): item
            for item in source.get("assets", [])
            if isinstance(item, dict) and item.get("asset_id")
        }
        result: dict[str, dict[str, str]] = {}
        for asset in snapshot.assets:
            published = source_assets.get(asset.asset_id, {})
            metadata = published.get("technical_metadata", {})
            if not isinstance(metadata, dict):
                metadata = {}
            display_name = next(
                (
                    str(value)
                    for value in (
                        published.get("display_name"),
                        published.get("name"),
                        metadata.get("name"),
                        metadata.get("path"),
                        published.get("identity"),
                        asset.provider_asset_id,
                    )
                    if value
                ),
                asset.asset_id,
            )
            result[asset.asset_id] = {
                "display_name": display_name,
                "safe_provider_path": str(metadata.get("path") or asset.provider_asset_id),
                "source_display_name": str(
                    source.get("display_name") or snapshot.read_reference.source_id
                ),
            }
        # Run-level nodes (the M08 quality gate) belong to no single asset.
        result[""] = {
            "display_name": "Toàn bộ run (kiểm định M08)",
            "safe_provider_path": "",
            "source_display_name": str(
                source.get("display_name") or snapshot.read_reference.source_id
            ),
        }
        return result

    def _artifact_projection(
        self,
        organization_id: str,
        artifact: ImmutableArtifactReferenceV1,
        *,
        run_id: str,
        manifest_id: str,
        manifest_version: int,
        asset_id: str,
        asset_display_name: str,
        module_owner: str,
        step_run_id: str,
        upstream: list[ImmutableArtifactReferenceV1],
    ) -> dict[str, Any]:
        projected: dict[str, Any] = {
            **artifact.model_dump(mode="json"),
            "run_id": run_id,
            "manifest_id": manifest_id,
            "manifest_version": manifest_version,
            "asset_id": asset_id,
            "asset_display_name": asset_display_name,
            "step_run_id": step_run_id,
            "module_owner": module_owner,
            "upstream_artifact_ids": [str(item.artifact_id) for item in upstream],
            "item_count": None,
            "created_at": None,
            "resolution": None,
            "decision_summary": None,
        }
        if artifact.artifact_kind == "NORMALIZATION_BATCH" and self._normalization_resolver:
            with suppress(Exception):
                reference = self._resolve_reference(organization_id, artifact)
                projected["item_count"] = reference.output_count
        if artifact.artifact_kind == "ENTITY_RESOLUTION_BATCH" and self._entity_batch_reader:
            # Sealed batches are immutable: summarize each once.  Steps and
            # outputs are listed every few seconds; re-reading thousands of
            # decisions and snapshots per poll made the run pages slow.
            cached = None
            with suppress(Exception):
                cached = self._m05_batch_summary(organization_id, artifact)
            if cached is not None:
                projected["item_count"] = cached["snapshot_count"]
                projected["decision_summary"] = cached["decision_summary"]
                projected["resolution"] = cached["resolution"]
        return projected

    def _m05_batch_summary(
        self, organization_id: str, artifact: ImmutableArtifactReferenceV1
    ) -> dict[str, Any]:
        """Summary of a sealed (immutable) M05 batch, computed once and kept on disk."""
        key = f"{artifact.artifact_id}:{artifact.checksum_sha256}"
        cached = self._derived.get("m05-batch-summary", organization_id, key)
        if isinstance(cached, dict):
            return cached
        summary = self._summarize_m05_batch(organization_id, artifact)
        self._derived.put_many("m05-batch-summary", organization_id, {key: summary})
        return summary

    def _summarize_m05_batch(
        self, organization_id: str, artifact: ImmutableArtifactReferenceV1
    ) -> dict[str, Any]:
        reader = cast(
            Callable[[EntityResolutionBatchReadRequestV1], Any], self._entity_batch_reader
        )
        cursor: str | None = None
        zones: defaultdict[str, int] = defaultdict(int)
        reasons: defaultdict[str, int] = defaultdict(int)
        hard_conflicts = decisions = snapshots = relations = 0
        while True:
            page = reader(
                EntityResolutionBatchReadRequestV1(
                    organization_id=organization_id,
                    consumer_module="L5-MANAGEMENT",
                    batch_id=artifact.artifact_id,
                    root_checksum=artifact.checksum_sha256,
                    cursor=cursor,
                    page_size=500,
                )
            )
            snapshots += len(page.snapshots)
            relations += len(page.relations)
            for decision in page.decisions:
                decisions += 1
                zones[str(decision.decision_zone)] += 1
                for code in decision.reason_codes:
                    reasons[str(code)] += 1
                hard_conflicts += sum(str(item.severity) == "FATAL" for item in decision.conflicts)
            cursor = getattr(page, "next_cursor", None)
            if cursor is None:
                break
        deterministic = sum(
            count for code, count in reasons.items() if code.startswith("DETERMINISTIC_")
        )
        return {
            "snapshot_count": snapshots,
            "decision_summary": {
                "AUTO_LINK": zones["AUTO_LINK"],
                "NEEDS_REVIEW": zones["NEEDS_REVIEW"],
                "NO_LINK": zones["NO_LINK"],
                "hard_conflicts": hard_conflicts,
                "decision_count": decisions,
                "deterministic_links": deterministic,
                "relation_count": relations,
            },
            "resolution": {
                # Deterministic links on trusted identifiers / exact typed
                # references; everything ambiguous goes to human review.
                "mode": "DETERMINISTIC_THEN_REVIEW",
                "auto_link_enabled": deterministic > 0,
                "snapshot_count": snapshots,
                "relation_count": relations,
            },
        }

    @staticmethod
    def _annotate_lineages(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for item in items:
            grouped[str(item["root_run_id"])].append(item)
        annotated: list[dict[str, Any]] = []
        for lineage in grouped.values():
            by_parent: dict[str | None, list[dict[str, Any]]] = defaultdict(list)
            for item in lineage:
                by_parent[item.get("replay_of_run_id")].append(item)
            ordered: list[dict[str, Any]] = []
            pending = sorted(by_parent.get(None, []), key=lambda item: str(item["run_id"]))
            while pending:
                current = pending.pop(0)
                if current in ordered:
                    continue
                ordered.append(current)
                pending[0:0] = sorted(
                    by_parent.get(str(current["run_id"]), []),
                    key=lambda item: str(item["run_id"]),
                )
            ordered.extend(item for item in lineage if item not in ordered)
            referenced = {
                str(item["replay_of_run_id"]) for item in lineage if item.get("replay_of_run_id")
            }
            leaves = [item for item in ordered if str(item["run_id"]) not in referenced]
            latest = leaves[-1] if leaves else ordered[-1]
            for index, item in enumerate(ordered, start=1):
                is_latest = item is latest
                annotated.append(
                    {
                        **item,
                        "attempt_number": index,
                        "attempt_count": len(ordered),
                        "is_latest_attempt": is_latest,
                        "is_historical": not is_latest,
                        "latest_run_id": latest["run_id"],
                        "latest_state": latest["state"],
                        "partial_output_count": int(item["normalized_outputs"])
                        + int(item["entity_outputs"]),
                        "cancellation_context": (
                            "REPLAY_SUPERSEDED"
                            if item["state"] == "CANCELLED" and str(item["run_id"]) in referenced
                            else None
                        ),
                    }
                )
        return sorted(
            annotated,
            key=lambda item: (
                str(item.get("source_display_name") or "").casefold(),
                int(item.get("manifest_version") or 0),
                str(item["root_run_id"]),
                int(item["attempt_number"]),
            ),
        )

    @staticmethod
    def _module_progress(
        module: str, nodes: dict[str, Any], steps: Sequence[Any]
    ) -> dict[str, int]:
        """Step counts of one module over the whole run (the console never pages steps for this).

        ``running`` means a worker executes the step; ``queued`` means it waits for a worker
        (READY/DISPATCHED/RETRY_WAIT); ``manual`` counts steps opened by a MANUAL gate.
        """
        own = [
            (nodes[step.node_key], step)
            for step in steps
            if step.node_key in nodes and nodes[step.node_key].target_module == module
        ]
        states = [step.state for _node, step in own]
        return {
            "total": sum(node.target_module == module for node in nodes.values()),
            "succeeded": states.count("SUCCEEDED"),
            "running": sum(state in RUNNING_STEP_STATES for state in states),
            "queued": sum(state in QUEUED_STEP_STATES for state in states),
            "failed": sum(state in FAILED_STEP_STATES for state in states),
            "skipped": sum(state in {"SKIPPED", "CANCELLED"} for state in states),
            "manual": sum(node.activation_mode == "MANUAL" for node, _step in own),
        }

    def _run_projection(
        self,
        organization_id: str,
        run: Any,
        *,
        snapshot: Any | None,
        steps: Sequence[Any],
        timing: dict[str, Any],
        sources: dict[str, dict[str, Any]],
    ) -> dict[str, Any]:
        """Pure projection of already loaded rows (no database access)."""
        counts = {
            state: sum(step.state == state for step in steps)
            for state in {
                "PENDING",
                "READY",
                "DISPATCHED",
                "RUNNING",
                "RETRY_WAIT",
                "SUCCEEDED",
                "FAILED",
                "SKIPPED",
                "CANCELLED",
                "QUARANTINED",
                "BLOCKED",
            }
        }
        nodes = {} if snapshot is None else {node.node_key: node for node in snapshot.nodes}
        quarantined_asset_count = len(
            {
                nodes[step.node_key].asset_id
                for step in steps
                if step.state == "QUARANTINED" and step.node_key in nodes
            }
        )
        normalized = sum(
            len(step.output_artifacts)
            for step in steps
            if nodes.get(step.node_key) and nodes[step.node_key].target_module == "L2-M04"
        )
        entities = sum(
            len(step.output_artifacts)
            for step in steps
            if nodes.get(step.node_key) and nodes[step.node_key].target_module == "L2-M05"
        )
        step_by_node = {step.node_key: step for step in steps}
        module_progress = {
            module: self._module_progress(module, nodes, steps) for module in PROGRESS_MODULES
        }
        terminal_failure_states = {"FAILED", "QUARANTINED", "BLOCKED", "CANCELLED"}
        final_states: list[str] = []
        if snapshot is not None:
            for asset in snapshot.assets:
                asset_nodes = sorted(
                    (node for node in snapshot.nodes if node.asset_id == asset.asset_id),
                    key=lambda node: self._pipeline_order(node.target_module),
                )
                meaningful = [
                    node
                    for node in asset_nodes
                    if node.target_module in {"L2-M02", "L2-M03", "L2-M04", "L2-M05"}
                    and step_by_node[node.node_key].state != "SKIPPED"
                ]
                if meaningful:
                    final_states.append(step_by_node[meaningful[-1].node_key].state)
        completed_assets = sum(state == "SUCCEEDED" for state in final_states)
        failed_assets = sum(state in terminal_failure_states for state in final_states)
        m04_steps = [
            step
            for step in steps
            if step.node_key in nodes and nodes[step.node_key].target_module == "L2-M04"
        ]
        manual_m05_steps = [
            step
            for step in steps
            if step.node_key in nodes
            and nodes[step.node_key].target_module == "L2-M05"
            and nodes[step.node_key].activation_mode == "MANUAL"
        ]
        ready_for_entity_resolution = (
            bool(m04_steps)
            and bool(manual_m05_steps)
            and all(step.state == "SUCCEEDED" for step in m04_steps)
            and all(step.state == "PENDING" for step in manual_m05_steps)
        )
        reference = None if snapshot is None else snapshot.read_reference
        source_id = str(reference.source_id) if reference else None
        source = sources.get(source_id, {}) if source_id else {}
        return {
            "run_id": str(run.run_id),
            "root_run_id": str(run.root_run_id),
            "replay_of_run_id": str(run.replay_of_run_id) if run.replay_of_run_id else None,
            "organization_id": run.organization_id,
            "correlation_id": str(run.correlation_id),
            "state": run.state,
            "completion_label": (
                "M04 hoàn tất — sẵn sàng chọn cohort để chạy Entity Resolution"
                if ready_for_entity_resolution
                else (
                    f"Ho\u00e0n th\u00e0nh M01\u2013M05 v\u1edbi "
                    f"{quarantined_asset_count} asset \u0111\u01b0\u1ee3c c\u00e1ch ly"
                    if quarantined_asset_count
                    else "Ho\u00e0n th\u00e0nh ph\u1ea1m vi M01\u2013M05"
                )
                if run.state == "SUCCEEDED"
                else None
            ),
            "workflow_phase": (
                "READY_FOR_ENTITY_RESOLUTION"
                if ready_for_entity_resolution
                else "ENTITY_RESOLUTION"
                if manual_m05_steps and any(step.state != "PENDING" for step in manual_m05_steps)
                else "SOURCE_PROCESSING"
            ),
            "revision": run.revision,
            "source_id": source_id,
            "source_display_name": source.get("display_name") if source else None,
            "config_version_id": str(reference.config_version_id) if reference else None,
            "manifest_id": str(reference.manifest_id) if reference else None,
            "manifest_version": reference.manifest_version if reference else None,
            "policy_id": snapshot.policy_id if snapshot else None,
            "policy_version": snapshot.policy_version if snapshot else None,
            "snapshot_checksum": run.snapshot_checksum,
            "deadline_at": run.deadline_at.isoformat(),
            **timing,
            "step_counts": counts,
            "current_modules": sorted(
                {
                    nodes[step.node_key].target_module
                    for step in steps
                    if step.state in {"READY", "DISPATCHED", "RUNNING", "RETRY_WAIT"}
                    and step.node_key in nodes
                }
            ),
            "asset_count": len(snapshot.assets) if snapshot else 0,
            "quarantined_asset_count": quarantined_asset_count,
            "normalized_outputs": normalized,
            "entity_outputs": entities,
            "completed_assets": completed_assets,
            "failed_assets": failed_assets,
            "in_progress_assets": max(0, len(final_states) - completed_assets - failed_assets),
            "module_progress": module_progress,
            "needs_review": 0,
        }


__all__ = [
    "CONSUME_MANIFEST_TASK",
    "M01_QUEUE",
    "Layer2ManagementFacade",
]
