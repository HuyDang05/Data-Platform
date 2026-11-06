from data_platform.layer2.quality_review.domain.errors import UnauthorizedError

from .models import Principal


def require_authorized(principal: Principal, organization_id: str, role: str, scope: str) -> None:
    if (
        principal.organization_id != organization_id
        or role not in principal.roles
        or scope not in principal.scopes
    ):
        raise UnauthorizedError("principal is not authorized for review scope")


__all__ = ["require_authorized"]
