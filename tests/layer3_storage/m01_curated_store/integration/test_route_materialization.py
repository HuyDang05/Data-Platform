"""M04 route → Layer 2 public readers → M01 pages → M04 route result, on SQLite twins."""

from collections.abc import Iterator, Mapping
from typing import Any
from uuid import UUID

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from data_platform.layer2_processing.m04_cleaning_normalization.application.queries import (
    ReadCuratedBatchPage,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import DocumentElementKind
from data_platform.layer3_storage.m01_curated_store.application.materialize_route import (
    MaterializeCuratedRoute,
)
from data_platform.layer3_storage.m01_curated_store.composition import compose_curated_store
from data_platform.layer3_storage.m01_curated_store.infrastructure.adapters.layer2_pages import (
    Layer2CuratedPageSource,
)
from data_platform.layer3_storage.m01_curated_store.infrastructure.adapters.m04_metadata import (
    M04ReferenceValidationAdapter,
)
from data_platform.layer3_storage.m01_curated_store.infrastructure.db import (
    models as curated_models,
)
from data_platform.layer3_storage.m04_metadata_lineage.application.commands import (
    CoordinationSettings,
)
from data_platform.layer3_storage.m04_metadata_lineage.composition import (
    MetadataLineageComposition,
    compose_metadata_lineage,
)
from data_platform.layer3_storage.m04_metadata_lineage.domain.manifests import (
    ManifestEntry,
    ManifestIdentity,
    ManifestSnapshot,
)
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.audit import (
    AllowlistedPurposeAuthorizer,
)
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.db.models import JOBS
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.db.models import (
    Base as CatalogBase,
)
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.db.runtime import (
    CatalogRuntime,
)
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.route_authority import (
    RouteAuthorityAdapter,
)
from data_platform.layer3_storage.m04_metadata_lineage.public.v1 import (
    ManifestIntakeRequestV1,
    MaterializationRouteV1,
    RouteResultV1,
)
from tests.layer3_storage.support.layer2_fixtures import (
    ORG,
    EntityPages,
    SemanticLookup,
    V1PageStore,
    document,
    record,
    relation,
    semantic_artifact,
    sha,
    snapshot,
)

pytestmark = pytest.mark.integration
H = "a" * 64
RECORDS, TEXT, ENTITIES = UUID(int=41), UUID(int=42), UUID(int=43)
ROOT_R, ROOT_T, ROOT_E, SEM = "1" * 64, "2" * 64, "3" * 64, "4" * 64


def _engine(schema: str) -> Engine:
    return create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    ).execution_options(schema_translate_map={schema: None})


@pytest.fixture
def stores() -> Iterator[tuple[sessionmaker[Session], sessionmaker[Session]]]:
    catalog, curated = _engine("layer3_catalog"), _engine("layer3_curated")
    CatalogBase.metadata.create_all(catalog)
    curated_models.Base.metadata.create_all(curated)
    yield (
        sessionmaker(bind=catalog, expire_on_commit=False),
        sessionmaker(bind=curated, expire_on_commit=False),
    )
    catalog.dispose()
    curated.dispose()


class Reader:
    def read_exact(
        self, organization_id: str, manifest_id: str, version: int, checksum: str
    ) -> ManifestSnapshot:
        return ManifestSnapshot(
            ManifestIdentity(organization_id, "scope-a", manifest_id, version, checksum),
            "run-1",
            0,
            "PUBLISHED",
            "COMPLETE",
            "quality-1",
            H,
            (
                ManifestEntry(
                    str(RECORDS), 1, "NORMALIZED_RECORDS", ROOT_R, True, True, "L2-M04",
                    ("asset-mongo-1",),
                ),
                ManifestEntry(
                    str(TEXT), 1, "NORMALIZED_TEXT", ROOT_T, True, True, "L2-M04",
                    ("asset-pdf-1",),
                ),
                ManifestEntry(
                    str(ENTITIES), 1, "ENTITY_RESOLUTION", ROOT_E, True, True, "L2-M05",
                    ("asset-mongo-1",),
                ),
                ManifestEntry(
                    "sem-1", 1, "SEMANTIC_ARTIFACTS", SEM, True, True, "L2-M06",
                    ("asset-mongo-1",), ("evidence-1",),
                ),
            ),
        )  # fmt: skip


