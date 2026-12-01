from ...ports.audit import Authorizer, require_authorized
from ...ports.persistence import CatalogRepository
from ...public.v1.resync import ResyncCommandV1, ResyncResultV1


class ResyncManifest:
    def __init__(self, repository: CatalogRepository, authorizer: Authorizer) -> None:
        self._repository = repository
        self._authorizer = authorizer

    def execute(self, command: ResyncCommandV1) -> ResyncResultV1:
        require_authorized(
            self._authorizer,
            command.organization_id,
            command.principal_id,
            command.purpose_code,
            "RESYNC",
        )
        resync_id = self._repository.save_resync(command)
        return ResyncResultV1(
            organization_id=command.organization_id,
            correlation_id=command.correlation_id,
            resync_id=resync_id,
            state="ACCEPTED",
        )


__all__ = ["ResyncManifest"]
