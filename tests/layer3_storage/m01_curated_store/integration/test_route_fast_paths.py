"""M01 route fast paths: carry-forward (E), M05-projection skip (D), one-round-trip writes (C)."""

from collections.abc import Iterator
from dataclasses import dataclass, replace
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy import create_engine, func, select, update
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from data_platform.layer2_processing.m06_semantic_enrichment.public.v1.artifacts import (
    RelationshipClaimV1,
)
from data_platform.layer3_storage.m01_curated_store.application.commands.write_page import (
    WriteCuratedPage,
)
from data_platform.layer3_storage.m01_curated_store.application.materialize_route import (
    MaterializeCuratedRoute,
)
from data_platform.layer3_storage.m01_curated_store.composition import compose_curated_store
from data_platform.layer3_storage.m01_curated_store.infrastructure.adapters.layer2_pages import (
    is_m05_relation_projection,
)
from data_platform.layer3_storage.m01_curated_store.infrastructure.audit import MemoryAuditAppender
from data_platform.layer3_storage.m01_curated_store.infrastructure.db.models import (
    AUDIT_EVENTS,
    MANIFEST_BINDINGS,
    MEMBERSHIPS,
    PAGE_RECEIPTS,
    Base,
)
from data_platform.layer3_storage.m01_curated_store.infrastructure.db.repositories import (
    SqlCuratedRepository,
)
from data_platform.layer3_storage.m01_curated_store.ports import ReferenceValidationResult
from data_platform.layer3_storage.m01_curated_store.ports.route_sources import CuratedPageDraft
from data_platform.layer3_storage.m01_curated_store.public.v1 import CuratedWriteRequestV1
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.authority import (
    CatalogAuthorityClient,
)
from data_platform.layer3_storage.m04_metadata_lineage.public.v1 import (
    RouteCheckpointV1,
    chain_route_root,
)

pytestmark = pytest.mark.integration


class _References:
    def validate(self, **values: object) -> ReferenceValidationResult:
        refs = values["reference_ids"]
        assert isinstance(refs, tuple)
        return ReferenceValidationResult(True, refs)


@dataclass(slots=True)
class _Route:
    organization_id: str
    route_id: str
    correlation_id: str
    scope_key: str
    manifest_id: str
    manifest_version: int
    manifest_checksum: str
    group_kind: str
    artifact_id: str
    artifact_version: int
    artifact_checksum: str
    reference_receipt_id: str = "receipt-2"


def _route_for(request: CuratedWriteRequestV1, manifest_version: int) -> _Route:
    return _Route(
        request.organization_id, f"route-v{manifest_version}", "corr-2", request.scope_key,
        request.manifest_id, manifest_version, "c" * 64, request.group_kind,
        request.artifact_id, request.artifact_version, request.artifact_checksum,
    )  # fmt: skip


def _write_and_activate(session: Session, request: CuratedWriteRequestV1, state: str) -> None:
    result = WriteCuratedPage(
        SqlCuratedRepository(session), _References(), MemoryAuditAppender()
    ).execute(request)
    assert result.status == "COMMITTED"
    session.execute(update(MEMBERSHIPS).values(state=state))  # as ACTIVATE_HEAD would
    session.commit()


def _count(session: Session, table: Any, version: int) -> int:
    return int(
        session.execute(
            select(func.count()).select_from(table).where(table.c.manifest_version == version)
        ).scalar_one()
    )


# -- E: carry-forward -------------------------------------------------------------------------
@pytest.mark.parametrize("state", ["CURRENT", "HISTORICAL"])
def test_an_unchanged_artifact_of_an_activated_manifest_is_carried_in_one_transaction(
    sqlite_session: Session, write_request: CuratedWriteRequestV1, state: str
) -> None:
    _write_and_activate(sqlite_session, write_request, state)
    old_version = write_request.manifest_version
    route = _route_for(write_request, old_version + 1)
    repository = SqlCuratedRepository(sqlite_session)
    carried = repository.carry_forward(route)
    page = sqlite_session.execute(
        select(PAGE_RECEIPTS.c.item_count, PAGE_RECEIPTS.c.item_root).where(
            PAGE_RECEIPTS.c.manifest_version == old_version
        )
    ).one()
    assert carried == ((page.item_count, page.item_root),)
    assert _count(sqlite_session, MEMBERSHIPS, old_version + 1) == _count(
        sqlite_session, MEMBERSHIPS, old_version
    )
    assert set(
        sqlite_session.execute(
            select(MEMBERSHIPS.c.state).where(MEMBERSHIPS.c.manifest_version == old_version + 1)
        ).scalars()
    ) == {"MATERIALIZED"}  # visible only once the new head is activated
    assert _count(sqlite_session, MANIFEST_BINDINGS, old_version + 1) == 1
    assert repository.carry_forward(route) is None  # a replay takes the exact page path
    assert _count(sqlite_session, PAGE_RECEIPTS, old_version + 1) == 1


