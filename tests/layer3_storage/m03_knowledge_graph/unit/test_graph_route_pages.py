from uuid import UUID

import pytest

from data_platform.layer3_storage.m03_knowledge_graph.application.materialize_page import (
    MaterializeGraphPage,
)
from data_platform.layer3_storage.m03_knowledge_graph.application.materialize_route import (
    MaterializeGraphRoute,
)
from data_platform.layer3_storage.m03_knowledge_graph.infrastructure.adapters.m05_graph_pages import (
    M05GraphPageSource,
)
from data_platform.layer3_storage.m03_knowledge_graph.infrastructure.neo4j.repositories import (
    InMemoryGraphRepository,
)
from data_platform.layer3_storage.m04_metadata_lineage.public.v1 import (
    MaterializationRouteV1,
    RouteCheckpointV1,
    RouteReferenceReceiptV1,
)
from tests.layer3_storage.support.layer2_fixtures import ORG, EntityPages, relation, snapshot

BATCH = UUID(int=43)
ROOT = "3" * 64


def _route(group: str = "ENTITY_RESOLUTION", target: str = "L3-M03") -> MaterializationRouteV1:
    return MaterializationRouteV1(
        organization_id=ORG,
        correlation_id="job-1",
        job_id="b" * 64,
        route_id="c" * 64,
        attempt=0,
        target_module=target,  # type: ignore[arg-type]
        group_kind=group,  # type: ignore[arg-type]
        producer_module="L2-M05" if group == "ENTITY_RESOLUTION" else "L2-M06",
        scope_key="scope-a",
        manifest_id="manifest-1",
        manifest_version=1,
        manifest_checksum="a" * 64,
        artifact_id=str(BATCH),
        artifact_version=1,
        artifact_checksum=ROOT,
        source_reference_ids=("asset-1",),
        reference_validation_receipt=RouteReferenceReceiptV1(
            receipt_id="d" * 64, receipt_checksum="e" * 64, reference_set_root="f" * 64
        ),
    )


class Authority:
    """In-memory M04 route authority with a durable-looking checkpoint."""

    def __init__(self, valid: bool = True) -> None:
        self.valid = valid
        self.acks: list[tuple[int, str, int]] = []

    def validate(self, route: MaterializationRouteV1, reference_ids: tuple[str, ...]) -> bool:
        assert reference_ids == (route.artifact_id,)
        return self.valid

    def checkpoint(self, route: MaterializationRouteV1) -> RouteCheckpointV1:
        if not self.acks:
            return RouteCheckpointV1.start()
        page, root, _ = self.acks[-1]
        return RouteCheckpointV1(page, root, sum(count for _, _, count in self.acks))

    def acknowledge(
        self, route: MaterializationRouteV1, *, page_number: int, item_root: str, item_count: int
    ) -> None:
        self.acks.append((page_number, item_root, item_count))


def _batch(*, missing_endpoint: bool = False) -> EntityPages:
    customer = snapshot("customer-1", "CUSTOMER", 100)
    ticket = snapshot("ticket-1", "TICKET_COMPLAINT", 200)
    order = snapshot("order-1", "ORDER", 300)
    mention = snapshot("mention-1", "DOCUMENT_MENTION", 400)
    relations = [
        relation(500, "PLACED", "customer-1", "order-1"),  # endpoints on different M05 pages
        relation(600, "RAISED_BY", "ticket-1", "customer-1"),
        relation(700, "MENTIONS", "mention-1", "order-1"),  # outside the graph allowlist
    ]
    if missing_endpoint:
        relations.append(relation(800, "CONCERNS_ORDER", "ticket-1", "order-404"))
    return EntityPages(
        BATCH,
        ROOT,
        [((customer, ticket), (), ()), ((order, mention), (), tuple(relations))],
    )


def _executor(
    source: M05GraphPageSource, authority: Authority, repository: InMemoryGraphRepository
) -> MaterializeGraphRoute:
    return MaterializeGraphRoute(source, MaterializeGraphPage(repository), authority)


