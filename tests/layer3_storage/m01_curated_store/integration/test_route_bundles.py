"""M01 route bundles: the set-based path must equal the single-page path, row for row."""

from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy import create_engine, func, select, update
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from data_platform.layer3_storage.m01_curated_store.application.commands.write_page import (
    WriteCuratedPage,
)
from data_platform.layer3_storage.m01_curated_store.application.materialize_route import (
    CuratedRouteRun,
    MaterializeCuratedBundle,
)
from data_platform.layer3_storage.m01_curated_store.domain.errors import IntegrityConflict
from data_platform.layer3_storage.m01_curated_store.infrastructure.audit import MemoryAuditAppender
from data_platform.layer3_storage.m01_curated_store.infrastructure.db.bulk import (
    SqlCuratedBundleWriter,
    page_key,
)
from data_platform.layer3_storage.m01_curated_store.infrastructure.db.models import (
    ARTIFACT_VERSIONS,
    AUDIT_EVENTS,
    CURATED_OBJECTS,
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

pytestmark = pytest.mark.integration


class _References:
    def __init__(self, valid: bool = True) -> None:
        self.valid, self.calls = valid, 0

    def validate(self, **values: object) -> ReferenceValidationResult:
        self.calls += 1
        refs = values["reference_ids"]
        assert isinstance(refs, tuple)
        return ReferenceValidationResult(self.valid, refs if self.valid else ())


def _variant(request: CuratedWriteRequestV1, index: int) -> CuratedWriteRequestV1:
    item = request.items[0].model_copy(update={"row_key": f"customer:{index:03d}"})
    return request.model_copy(
        update={
            "artifact_id": f"artifact-{index}",
            "artifact_checksum": f"{index:x}".rjust(64, "b"),
            "page_key": "000001.000",
            "idempotency_key": f"route-{index}:000001.000",
            "items": (item,),
        }
    )


def _counts(session: Session) -> tuple[int, ...]:
    return tuple(
        int(session.execute(select(func.count()).select_from(table)).scalar_one())
        for table in (ARTIFACT_VERSIONS, CURATED_OBJECTS, MEMBERSHIPS, PAGE_RECEIPTS, AUDIT_EVENTS)
    )


def test_a_bundle_writes_exactly_what_the_single_path_writes(
    sqlite_session: Session, write_request: CuratedWriteRequestV1
) -> None:
    requests = [_variant(write_request, index) for index in range(3)]
    references = _References()
    outcome = SqlCuratedBundleWriter(sqlite_session).write_pages(requests, references)
    assert [outcome[page_key(r)].status for r in requests] == ["COMMITTED"] * 3
    assert references.calls == 1  # one validation for the whole bundle
    assert _counts(sqlite_session) == (3, 3, 3, 3, 3)
    states = set(sqlite_session.execute(select(ARTIFACT_VERSIONS.c.state)).scalars())
    assert states == {"VERIFIED"}
    single = WriteCuratedPage(
        SqlCuratedRepository(sqlite_session), _References(), MemoryAuditAppender()
    ).execute(requests[0])
    assert single.status == "UNCHANGED"  # the single path agrees on identity and root
    assert single.item_root == outcome[page_key(requests[0])].item_root


def test_a_replayed_bundle_is_unchanged_and_a_mixed_bundle_writes_only_new_pages(
    sqlite_session: Session, write_request: CuratedWriteRequestV1
) -> None:
    writer = SqlCuratedBundleWriter(sqlite_session)
    first = [_variant(write_request, index) for index in range(2)]
    writer.write_pages(first, _References())
    mixed = [*first, _variant(write_request, 7)]
    outcome = writer.write_pages(mixed, _References())
    assert [outcome[page_key(r)].status for r in mixed] == ["UNCHANGED", "UNCHANGED", "COMMITTED"]
    assert _counts(sqlite_session)[:4] == (3, 3, 3, 3)


def test_a_conflicting_page_fails_the_whole_bundle_without_partial_rows(
    write_request: CuratedWriteRequestV1,
) -> None:
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    ).execution_options(schema_translate_map={"layer3_curated": None})
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)
    with sessions() as session:
        SqlCuratedBundleWriter(session).write_pages([_variant(write_request, 1)], _References())
    with sessions() as session:
        before = _counts(session)
    drifted = _variant(write_request, 1).model_copy(update={"page_checksum": "9" * 64})
    for bundle, references in (
        ([_variant(write_request, 2), drifted], _References()),
        ([_variant(write_request, 3)], _References(valid=False)),  # unvalidated reference
    ):
        with sessions() as session, pytest.raises(IntegrityConflict):
            SqlCuratedBundleWriter(session).write_pages(bundle, references)
        with sessions() as session:
            assert _counts(session) == before  # nothing of the failed bundle landed
    engine.dispose()


