from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal, cast

from data_platform.layer2.quality_review.application.durable_review import DurableReviewService
from data_platform.layer2.quality_review.application.owner_dispatcher import OwnerOutcomeDispatcher
from data_platform.layer2.quality_review.application.queries.list_layer3_manifests import (
    ListLayer3Manifests,
)
from data_platform.layer2.quality_review.application.queries.read_layer3_manifest import (
    ReadLayer3Manifest,
)
from data_platform.layer2.quality_review.application.thesis_quality import (
    EvaluateRunQuality,
    ThesisQualityQueries,
    ThesisReviewService,
)
from data_platform.layer2.quality_review.application.thesis_rules import (
    BUNDLE,
    DESCRIPTIONS,
    RULE_NAMES,
    SCOPES,
)
from data_platform.layer2.quality_review.infrastructure.adapters.owners import (
    OwnerHandler,
    OwnerReviewAdapter,
)
from data_platform.layer2.quality_review.infrastructure.adapters.publication import (
    M08PublicationAdapter,
)
from data_platform.layer2.quality_review.infrastructure.db import InMemoryUnitOfWork
from data_platform.layer2.quality_review.ports.persistence import UnitOfWork
from data_platform.layer2.quality_review.public.v1.service import M08ServiceV1


@dataclass(slots=True)
class M08Composition:
    service: M08ServiceV1
    durable_review: DurableReviewService
    uow_factory: Callable[[], UnitOfWork]
    owners: OwnerReviewAdapter
    owner_dispatcher: OwnerOutcomeDispatcher
    publication: M08PublicationAdapter
    manifest_reader: ReadLayer3Manifest
    #: Published-manifest cursor for L3-M04 reconciliation (``PublishedManifestCursorReaderV2``).
    manifest_cursor: ListLayer3Manifests


class _UowManifestLookup:
    def __init__(self, uow_factory: Callable[[], UnitOfWork]) -> None:
        self._uow_factory = uow_factory

    def get_manifest(self, organization_id: str, manifest_id: str, version: int) -> Any | None:
        del version
        with self._uow_factory() as uow:
            return uow.publication.get_manifest(organization_id, manifest_id)

    def list_manifest_page(
        self,
        organization_id: str,
        *,
        after: tuple[str, str] | None,
        states: tuple[str, ...],
        limit: int,
    ) -> tuple[tuple[str, Any], ...]:
        with self._uow_factory() as uow:
            return uow.publication.list_manifest_page(
                organization_id, after=after, states=states, limit=limit
            )

    def manifest_states(
        self, organization_id: str, manifest_ids: tuple[str, ...]
    ) -> dict[str, tuple[int, str]]:
        with self._uow_factory() as uow:
            return uow.publication.manifest_states(organization_id, manifest_ids)


def compose_m08(
    *,
    profile: Literal["test", "ci", "development", "checkpoint", "production_like"] = "test",
    uow_factory: Callable[[], UnitOfWork] | None = None,
    owner_handlers: dict[str, OwnerHandler] | None = None,
) -> M08Composition:
    if uow_factory is None:
        if profile not in {"test", "ci", "development"}:
            raise ValueError("durable M08 unit of work is required outside local profiles")
        local_uow = InMemoryUnitOfWork()

        def create_local_uow() -> UnitOfWork:
            return cast(UnitOfWork, local_uow)

        uow_factory = create_local_uow
    owners = OwnerReviewAdapter(owner_handlers)
    return M08Composition(
        service=M08ServiceV1(),
        durable_review=DurableReviewService(uow_factory),
        uow_factory=uow_factory,
        owners=owners,
        owner_dispatcher=OwnerOutcomeDispatcher(uow_factory, owners),
        publication=M08PublicationAdapter(),
        manifest_reader=ReadLayer3Manifest(_UowManifestLookup(uow_factory)),
        manifest_cursor=ListLayer3Manifests(_UowManifestLookup(uow_factory)),
    )


@dataclass(frozen=True, slots=True)
class ThesisQualityRuntime:
    """Thesis M08: run evaluation + accepted-view manifest + M06 review effects."""

    uow_factory: Callable[[], Any]
    evaluate: Any
    reviews: Any
    queries: Any
    bundle_id: str
    bundle_checksum: str
    #: Public description of every rule (id, dimension, blocking, waiver, scope).
    rules: tuple[dict[str, Any], ...] = ()


def build_thesis_quality_runtime(
    *,
    uow_factory: Callable[[], Any],
    reader: Any,
    owner: Any | None,
) -> ThesisQualityRuntime:
    return ThesisQualityRuntime(
        uow_factory=uow_factory,
        evaluate=EvaluateRunQuality(uow_factory, reader),
        reviews=ThesisReviewService(uow_factory, owner),
        queries=ThesisQualityQueries(uow_factory),
        bundle_id=BUNDLE.bundle_id,
        bundle_checksum=BUNDLE.checksum,
        rules=tuple(
            {
                "rule_id": rule.rule_id,
                "name": RULE_NAMES[rule.rule_id],
                "dimension": rule.dimension.value,
                "blocking": rule.blocking,
                "waiver_policy": rule.waiver_policy.value,
                "weight": rule.weight,
                "scope": SCOPES[rule.rule_id],
                "description": DESCRIPTIONS[rule.rule_id],
            }
            for rule in BUNDLE.rules
        ),
    )


__all__ = [
    "M08Composition",
    "ThesisQualityRuntime",
    "build_thesis_quality_runtime",
    "compose_m08",
]
