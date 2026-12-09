"""Assemble the Layer 3 runtime: L3-M04 coordinator + the M01/M02/M03 route executors.

Every store is opt-in (``enable_layer3_*_runtime``) and composed only when its dependencies are
real: the M04 authority, the Layer 2 public reader it pages from, and a migrated store. A store
that is not composed has no Celery task, so the M04 outbox publisher refuses its routes (they stay
``QUEUED``) instead of publishing into a queue nobody consumes. Nothing here runs migrations.
"""

from __future__ import annotations

import hmac
import logging
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from hashlib import sha256
from typing import Any, cast

from celery import Celery

from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.layer2_processing.m06_semantic_enrichment.public.v1 import (
    SemanticArtifactLookupRequestV1,
)
from data_platform.layer3_storage.m01_curated_store.application.materialize_route import (
    MaterializeCuratedBundle,
    MaterializeCuratedRoute,
)
from data_platform.layer3_storage.m01_curated_store.composition import compose_curated_store
from data_platform.layer3_storage.m01_curated_store.infrastructure.adapters.layer2_pages import (
    Layer2CuratedPageSource,
    is_m05_relation_projection,
)
from data_platform.layer3_storage.m01_curated_store.infrastructure.adapters.m04_metadata import (
    M04ReferenceValidationAdapter,
)
from data_platform.layer3_storage.m01_curated_store.infrastructure.adapters.m04_visibility import (
    CuratedStoreVisibility,
)
from data_platform.layer3_storage.m01_curated_store.infrastructure.db.runtime import (
    build_curated_database_runtime,
)
from data_platform.layer3_storage.m02_vector_index.application.materialize_route import (
    MaterializeVectorRoute,
)
from data_platform.layer3_storage.m02_vector_index.composition import (
    VectorIndexComposition,
    compose_vector_index,
)
from data_platform.layer3_storage.m02_vector_index.infrastructure.adapters.m04_metadata import (
    M04CompletedReceipts,
    M04ReferenceValidation,
)
from data_platform.layer3_storage.m02_vector_index.infrastructure.adapters.m04_visibility import (
    VectorStoreVisibility,
)
from data_platform.layer3_storage.m02_vector_index.infrastructure.adapters.m07_materialization import (
    M07MaterializationPageSource,
    M07OwnerRootVerifier,
)
from data_platform.layer3_storage.m02_vector_index.infrastructure.db.runtime import (
    build_vector_database_runtime,
)
from data_platform.layer3_storage.m03_knowledge_graph.application.materialize_route import (
    MaterializeGraphRoute,
)
from data_platform.layer3_storage.m03_knowledge_graph.composition import (
    KnowledgeGraphComposition,
    compose_knowledge_graph,
)
from data_platform.layer3_storage.m03_knowledge_graph.infrastructure.adapters.m04_metadata import (
    M04MetadataAdapter,
)
from data_platform.layer3_storage.m03_knowledge_graph.infrastructure.adapters.m04_visibility import (
    GraphStoreVisibility,
)
from data_platform.layer3_storage.m03_knowledge_graph.infrastructure.adapters.m05_graph_pages import (
    M05GraphPageSource,
)
from data_platform.layer3_storage.m03_knowledge_graph.infrastructure.neo4j.driver import (
    Neo4jRuntime,
)
from data_platform.layer3_storage.m03_knowledge_graph.infrastructure.neo4j.migration_files import (
    graph_migration_status,
)
from data_platform.layer3_storage.m03_knowledge_graph.infrastructure.neo4j.repositories import (
    Neo4jGraphRepository,
)
from data_platform.layer3_storage.m04_metadata_lineage.composition import (
    CoordinationSettings,
    MetadataLineageComposition,
    compose_metadata_lineage,
)
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.audit import (
    AllowlistedPurposeAuthorizer,
)
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.db.runtime import (
    CatalogRuntime,
)
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.route_authority import (
    RouteAuthorityAdapter,
)
from data_platform.layer3_storage.m04_metadata_lineage.public.v1 import MaterializationRouteV1
from data_platform.layer3_storage.m04_metadata_lineage.workers import (
    M04_QUEUE,
    layer3_beat_schedule,
)
from data_platform.layer3_storage.m04_metadata_lineage.workers import (
    register as register_metadata_lineage,
)
from data_platform.layer3_storage.wiring.composition import (
    Layer3Composition,
    build_layer3_composition,
)
from data_platform.layer3_storage.wiring.workers.routes import (
    STORE_ROUTE_TASKS,
    CeleryRoutePublisher,
    RouteExecutor,
    celery_route_result_reporter,
    celery_route_results_reporter,
    register_store_bundle_task,
    register_store_route_task,
)