def test_a_bundle_carries_unchanged_artifacts_of_an_activated_manifest(
    sqlite_session: Session, write_request: CuratedWriteRequestV1
) -> None:
    writer = SqlCuratedBundleWriter(sqlite_session)
    requests = [_variant(write_request, index) for index in range(3)]
    written = writer.write_pages(requests, _References())
    sqlite_session.execute(update(MEMBERSHIPS).values(state="CURRENT"))
    sqlite_session.commit()
    routes = [
        SimpleNamespace(
            organization_id=r.organization_id, route_id=f"route-{i}", correlation_id="c",
            scope_key=r.scope_key, manifest_id=r.manifest_id,
            manifest_version=r.manifest_version + 1, manifest_checksum="c" * 64,
            group_kind=r.group_kind, artifact_id=r.artifact_id,
            artifact_version=r.artifact_version,
            artifact_checksum=r.artifact_checksum if i else "d" * 64,  # #0 changed
            reference_receipt_id="receipt-2",
        )
        for i, r in enumerate(requests)
    ]  # fmt: skip
    carried = writer.carry_forward(routes)
    assert set(carried) == {"route-1", "route-2"}
    assert carried["route-1"] == ((1, written[page_key(requests[1])].item_root),)
    new_members = sqlite_session.execute(
        select(func.count())
        .select_from(MEMBERSHIPS)
        .where(MEMBERSHIPS.c.manifest_version == write_request.manifest_version + 1)
    ).scalar_one()
    assert new_members == 2
    assert writer.carry_forward(routes) == {}  # pages now exist: a replay takes the page path


# -- executor ------------------------------------------------------------------------------
class _Single:
    def __init__(self) -> None:
        self.ran: list[str] = []

    def execute(self, route: Any) -> CuratedRouteRun:
        self.ran.append(route.route_id)
        return CuratedRouteRun("COMPLETED", route.route_id, 1, 1, 0)


class _Source:
    def __init__(self, drafts: dict[str, Any]) -> None:
        self.drafts = drafts

    def semantic_bundle(self, routes: Any) -> dict[str, Any]:
        return {route.route_id: self.drafts[route.route_id] for route in routes}


class _Authority:
    def __init__(self) -> None:
        self.registrations = 0

    def register_references(self, route: Any, references: Any) -> None:
        self.registrations += 1


def _route(index: int, group: str = "SEMANTIC_ARTIFACTS") -> Any:
    receipt = SimpleNamespace(
        receipt_id="r", receipt_checksum="a" * 64, reference_set_root="b" * 64
    )
    return SimpleNamespace(
        target_module="L3-M01", group_kind=group, route_id=f"{index}" * 64, organization_id="o",
        attempt=0, reference_validation_receipt=receipt,
    )  # fmt: skip


def test_a_failing_bundle_write_falls_back_to_the_single_path_route_by_route() -> None:
    def broken(requests: Any) -> Any:
        raise RuntimeError("database hiccup")

    skipped = CuratedPageDraft("000001.000", 1, "a" * 64, (), skipped_items=1)
    routes = [_route(1), _route(2), _route(3, "NORMALIZED_RECORDS")]
    single = _Single()
    bundle = MaterializeCuratedBundle(
        single,  # type: ignore[arg-type]
        _Source({routes[0].route_id: skipped, routes[1].route_id: object()}),
        _Authority(),  # type: ignore[arg-type]
        write_many=broken,
    )
    runs = bundle.execute(routes)  # type: ignore[arg-type]
    assert [run.status for run in runs] == ["COMPLETED"] * 3
    # the non-semantic route always runs alone; route 2 (unbuildable draft) falls back too,
    # route 1 was already verified as a skipped projection before the failure
    assert single.ran == [routes[2].route_id, routes[1].route_id]
    assert runs[0].skipped_items == 1 and runs[0].item_count == 0
