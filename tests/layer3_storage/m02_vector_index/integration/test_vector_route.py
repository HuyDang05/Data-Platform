"""M04 route → M07 V2 pages → M02 writer → route result, with checkpoint resume (SQLite twin)."""

from collections import defaultdict
from typing import Any

import pytest

from data_platform.layer3_storage.m02_vector_index.application.materialize_route import (
    MaterializeVectorRoute,
)
from data_platform.layer3_storage.m02_vector_index.workers.tasks import VectorMaterializationTaskV1
from data_platform.layer3_storage.m04_metadata_lineage.public.v1 import (
    MaterializationRouteV1,
    RouteCheckpointV1,
    RouteReferenceReceiptV1,
)
from tests.layer3_storage.support.vector_index_support import (
    ORG,
    SCOPE,
    FakeM04Client,
    Pipeline,
    build_pipeline,
    manifest_checksum,
    sha,
    synthetic_documents,
)

pytestmark = pytest.mark.integration


class RouteAuthority:
    """The store-facing M04 surface over the in-test M04 client."""

    def __init__(self, client: FakeM04Client) -> None:
        self.client = client
        self.counts: dict[str, int] = defaultdict(int)
        self.registered: list[dict[str, tuple[str, ...]]] = []

    def checkpoint(self, route: MaterializationRouteV1) -> RouteCheckpointV1:
        answer = self.client.read_checkpoint(
            route_id=route.route_id, organization_id=route.organization_id
        )
        if answer is None:
            return RouteCheckpointV1.start()
        return RouteCheckpointV1(
            int(answer["last_committed_page"]),
            str(answer["last_item_root"]),
            self.counts[route.route_id],
        )

    def register_references(
        self, route: MaterializationRouteV1, references: dict[str, tuple[str, ...]]
    ) -> None:
        self.registered.append(references)

    def acknowledge(
        self, route: MaterializationRouteV1, *, page_number: int, item_root: str, item_count: int
    ) -> None:
        self.client.acknowledge_page(
            route_id=route.route_id,
            organization_id=route.organization_id,
            page_number=page_number,
            item_root=item_root,
        )
        self.counts[route.route_id] += item_count


def _route(task: VectorMaterializationTaskV1, target: str = "L3-M02") -> MaterializationRouteV1:
    return MaterializationRouteV1(
        organization_id=ORG,
        correlation_id=task.correlation_id,
        job_id=sha("job-1"),
        route_id=sha(task.route_id),
        attempt=0,
        target_module=target,  # type: ignore[arg-type]
        group_kind=task.group_kind,
        producer_module="L2-M07",
        scope_key=SCOPE,
        manifest_id=task.manifest_id,
        manifest_version=task.manifest_version,
        manifest_checksum=manifest_checksum(task.manifest_id, task.manifest_version),
        artifact_id=task.artifact_id,
        artifact_version=task.artifact_version,
        artifact_checksum=task.artifact_checksum,
        reference_validation_receipt=RouteReferenceReceiptV1(
            receipt_id=sha("receipt"), receipt_checksum=sha("checksum"), reference_set_root=sha("r")
        ),
    )


def _executor(
    pipeline: Pipeline, authority: RouteAuthority, **kwargs: Any
) -> MaterializeVectorRoute:
    assert pipeline.vector.materializer is not None
    return MaterializeVectorRoute(
        pipeline.vector.materializer._pages, pipeline.vector.write, authority, **kwargs
    )


def test_every_vector_route_verifies_and_a_replay_is_idempotent() -> None:
    pipeline = build_pipeline()
    authority = RouteAuthority(pipeline.m04)
    executor = _executor(pipeline, authority)
    routes = [_route(task) for task in pipeline.tasks("manifest-1", 1)]
    assert {route.group_kind for route in routes} == {"CHUNK_SETS", "EMBEDDING_SETS"}
    for route in routes:
        run = executor.execute(route)
        assert run.status == "COMPLETED", run.as_dict()
        assert run.result is not None and run.result.state == "VERIFIED"
        assert run.result.store_module == "L3-M02" and run.item_count > 0
        replay = executor.execute(route)
        assert (replay.status, replay.result, replay.pages) == ("COMPLETED", run.result, 0)
    # Chunk pages register their evidence/source references with M04 before the write;
    # embedding rows carry none of their own (they bind to already-registered chunks).
    chunk_pages = [refs for refs in authority.registered if refs["EVIDENCE"]]
    assert chunk_pages and all(refs["SOURCE"] for refs in chunk_pages)


def _materialize_chunks(pipeline: Pipeline) -> None:
    """M04 dispatches EMBEDDING_SETS only after the job's CHUNK_SETS routes are terminal."""
    executor = _executor(pipeline, RouteAuthority(pipeline.m04))
    for task in pipeline.tasks("manifest-1", 1, embeddings=False):
        assert executor.execute(_route(task)).status == "COMPLETED"


def test_a_deadline_cut_route_resumes_from_the_checkpoint_to_the_same_root() -> None:
    documents = synthetic_documents(250)
    pipeline = build_pipeline(documents, page_limit=100)
    chunk = next(  # the lexical embedding set spans several 100-row pages
        _route(task)
        for task in pipeline.tasks("manifest-1", 1)
        if task.group_kind == "EMBEDDING_SETS"
        and task.artifact_id == str(pipeline.run.lexical["embedding_set_id"])
    )
    _materialize_chunks(pipeline)
    authority = RouteAuthority(pipeline.m04)
    ticks = iter([0.0, 99.0])  # page 1 starts the budget, then over it
    cut = _executor(pipeline, authority, monotonic=lambda: next(ticks, 99.0)).execute(chunk)
    assert cut.status == "PARTIAL" and cut.result is None and cut.pages == 1
    resumed = _executor(pipeline, authority).execute(chunk)
    assert resumed.status == "COMPLETED", resumed.as_dict()

    reference = build_pipeline(documents, page_limit=100)
    _materialize_chunks(reference)
    full = _executor(reference, RouteAuthority(reference.m04)).execute(chunk)
    assert full.result is not None and resumed.result is not None
    assert (resumed.result.item_root, resumed.result.item_count) == (
        full.result.item_root,
        full.result.item_count,
    )


def test_foreign_routes_fail_closed() -> None:
    pipeline = build_pipeline()
    task = pipeline.tasks("manifest-1", 1)[0]
    run = _executor(pipeline, RouteAuthority(pipeline.m04)).execute(_route(task, "L3-M01"))
    assert (run.status, run.error_code) == ("FAILED_INTEGRITY", "L3-M02-ROUTE-NOT-VECTOR")
    assert run.result is not None and run.result.state == "FAILED_INTEGRITY"