LOGGER = logging.getLogger("data_platform.layer3_storage.wiring.runtime")
CURATED_CURSOR_CONTEXT = b"l3-m01-projection-cursor-v1"
M02_PRINCIPAL = "l3-m02-materializer"
M02_POLICY_REVISION = "l3-m02-materialization:v1"


@dataclass(frozen=True, slots=True)
class Layer2Readers:
    """Public Layer 2 readers Layer 3 pages from (``None`` when that module is not composed)."""

    curated_batch: Any | None = None  # L2-M04 NormalizationBatchReaderV2 (L3-M01 consumer)
    entity_batch: Any | None = None  # L2-M05 EntityResolutionBatchReaderV2
    semantic_lookup: Any | None = None  # L2-M06 SemanticArtifactLookupV1
    chunk_materialization: Any | None = None  # L2-M07 ChunkEmbeddingMaterializationReaderV2

    @classmethod
    def from_layer2(cls, layer2: Any | None) -> Layer2Readers:
        if layer2 is None:
            return cls()
        normalization = getattr(layer2, "cleaning_normalization", None)
        resolution = getattr(layer2, "entity_resolution", None)
        semantics = getattr(layer2, "semantic_enrichment", None)
        chunking = getattr(layer2, "chunking_embedding", None)
        materialization = getattr(chunking, "materialization_reader", None)
        return cls(
            curated_batch=getattr(normalization, "read_curated_batch", None),
            entity_batch=getattr(resolution, "reader_v2", None),
            semantic_lookup=getattr(semantics, "reader", None),
            chunk_materialization=materialization() if callable(materialization) else None,
        )


@dataclass(slots=True)
class Layer3Runtime:
    composition: Layer3Composition
    #: Queues of the Layer 3 tasks registered in this process (M04 + composed stores).
    queues: tuple[str, ...] = ()
    #: Per store module: AVAILABLE or the safe reason it was not composed.
    stores: dict[str, str] = field(default_factory=dict)
    #: Live store visibility adapters the M04 head publisher drives (filled after composition).
    visibility: list[Any] = field(default_factory=list)
    #: Live per-store health shared with the M04 status query (``UP``/``DOWN``/...).
    store_health: dict[str, Any] = field(default_factory=dict)
    #: Set while the L3-M03 graph is enabled but was not reachable/migrated at start-up; one call
    #: re-probes it and returns the composition once it is ``AVAILABLE`` (else ``None``).
    graph_retry: Callable[[], KnowledgeGraphComposition | None] | None = None
    _closers: list[Callable[[], None]] = field(default_factory=list)
    _engines: list[Any] = field(default_factory=list)
    _fork_resets: list[Callable[[], None]] = field(default_factory=list)

    def recover_graph(self) -> KnowledgeGraphComposition | None:
        """Re-probe an unavailable graph; on success publish it to the read path and the status.

        Only the read side recovers here. Route tasks (graph materialization) are registered at
        process start, so worker processes still need a restart to consume L3-M03 routes; until
        then the M04 outbox defers those routes instead of dropping them.
        """
        retry = self.graph_retry
        if retry is None:
            return None
        graph = retry()
        if graph is None or graph.status != "AVAILABLE":
            return None
        self.composition = replace(
            self.composition, graph_status="AVAILABLE", knowledge_graph=graph
        )
        self.stores["L3-M03"] = "AVAILABLE"
        self.store_health["L3-M03"] = "UP"
        self.graph_retry = None
        LOGGER.info("l3_m03_graph_recovered")
        return graph

    def reset_after_fork(self) -> None:
        for engine in self._engines:
            engine.dispose(close=False)
        for reset in self._fork_resets:
            reset()

    def close(self) -> None:
        for close in reversed(self._closers):
            try:
                close()
            except Exception:  # pragma: no cover - best-effort shutdown
                LOGGER.warning("l3_runtime_close_failed")
        self._closers.clear()