def test_nothing_is_carried_from_a_manifest_that_was_never_activated(
    sqlite_session: Session, write_request: CuratedWriteRequestV1
) -> None:
    _write_and_activate(sqlite_session, write_request, "MATERIALIZED")
    route = _route_for(write_request, write_request.manifest_version + 1)
    assert SqlCuratedRepository(sqlite_session).carry_forward(route) is None


def test_a_changed_artifact_checksum_is_never_carried(
    sqlite_session: Session, write_request: CuratedWriteRequestV1
) -> None:
    _write_and_activate(sqlite_session, write_request, "CURRENT")
    route = replace(
        _route_for(write_request, write_request.manifest_version + 1), artifact_checksum="d" * 64
    )
    assert SqlCuratedRepository(sqlite_session).carry_forward(route) is None


# -- executor: carry, skip and checkpoint economy ----------------------------------------------
class _Authority:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def checkpoint(self, route: Any) -> RouteCheckpointV1:
        self.calls.append("checkpoint")
        return RouteCheckpointV1.start()

    def register_references(self, route: Any, references: Any) -> None:
        self.calls.append("register")

    def acknowledge(self, route: Any, **values: Any) -> None:
        self.calls.append("ack")


class _Source:
    def __init__(self, drafts: list[CuratedPageDraft]) -> None:
        self.drafts, self.reads = drafts, 0

    def pages(self, route: Any) -> Iterator[CuratedPageDraft]:
        self.reads += 1
        yield from self.drafts


def _m01_route() -> Any:
    receipt = SimpleNamespace(
        receipt_id="r", receipt_checksum="a" * 64, reference_set_root="b" * 64
    )
    return SimpleNamespace(
        target_module="L3-M01", group_kind="SEMANTIC_ARTIFACTS", route_id="1" * 64,
        organization_id="org-1", attempt=0, reference_validation_receipt=receipt,
    )  # fmt: skip


def test_a_carried_route_is_verified_without_reading_its_source_or_touching_m04() -> None:
    authority, source = _Authority(), _Source([])
    pages = ((3, "e" * 64), (2, "f" * 64))
    executor = MaterializeCuratedRoute(
        source,
        object(),
        authority,
        carry=lambda route: pages,  # type: ignore[arg-type]
    )
    run = executor.execute(_m01_route())
    expected = chain_route_root(
        chain_route_root(RouteCheckpointV1.start().chain_root, "e" * 64), "f" * 64
    )
    assert run.status == "COMPLETED" and run.carried
    assert run.result is not None
    assert (run.result.item_count, run.result.item_root) == (5, expected)
    assert source.reads == 0 and authority.calls == []


def test_a_fully_skipped_route_costs_no_checkpoint_read() -> None:
    authority = _Authority()
    source = _Source([CuratedPageDraft("000001.000", 1, "a" * 64, (), skipped_items=1)])
    run = MaterializeCuratedRoute(source, object(), authority).execute(_m01_route())  # type: ignore[arg-type]
    assert run.status == "COMPLETED" and run.item_count == 0 and run.skipped_items == 1
    assert run.result is not None and run.result.item_root == RouteCheckpointV1.start().chain_root
    assert authority.calls == []


class _ResumeAuthority(_Authority):
    def checkpoint(self, route: Any) -> RouteCheckpointV1:
        self.calls.append("checkpoint")
        return RouteCheckpointV1(last_page=8, chain_root="9" * 64, item_count=4000)


@pytest.mark.parametrize("group_kind", ["NORMALIZED_RECORDS", "SEMANTIC_ARTIFACTS"])
def test_a_resumed_route_always_adds_a_page_however_slow_the_skip_is(group_kind: str) -> None:
    """Regression: a resumed run rewrote page 1, started its budget, then spent it skipping
    pages 2..8 (each re-read from Layer 2) and returned PARTIAL with no new page, forever."""
    clock = [0.0]
    item = SimpleNamespace(item_type="CURATED_RECORD")

    class SlowSource(_Source):
        def pages(self, route: Any) -> Iterator[CuratedPageDraft]:
            for number in range(1, 11):
                clock[0] += 5.0  # re-reading one Layer 2 page
                yield CuratedPageDraft(f"{number:06}.000", number, "a" * 64, (item,))  # type: ignore[arg-type]

    authority = _ResumeAuthority()
    executor = MaterializeCuratedRoute(
        SlowSource([]), object(), authority,  # type: ignore[arg-type]
        deadline_seconds=20.0, monotonic=lambda: clock[0],
    )  # fmt: skip
    written: list[int] = []

    def write(route: Any, draft: CuratedPageDraft, chain: str) -> str:
        written.append(draft.page_number)
        clock[0] += 1.0
        return chain

    executor._write = write  # type: ignore[method-assign]
    route = _m01_route()
    route.group_kind = group_kind
    run = executor.execute(route)
    assert written[-1] == 10 and 9 in written  # progress past the checkpoint
    assert run.item_count == 4000 + 2  # resumed from the checkpoint, not recounted
    if group_kind == "NORMALIZED_RECORDS":
        assert written == [9, 10]  # page 1 is never replayed by a multi-page group


