from data_platform.layer2_processing.m05_entity_resolution.ports import UnitOfWorkFactory
from data_platform.layer2_processing.m05_entity_resolution.public.v1 import (
    EntityResolutionBatchPageV1,
    EntityResolutionBatchReadRequestV1,
)


class ReadResolutionPage:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self.uow_factory = uow_factory

    def __call__(self, request: EntityResolutionBatchReadRequestV1) -> EntityResolutionBatchPageV1:
        with self.uow_factory() as uow:
            page = uow.store.read_page(request)
            if page is None:
                raise ValueError("L2-M05-NOT-FOUND")
            return page