def disabled_stores(settings: EnvironmentConfiguration) -> frozenset[str]:
    """Stores this deployment deliberately does not run; M04 plans no routes for them."""
    flags = {
        "L3-M01": settings.enable_layer3_curated_runtime,
        "L3-M02": settings.enable_layer3_vector_runtime,
        "L3-M03": settings.enable_layer3_graph_runtime,
    }
    return frozenset(module for module, enabled in flags.items() if not enabled)


def store_health_state(state: str) -> str:
    """Map a composition outcome to the M04 status vocabulary."""
    if state == "AVAILABLE":
        return "UP"
    if state == "NOT_CONFIGURED":
        return "NOT_CONFIGURED"
    if state.startswith("WAITING_FOR_"):
        return "DEGRADED"  # composed later once its dependency exists; not an outage
    return "DOWN"


def sync_organizations(settings: EnvironmentConfiguration) -> tuple[str, ...]:
    configured = tuple(getattr(settings, "layer3_sync_organization_ids", ()) or ())
    tenant = getattr(settings, "tenant_id", None)
    return configured or ((str(tenant),) if tenant else ())


def curated_cursor_key(catalog_secret: bytes) -> bytes:
    """Domain-separated M01 projection cursor key derived from the catalog cursor secret."""
    return hmac.new(catalog_secret, CURATED_CURSOR_CONTEXT, sha256).digest()


def m05_projection_claims(lookup: Any | None) -> Any | None:
    """Planning filter: SEMANTIC_ARTIFACTS entries that only project an L2-M05 relation.

    One bulk L2-M06 read per planning batch; those entries get no M01 route (the relation is
    already curated by the ENTITY_RESOLUTION route and materialized in the L3-M03 graph).
    """
    if lookup is None or not hasattr(lookup, "lookup_artifacts"):
        return None

    def unrouted(job: Any, entries: tuple[Any, ...]) -> frozenset[tuple[str, str, int]]:
        semantic = [e for e in entries if e.group_kind == "SEMANTIC_ARTIFACTS"]
        if not semantic:
            return frozenset()
        found = lookup.lookup_artifacts(
            job.organization_id,
            [
                SemanticArtifactLookupRequestV1(
                    organization_id=job.organization_id,
                    consumer_module="L3-M01",
                    artifact_id=entry.artifact_id,
                    checksum=entry.artifact_checksum,
                )
                for entry in semantic
            ],
        )
        return frozenset(
            entry.key
            for entry in semantic
            if not isinstance(found.get(entry.artifact_id, "missing"), str)
            and is_m05_relation_projection(found[entry.artifact_id].artifact)
        )

    return unrouted


def _register(
    celery: Celery,
    publisher: CeleryRoutePublisher,
    runtime: Layer3Runtime,
    store_module: str,
    execute: RouteExecutor,
) -> None:
    task = register_store_route_task(
        celery, store_module, execute, report=celery_route_result_reporter(celery)
    )
    publisher.enable(store_module)
    runtime.queues = (*runtime.queues, task.queue)
    runtime.stores[store_module] = "AVAILABLE"