@pytest.mark.parametrize(
    ("group_kind", "expected"), [("NORMALIZED_RECORDS", 5), ("SEMANTIC_ARTIFACTS", 2)]
)
def test_multi_page_routes_get_a_longer_write_budget(group_kind: str, expected: int) -> None:
    """Fewer, longer runs for multi-page groups: each resumed run re-reads its committed pages."""
    clock = [0.0]
    item = SimpleNamespace(item_type="CURATED_RECORD")
    drafts = [
        CuratedPageDraft(f"{n:06}.000", n, "a" * 64, (item,))  # type: ignore[arg-type]
        for n in range(1, 11)
    ]
    executor = MaterializeCuratedRoute(
        _Source(drafts), object(), _Authority(),  # type: ignore[arg-type]
        monotonic=lambda: clock[0],
    )  # fmt: skip
    written: list[int] = []

    def write(route: Any, draft: CuratedPageDraft, chain: str) -> str:
        written.append(draft.page_number)
        clock[0] += 15.0
        return chain

    executor._write = write  # type: ignore[method-assign]
    route = _m01_route()
    route.group_kind = group_kind
    run = executor.execute(route)
    assert run.status == "PARTIAL" and len(written) == expected  # 60 s vs 20 s at 15 s/page


# -- D: which relationship claims are projections of an L2-M05 relation ------------------------
def test_only_claims_with_an_exact_m05_upstream_relation_are_projections() -> None:
    projection = RelationshipClaimV1.model_construct(
        upstream_relation=SimpleNamespace(owner="L2-M05")
    )
    derived = RelationshipClaimV1.model_construct(upstream_relation=None)
    assert is_m05_relation_projection(projection)
    assert not is_m05_relation_projection(derived)  # e.g. document.policy_reference
    assert not is_m05_relation_projection(
        SimpleNamespace(upstream_relation=SimpleNamespace(owner="L2-M05"))
    )


# -- C: the audit row commits atomically with the page -----------------------------------------
def test_a_committed_page_persists_its_audit_row(write_request: CuratedWriteRequestV1) -> None:
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    ).execution_options(schema_translate_map={"layer3_curated": None})
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)
    store = compose_curated_store(
        session_factory=sessions, reference_validation=_References(), cursor_signing_key=b"k" * 32
    )
    assert store.write.write(write_request).status == "COMMITTED"
    assert store.write.write(write_request).status == "UNCHANGED"
    with sessions() as session:
        outcomes = session.execute(select(AUDIT_EVENTS.c.outcome_code)).scalars().all()
    assert sorted(outcomes) == ["COMMITTED", "UNCHANGED"]  # both were lost before
    engine.dispose()


def test_validation_right_after_registration_needs_no_round_trip() -> None:
    def no_database() -> Session:
        raise AssertionError("validation must be answered from the registration memo")

    client = CatalogAuthorityClient(no_database)
    client._remember(("org", "receipt", "c" * 64), "root", {"ev-1", "src-1"})
    answer = client.validate_references(
        organization_id="org", receipt_id="receipt", receipt_checksum="c" * 64,
        reference_set_root="root", reference_ids=("ev-1", "src-1"),
    )  # fmt: skip
    assert answer["valid"] and answer["resolved_reference_ids"] == ("ev-1", "src-1")
    with pytest.raises(AssertionError):  # an unregistered id still asks the database
        client.validate_references(
            organization_id="org", receipt_id="receipt", receipt_checksum="c" * 64,
            reference_set_root="root", reference_ids=("ev-1", "other"),
        )  # fmt: skip
    with pytest.raises(AssertionError):  # so does a different reference root
        client.validate_references(
            organization_id="org", receipt_id="receipt", receipt_checksum="c" * 64,
            reference_set_root="other-root", reference_ids=("ev-1",),
        )  # fmt: skip
