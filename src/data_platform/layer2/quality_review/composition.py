from dataclasses import dataclass

from data_platform.layer2.quality_review.infrastructure.adapters.owners import OwnerReviewAdapter
from data_platform.layer2.quality_review.infrastructure.adapters.publication import (
    M08PublicationAdapter,
)
from data_platform.layer2.quality_review.infrastructure.db import InMemoryUnitOfWork
from data_platform.layer2.quality_review.public.v1.service import M08ServiceV1


@dataclass(slots=True)
class M08Composition:
    service: M08ServiceV1
    uow: InMemoryUnitOfWork
    owners: OwnerReviewAdapter
    publication: M08PublicationAdapter


def compose_m08() -> M08Composition:
    return M08Composition(
        M08ServiceV1(), InMemoryUnitOfWork(), OwnerReviewAdapter(), M08PublicationAdapter()
    )


__all__ = ["M08Composition", "compose_m08"]