def _curated(
    settings: EnvironmentConfiguration,
    metadata: MetadataLineageComposition,
    readers: Layer2Readers,
    cursor_key: bytes | None,
    runtime: Layer3Runtime,
    sessions: Any | None,
) -> tuple[Any, Any, Any] | None:
    """Returns ``(session_factory, executor, bundle_executor)`` when M01 is composed."""
    if not settings.enable_layer3_curated_runtime:
        runtime.stores["L3-M01"] = "NOT_CONFIGURED"
        return None
    if metadata.authority is None or cursor_key is None:
        runtime.stores["L3-M01"] = "WAITING_FOR_L3_M04"
        return None
    if readers.curated_batch is None:
        runtime.stores["L3-M01"] = "WAITING_FOR_L2_M04_READER"
        return None
    if sessions is None:
        database = build_curated_database_runtime(settings, cursor_signing_key=cursor_key)
        status = database.capability_status()
        if status != "AVAILABLE":
            database.engine.dispose()
            runtime.stores["L3-M01"] = status
            return None
        runtime._engines.append(database.engine)
        runtime._closers.append(database.engine.dispose)
        sessions = database.session_factory
    authority = metadata.authority
    store = compose_curated_store(
        session_factory=sessions,
        reference_validation=M04ReferenceValidationAdapter(authority),
        cursor_signing_key=cursor_key,
        read_statement_timeout_seconds=settings.layer3_curated_statement_timeout_seconds,
    )
    source = Layer2CuratedPageSource(
        normalized=readers.curated_batch,
        entities=readers.entity_batch,
        semantics=readers.semantic_lookup,
    )
    route_authority = RouteAuthorityAdapter(authority)
    executor = MaterializeCuratedRoute(source, store.write, route_authority, carry=store.carry)
    bundle = None
    if store.bundle is not None:
        bundle = MaterializeCuratedBundle(
            executor,
            source,
            route_authority,
            write_many=store.bundle.write_many,
            carry_many=store.bundle.carry_many,
        )
    runtime.visibility.append(CuratedStoreVisibility(sessions, store.visibility))
    return sessions, executor, bundle


def _graph(
    settings: EnvironmentConfiguration,
    metadata: MetadataLineageComposition,
    readers: Layer2Readers,
    runtime: Layer3Runtime,
    graph_runtime: Neo4jRuntime | None,
) -> tuple[KnowledgeGraphComposition | None, RouteExecutor | None]:
    if not settings.enable_layer3_graph_runtime:
        runtime.stores["L3-M03"] = "NOT_CONFIGURED"
        return None, None
    if metadata.authority is None:
        runtime.stores["L3-M03"] = "WAITING_FOR_L3_M04"
        return None, None
    authority = metadata.authority
    adapter = M04MetadataAdapter.from_authority(authority)
    if readers.entity_batch is None:
        runtime.stores["L3-M03"] = "WAITING_FOR_L2_M05_READER"
        return None, None
    neo4j = graph_runtime

    def open_neo4j() -> Neo4jRuntime:
        nonlocal neo4j
        if neo4j is None:
            if settings.layer3_graph_uri is None or settings.layer3_graph_username is None:
                raise ValueError("graph runtime is not configured")
            neo4j = Neo4jRuntime(
                uri=settings.layer3_graph_uri,
                username=settings.layer3_graph_username,
                password=settings.layer3_graph_password().get_secret_value(),
                database=settings.layer3_graph_database,
                connection_timeout_seconds=settings.layer3_graph_connection_timeout_seconds,
                max_retry_seconds=settings.layer3_graph_max_retry_seconds,
                max_connection_pool_size=settings.layer3_graph_max_connection_pool_size,
            )
            runtime._closers.append(neo4j.close)
            runtime._fork_resets.append(neo4j.reset_after_fork)
        return neo4j

    def retry() -> KnowledgeGraphComposition | None:
        """One re-probe of a graph that was down/unmigrated at start-up (never raises)."""
        try:
            driver = open_neo4j()
            if graph_migration_status(driver) != "AVAILABLE":
                return None
            return compose_knowledge_graph(
                enabled=True, repository=Neo4jGraphRepository(driver), metadata=adapter
            )
        except Exception:
            return None

    try:
        status = graph_migration_status(open_neo4j())
    except Exception:
        LOGGER.warning("l3_m03_graph_unavailable")
        runtime.stores["L3-M03"] = "GRAPH_UNAVAILABLE"
        runtime.graph_retry = retry
        return compose_knowledge_graph(enabled=True, repository=None, metadata=adapter), None
    if status != "AVAILABLE":
        runtime.stores["L3-M03"] = f"GRAPH_{status}"
        runtime.graph_retry = retry
        return compose_knowledge_graph(enabled=True, repository=None, metadata=adapter), None
    repository = Neo4jGraphRepository(open_neo4j())
    graph = compose_knowledge_graph(enabled=True, repository=repository, metadata=adapter)
    if graph.materialize is None:  # pragma: no cover - AVAILABLE composition always has it
        return graph, None
    materialize = graph.materialize
    runtime.visibility.append(GraphStoreVisibility(repository))
    entity_reader = readers.entity_batch
    route_authority = RouteAuthorityAdapter(authority)

    def execute(route: MaterializationRouteV1) -> Any:
        # A fresh page source per run: it counts skipped relations for that run only.
        return MaterializeGraphRoute(
            M05GraphPageSource(entity_reader), materialize, route_authority
        ).execute(route)

    return graph, execute


