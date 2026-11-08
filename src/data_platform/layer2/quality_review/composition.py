from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal, cast

from data_platform.layer2.quality_review.application.durable_review import DurableReviewService
from data_platform.layer2.quality_review.application.owner_dispatcher import OwnerOutcomeDispatcher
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


def compose_m08(
    *,
    profile: Literal["test", "development", "checkpoint", "production_like"] = "test",
    uow_factory: Callable[[], UnitOfWork] | None = None,
    owner_handlers: dict[str, OwnerHandler] | None = None,
) -> M08Composition:
    if uow_factory is None:
        if profile not in {"test", "development"}:
            raise ValueError("durable M08 unit of work is required outside local profiles")
        local_uow = InMemoryUnitOfWork()

        def create_local_uow() -> UnitOfWork:
            return cast(UnitOfWork, local_uow)

        uow_factory = create_local_uow
    owners = OwnerReviewAdapter(owner_handlers)
    return M08Composition(
        M08ServiceV1(),
        DurableReviewService(uow_factory),
        uow_factory,
        owners,
        OwnerOutcomeDispatcher(uow_factory, owners),
        M08PublicationAdapter(),
    )


__all__ = ["M08Composition", "compose_m08"]
