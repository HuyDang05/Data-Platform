from typing import Literal

from ...ports.persistence import CatalogRepository


class ApplyLifecycle:
    def __init__(self, repository: CatalogRepository) -> None:
        self._repository = repository

    def execute(
        self,
        organization_id: str,
        manifest_id: str,
        version: int,
        lifecycle: Literal["SUPERSEDED", "REVOKED"],
    ) -> None:
        self._repository.set_lifecycle(organization_id, manifest_id, version, lifecycle)


__all__ = ["ApplyLifecycle"]