def _vector(
    settings: EnvironmentConfiguration,
    metadata: MetadataLineageComposition,
    readers: Layer2Readers,
    runtime: Layer3Runtime,
    vector_runtime: Any | None,
) -> tuple[VectorIndexComposition | None, RouteExecutor | None]:
    if not settings.enable_layer3_vector_runtime:
        runtime.stores["L3-M02"] = "NOT_CONFIGURED"
        return None, None
    if metadata.authority is None:
        runtime.stores["L3-M02"] = "WAITING_FOR_L3_M04"
        return None, None
    if readers.chunk_materialization is None:
        runtime.stores["L3-M02"] = "WAITING_FOR_L2_M07_READER"
        return None, None
    database = vector_runtime
    if database is None:
        database = build_vector_database_runtime(settings)
        runtime._engines.append(database.engine)
        runtime._closers.append(database.engine.dispose)
    try:
        capability = database.capability_report().state(
            hnsw_parity_gate_passed=settings.layer3_vector_hnsw_parity_gate_passed
        )
    except Exception:
        LOGGER.warning("l3_m02_capability_probe_failed")
        runtime.stores["L3-M02"] = "UNAVAILABLE"
        return None, None
    if not capability.ready:
        runtime.stores["L3-M02"] = capability.status
        return None, None
    authority = metadata.authority
    page_source = M07MaterializationPageSource(
        readers.chunk_materialization,
        principal_id=M02_PRINCIPAL,
        policy_revision=M02_POLICY_REVISION,
        page_limit=settings.layer3_vector_page_limit,
    )
    vector = compose_vector_index(
        writer_sessions=database.session_provider("writer"),
        reader_sessions=database.session_provider("reader"),
        reference_validation=M04ReferenceValidation(authority),
        completed_receipts=M04CompletedReceipts(authority),
        owner_roots=M07OwnerRootVerifier(),
        capability=capability,
        hnsw_ef_search=settings.layer3_vector_hnsw_ef_search,
    )
    executor = MaterializeVectorRoute(page_source, vector.write, RouteAuthorityAdapter(authority))
    runtime.visibility.append(
        VectorStoreVisibility(database.session_provider("writer"), vector.visibility)
    )
    return vector, executor.execute


