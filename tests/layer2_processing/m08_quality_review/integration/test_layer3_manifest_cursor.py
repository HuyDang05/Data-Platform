"""L2-M08 published-manifest cursor for L3-M04 reconciliation, on SQLite and in memory."""

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import sessionmaker

from data_platform.layer2_processing.m08_quality_review.composition import compose_m08
from data_platform.layer2_processing.m08_quality_review.domain.artifacts import (
    ArtifactEntry,
    ArtifactGroup,
)
from data_platform.layer2_processing.m08_quality_review.domain.manifests import (
    ArtifactManifest,
    ManifestLifecycle,
)
from data_platform.layer2_processing.m08_quality_review.infrastructure.db.models import Base
from data_platform.layer2_processing.m08_quality_review.infrastructure.db.unit_of_work import (
    SqlAlchemyUnitOfWork,
)
from data_platform.layer2_processing.m08_quality_review.public.v2 import (
    PublishedManifestCursorRequestV2,
    PublishedManifestLifecycleRequestV2,
)

pytestmark = pytest.mark.integration
H = "a" * 64


def _manifest(index: int, lifecycle: ManifestLifecycle, org: str = "org-a") -> ArtifactManifest:
    entry = ArtifactEntry(
        f"logical-{index}", f"artifact-{index}", 1, "NORMALIZED_TEXT", H, 10, "L2-M04", True,
        "catalog-1", "STANDARD", ("evidence-1",), ("source-1",),
    )  # fmt: skip
    return ArtifactManifest(
        f"manifest-{index:02d}", "logical-manifest", 1, org, f"run-{index}", 0,
        f"scope-{index % 2}",
        (ArtifactGroup("NORMALIZED_TEXT", True, True, (entry,), "applicable"),),
        (), "report-1", H, "COMPLETE", lifecycle=lifecycle,
    )  # fmt: skip


def _sqlite_factory(tmp_path: Path) -> Callable[[], Any]:
    engine: Engine = create_engine(f"sqlite+pysqlite:///{tmp_path / 'main.db'}")
    schema = tmp_path / "layer2.db"

    @event.listens_for(engine, "connect")
    def attach(dbapi_connection: object, _: object) -> None:
        dbapi_connection.execute(f"ATTACH DATABASE '{schema.as_posix()}' AS layer2_processing")  # type: ignore[attr-defined]

    Base.metadata.create_all(engine)
    sessions = sessionmaker(engine, expire_on_commit=False)
    return lambda: SqlAlchemyUnitOfWork(sessions)


@pytest.fixture(params=["memory", "sqlite"])
def m08(request: pytest.FixtureRequest, tmp_path: Path) -> Any:
    if request.param == "memory":
        return compose_m08()
    return compose_m08(uow_factory=_sqlite_factory(tmp_path))


def _save(m08: Any, *manifests: ArtifactManifest) -> None:
    with m08.uow_factory() as uow:
        for manifest in manifests:
            uow.publication.save_manifest(manifest)
        uow.commit()


def test_cursor_pages_public_manifests_and_resumes_after_the_last_item(m08: Any) -> None:
    published = [_manifest(index, ManifestLifecycle.PUBLISHED) for index in range(5)]
    draft = _manifest(9, ManifestLifecycle.DRAFT)
    foreign = _manifest(7, ManifestLifecycle.PUBLISHED, org="org-b")
    _save(m08, *published, draft, foreign)
    cursor = m08.manifest_cursor

    seen: list[str] = []
    token = None
    for _ in range(5):
        page = cursor.list_published(
            PublishedManifestCursorRequestV2(organization_id="org-a", cursor=token, page_size=2)
        )
        seen.extend(item.manifest_id for item in page.items)
        if page.next_cursor is not None:
            token = page.next_cursor
        if len(page.items) < 2:
            break
    assert seen == [manifest.manifest_id for manifest in published]  # no draft, no other org
    first = cursor.list_published(
        PublishedManifestCursorRequestV2(organization_id="org-a", page_size=1)
    ).items[0]
    assert (first.manifest_version, first.content_checksum, first.scope_key) == (
        1,
        published[0].content_checksum,
        "scope-0",
    )

    # Caught up: the saved position yields nothing until a new manifest is published.
    empty = cursor.list_published(
        PublishedManifestCursorRequestV2(organization_id="org-a", cursor=token, page_size=2)
    )
    assert empty.items == () and empty.next_cursor is None
    _save(m08, _manifest(5, ManifestLifecycle.PUBLISHED))
    fresh = cursor.list_published(
        PublishedManifestCursorRequestV2(organization_id="org-a", cursor=token, page_size=2)
    )
    assert [item.manifest_id for item in fresh.items] == ["manifest-05"]

    with pytest.raises(ValueError, match="CURSOR-INVALID"):  # tenant-bound cursor
        cursor.list_published(
            PublishedManifestCursorRequestV2(organization_id="org-b", cursor=token)
        )


def test_lifecycle_lookup_reports_supersede_and_revoke_without_payload(m08: Any) -> None:
    first, second = (_manifest(index, ManifestLifecycle.PUBLISHED) for index in (1, 2))
    _save(m08, first, second, _manifest(3, ManifestLifecycle.COMMITTING))
    _save(m08, replace(first, lifecycle=ManifestLifecycle.SUPERSEDED))
    _save(m08, replace(second, lifecycle=ManifestLifecycle.REVOKED))
    page = m08.manifest_cursor.read_lifecycles(
        PublishedManifestLifecycleRequestV2(
            organization_id="org-a",
            manifest_ids=("manifest-01", "manifest-02", "manifest-03", "manifest-404"),
        )
    )
    assert {(item.manifest_id, item.lifecycle) for item in page.items} == {
        ("manifest-01", "SUPERSEDED"),
        ("manifest-02", "REVOKED"),
    }  # an unpublished or unknown manifest is omitted, never fabricated