class NormalizedPages:
    def __init__(self) -> None:
        self._stores = {
            RECORDS: V1PageStore(
                RECORDS, ROOT_R, [(record(1), record(2, rejected=True)), (record(3),)]
            ),
            TEXT: V1PageStore(
                TEXT,
                ROOT_T,
                [
                    (
                        document(
                            9,
                            [
                                (DocumentElementKind.HEADING, "Policy"),
                                (DocumentElementKind.PARAGRAPH, "Refunds in 7 days"),
                            ],
                        ),
                    )
                ],
            ),
        }

    def __call__(self, request: Any) -> Any:
        return self._stores[request.batch_id](request)


def _entities() -> EntityPages:
    customer = snapshot("customer-1", "CUSTOMER", 100)
    order = snapshot("order-1", "ORDER", 200)
    return EntityPages(
        ENTITIES,
        ROOT_E,
        [
            ((customer,), customer.memberships, ()),
            ((order,), order.memberships, (relation(300, "PLACED", "customer-1", "order-1"),)),
        ],
    )


def _routes(
    catalog: sessionmaker[Session],
) -> tuple[MetadataLineageComposition, list[MaterializationRouteV1]]:
    published: list[tuple[str, Mapping[str, Any]]] = []
    composition = compose_metadata_lineage(
        CatalogRuntime("AVAILABLE", None, catalog),
        manifest_reader=Reader(),
        authorizer=AllowlistedPurposeAuthorizer(),
        cursor_signing_key=b"k" * 32,
        route_publisher=lambda event_type, payload: published.append((event_type, payload)),
        settings=CoordinationSettings(),
    )
    composition.register_manifest.execute(
        ManifestIntakeRequestV1(
            organization_id=ORG,
            correlation_id="corr-1",
            trigger="EVENT",
            manifest_id="manifest-1",
            manifest_version=1,
            manifest_checksum=H,
        )
    )
    assert composition.coordinate and composition.publish_outbox
    for _ in range(10):
        if composition.coordinate.execute("worker-a").status == "IDLE":
            break
    composition.publish_outbox.execute()
    return composition, _expand(item for _, item in published)


def _executor(
    composition: MetadataLineageComposition,
    curated: sessionmaker[Session],
    semantics: SemanticLookup,
) -> MaterializeCuratedRoute:
    assert composition.authority is not None
    store = compose_curated_store(
        session_factory=curated,
        reference_validation=M04ReferenceValidationAdapter(composition.authority),
        cursor_signing_key=b"k" * 32,
    )
    source = Layer2CuratedPageSource(
        normalized=ReadCuratedBatchPage(NormalizedPages()),
        entities=_entities(),
        semantics=semantics,
    )
    return MaterializeCuratedRoute(
        source, store.write, RouteAuthorityAdapter(composition.authority), deadline_seconds=60
    )