def build_layer3_runtime(
    *,
    settings: EnvironmentConfiguration,
    celery: Celery,
    catalog_runtime: CatalogRuntime,
    manifest_reader: Any | None,
    layer2_readers: Layer2Readers,
    manifest_feed: Any | None = None,
    curated_sessions: Any | None = None,
    graph_runtime: Neo4jRuntime | None = None,
    vector_runtime: Any | None = None,
    source_provenance: Any | None = None,
) -> Layer3Runtime:
    """Compose Layer 3 and register its Celery tasks (store sessions/drivers may be injected)."""
    secret = (
        settings.layer3_catalog_cursor_secret().get_secret_value().encode()
        if settings.enable_layer3_catalog_runtime
        else None
    )
    publisher = CeleryRoutePublisher(celery)
    runtime = Layer3Runtime(Layer3Composition("NOT_CONFIGURED"))
    metadata = compose_metadata_lineage(
        catalog_runtime,
        manifest_reader=manifest_reader,
        authorizer=AllowlistedPurposeAuthorizer(),
        cursor_signing_key=secret,
        route_publisher=publisher,
        manifest_feed=manifest_feed,
        store_visibility=runtime.visibility,
        store_health=runtime.store_health,
        settings=CoordinationSettings(disabled_stores=disabled_stores(settings)),
        unrouted_entries=m05_projection_claims(layer2_readers.semantic_lookup),
        # Layer 1 publication provenance: lineage sources become VERIFIED instead of PARTIAL.
        source_provenance=source_provenance,
    )
    if catalog_runtime.engine is not None:
        runtime._engines.append(catalog_runtime.engine)
        runtime._closers.append(catalog_runtime.engine.dispose)
    if metadata.status == "AVAILABLE":
        register_metadata_lineage(celery, metadata, organization_ids=sync_organizations(settings))
        runtime.queues = (M04_QUEUE,)
        if getattr(settings, "enable_layer3_scheduler", False):
            # Merge with (never replace) the Layer 2 schedule composed before Layer 3.
            celery.conf.beat_schedule = {
                **dict(celery.conf.beat_schedule or {}),
                **layer3_beat_schedule(
                    sync_seconds=settings.layer3_sync_interval_seconds,
                    full_sync_seconds=settings.layer3_full_sync_interval_seconds,
                    reconcile_seconds=settings.layer3_reconcile_interval_seconds,
                    outbox_seconds=settings.layer3_outbox_interval_seconds,
                    resolve_sources_seconds=(None if metadata.resolve_sources is None else 300.0),
                ),
            }
    cursor_key = None if secret is None else curated_cursor_key(secret)
    curated = _curated(settings, metadata, layer2_readers, cursor_key, runtime, curated_sessions)
    graph, graph_execute = _graph(settings, metadata, layer2_readers, runtime, graph_runtime)
    vector, vector_execute = _vector(settings, metadata, layer2_readers, runtime, vector_runtime)
    if curated is not None:
        _register(celery, publisher, runtime, "L3-M01", curated[1].execute)
        if curated[2] is not None:
            register_store_bundle_task(
                celery,
                "L3-M01",
                curated[2].execute,
                report=celery_route_results_reporter(celery),
            )
            publisher.enable_bundles("L3-M01")
    if vector_execute is not None:
        _register(celery, publisher, runtime, "L3-M02", vector_execute)
    if graph_execute is not None:
        _register(celery, publisher, runtime, "L3-M03", graph_execute)
    runtime.composition = build_layer3_composition(
        settings=settings,
        session_factory=cast(Any, curated[0] if curated is not None else _no_sessions),
        reference_validation=(
            M04ReferenceValidationAdapter(metadata.authority)
            if curated is not None and metadata.authority is not None
            else None
        ),
        cursor_signing_key=cursor_key if curated is not None else None,
        vector_index=vector,
        knowledge_graph=graph,
        metadata_lineage=metadata,
    )
    runtime.store_health.update(
        {module: store_health_state(state) for module, state in runtime.stores.items()}
    )
    LOGGER.info(
        "l3_runtime_composed catalog=%s stores=%s",
        metadata.status,
        ",".join(f"{module}:{state}" for module, state in sorted(runtime.stores.items())),
    )
    return runtime


def _no_sessions() -> Any:  # pragma: no cover - only reachable when M01 is not composed
    raise RuntimeError("L3-M01 curated store is not composed")


__all__ = [
    "M02_POLICY_REVISION",
    "M02_PRINCIPAL",
    "STORE_ROUTE_TASKS",
    "Layer2Readers",
    "Layer3Runtime",
    "build_layer3_runtime",
    "curated_cursor_key",
    "disabled_stores",
    "store_health_state",
    "sync_organizations",
]