def test_relations_travel_with_both_endpoints_and_replay_converges() -> None:
    source = M05GraphPageSource(_batch(), page_items=4)
    drafts = list(source.pages(_route()))
    assert source.skipped_relations == 1
    for draft in drafts:  # GraphWritePageV1 already proved same-page typed endpoints
        page_ids = {entity.stable_id for entity in draft.page.entities}
        for item in draft.page.relations:
            assert {item.source_stable_id, item.target_stable_id} <= page_ids
        assert len(draft.page.entities) + len(draft.page.relations) <= 4
    assert [draft.page_number for draft in drafts] == list(range(1, len(drafts) + 1))
    assert {item.relation_type for draft in drafts for item in draft.page.relations} == {
        "PLACED",
        "RAISED_BY",
    }
    assert {e.stable_id for draft in drafts for e in draft.page.entities} == {
        "customer-1",
        "ticket-1",
        "order-1",
        "mention-1",
    }

    repository = InMemoryGraphRepository()
    authority = Authority()
    run = _executor(M05GraphPageSource(_batch(), page_items=4), authority, repository).execute(
        _route()
    )
    assert run.status == "COMPLETED", run.as_dict()
    assert run.skipped_relations == 1 and run.pages == len(drafts)
    assert run.result is not None and run.result.state == "VERIFIED"
    assert [ack[0] for ack in authority.acks] == list(range(1, len(drafts) + 1))
    fresh = _executor(M05GraphPageSource(_batch(), page_items=4), Authority(), repository).execute(
        _route()
    )
    assert fresh.result == run.result  # a full replay re-derives the same chain root
    resumed = _executor(M05GraphPageSource(_batch(), page_items=4), authority, repository).execute(
        _route()
    )
    assert resumed.result == run.result and resumed.pages == 0  # nothing left to write


def test_a_deadline_cut_run_resumes_from_the_checkpoint() -> None:
    ticks = iter([0.0, 0.0, 99.0])  # page 1 starts the budget, page 2, then over it
    repository = InMemoryGraphRepository()
    authority = Authority()
    cut = MaterializeGraphRoute(
        M05GraphPageSource(_batch(), page_items=3),
        MaterializeGraphPage(repository),
        authority,
        monotonic=lambda: next(ticks, 99.0),
    ).execute(_route())
    assert cut.status == "PARTIAL" and cut.result is None and len(authority.acks) == 2
    done = _executor(M05GraphPageSource(_batch(), page_items=3), authority, repository).execute(
        _route()
    )
    assert done.status == "COMPLETED"
    full = _executor(
        M05GraphPageSource(_batch(), page_items=3), Authority(), InMemoryGraphRepository()
    ).execute(_route())
    assert done.result == full.result
    assert done.item_count == full.item_count


def test_an_endpoint_in_another_batch_defers_the_relation_instead_of_failing() -> None:
    source = M05GraphPageSource(_batch(missing_endpoint=True))
    drafts = list(source.pages(_route()))
    deferred = [item for draft in drafts for item in draft.page.deferred_relations]
    assert [(d.relation_type, d.source_stable_id, d.target_stable_id) for d in deferred] == [
        ("CONCERNS_ORDER", "ticket-1", "order-404")
    ]
    assert all(
        item.relation_id != deferred[0].relation_id
        for draft in drafts
        for item in draft.page.relations
    )
    run = _executor(
        M05GraphPageSource(_batch(missing_endpoint=True)), Authority(), InMemoryGraphRepository()
    ).execute(_route())
    assert run.status == "COMPLETED" and run.result is not None
    complete = _executor(
        M05GraphPageSource(_batch()), Authority(), InMemoryGraphRepository()
    ).execute(_route())
    assert run.item_count == complete.item_count + 1  # the deferred relation is accounted for


@pytest.mark.parametrize(
    ("route", "valid", "code"),
    [
        (_route(), False, "L3-M03-REFERENCE-GAP"),
        (_route("SEMANTIC_ARTIFACTS"), True, "L3-M03-ROUTE-NOT-GRAPH"),
        (_route(target="L3-M01"), True, "L3-M03-ROUTE-NOT-GRAPH"),
    ],
)
def test_unverified_or_foreign_routes_are_rejected(
    route: MaterializationRouteV1, valid: bool, code: str
) -> None:
    run = _executor(
        M05GraphPageSource(_batch()), Authority(valid), InMemoryGraphRepository()
    ).execute(route)
    assert (run.status, run.error_code) == ("FAILED_INTEGRITY", code)


def test_a_slow_source_still_commits_one_page_per_run_and_completes() -> None:
    # Regression: re-reading the M05 batch outlasted the deadline, so every run stopped before
    # its first new page and the route looped forever with pages=0.
    clock = iter(range(0, 10_000, 100))  # every reading is already past the 20s budget
    repository, authority = InMemoryGraphRepository(), Authority()
    runs = []
    for _ in range(10):
        run = MaterializeGraphRoute(
            M05GraphPageSource(_batch(), page_items=3),
            MaterializeGraphPage(repository),
            authority,
            monotonic=lambda: float(next(clock)),
        ).execute(_route())
        runs.append(run)
        if run.status != "PARTIAL":
            break
    assert runs[-1].status == "COMPLETED"
    assert all(run.pages == 1 for run in runs[:-1])  # each cut run still made progress