def test_every_curated_group_materializes_and_completes_the_m04_job(
    stores: tuple[sessionmaker[Session], sessionmaker[Session]],
) -> None:
    catalog, curated = stores
    composition, routes = _routes(catalog)
    assert sorted((route.group_kind, route.target_module) for route in routes) == [
        ("ENTITY_RESOLUTION", "L3-M01"),
        ("ENTITY_RESOLUTION", "L3-M03"),
        ("NORMALIZED_RECORDS", "L3-M01"),
        ("NORMALIZED_TEXT", "L3-M01"),
        ("SEMANTIC_ARTIFACTS", "L3-M01"),
    ]
    assert {
        route.source_reference_ids for route in routes if route.group_kind != "NORMALIZED_TEXT"
    } == {("asset-mongo-1",)}
    executor = _executor(
        composition, curated, SemanticLookup({"sem-1": semantic_artifact("sem-1", SEM)})
    )
    assert composition.record_route_result is not None
    runs = {}
    for route in routes:
        if route.target_module != "L3-M01":
            composition.record_route_result.execute(
                RouteResultV1(
                    organization_id=ORG,
                    route_id=route.route_id,
                    store_module=route.target_module,
                    attempt=route.attempt,
                    state="VERIFIED",
                    item_count=1,
                    item_root=sha(1),
                )
            )
            continue
        run = executor.execute(route)
        assert run.status == "COMPLETED", run.as_dict()
        assert run.result is not None
        runs[route.group_kind] = run
        replay = executor.execute(route)
        assert (replay.status, replay.result) == ("COMPLETED", run.result)
        composition.record_route_result.execute(run.result)

    assert {group: run.item_count for group, run in runs.items()} == {
        "NORMALIZED_RECORDS": 2,
        "NORMALIZED_TEXT": 2,
        "ENTITY_RESOLUTION": 5,
        "SEMANTIC_ARTIFACTS": 1,
    }
    assert runs["NORMALIZED_RECORDS"].skipped_items == 1  # the M04-rejected record
    assert runs["NORMALIZED_RECORDS"].pages == 2
    with catalog() as session:
        assert session.execute(select(JOBS.c.state)).scalar_one() == "COMPLETED"
    with curated() as session:
        objects = session.execute(
            select(curated_models.CURATED_OBJECTS.c.object_kind, func.count()).group_by(
                curated_models.CURATED_OBJECTS.c.object_kind
            )
        ).all()
    assert dict(objects) == {
        "CURATED_RECORD": 2,
        "DOCUMENT_ELEMENT": 2,
        "CANONICAL_ENTITY": 2,
        "ENTITY_MEMBER": 2,
        "ENTITY_RELATION": 1,
        "SEMANTIC_FACT": 1,
    }
    records_route = next(route for route in routes if route.group_kind == "NORMALIZED_RECORDS")
    assert composition.authority is not None
    checkpoint = composition.authority.read_checkpoint(
        route_id=records_route.route_id, organization_id=ORG
    )
    assert checkpoint is not None
    # Every page but the last is acknowledged; the final page travels with the route result
    # (a crash before the result replays it as UNCHANGED).
    assert (checkpoint["last_committed_page"], checkpoint["accumulated_count"]) == (1, 1)


def test_owner_mismatch_fails_closed_and_blocks_the_completion_receipt(
    stores: tuple[sessionmaker[Session], sessionmaker[Session]],
) -> None:
    catalog, curated = stores
    composition, routes = _routes(catalog)
    executor = _executor(
        composition, curated, SemanticLookup({"sem-1": semantic_artifact("sem-1", "5" * 64)})
    )
    semantic = next(route for route in routes if route.group_kind == "SEMANTIC_ARTIFACTS")
    run = executor.execute(semantic)
    assert (run.status, run.error_code) == ("FAILED_INTEGRITY", "L3-M01-SOURCE-INVALID")
    assert run.result is not None and run.result.state == "FAILED_INTEGRITY"
    other = next(route for route in routes if route.group_kind == "NORMALIZED_TEXT")
    wrong = other.model_copy(update={"target_module": "L3-M02"})
    assert executor.execute(wrong).error_code == "L3-M01-ROUTE-NOT-CURATED"


def _expand(payloads: Any) -> list[MaterializationRouteV1]:
    """Outbox payloads → routes (a bundle row carries several single-page routes)."""
    routes: list[MaterializationRouteV1] = []
    for payload in payloads:
        for item in payload.get("routes", [payload]):
            routes.append(MaterializationRouteV1.model_validate(item))
    return routes
