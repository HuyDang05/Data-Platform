"""Organization and action authorization policies."""

from __future__ import annotations

from data_platform.layer1.source_registry.application.models import AccessContext
from data_platform.layer1.source_registry.domain.enums import AllowedAction, SourceLifecycle
from data_platform.layer1.source_registry.domain.errors import SourceRegistryError

PLATFORM_ADMIN = "PLATFORM_ADMIN"
INTEGRATION_ENGINEER = "INTEGRATION_ENGINEER"
DATA_OWNER = "DATA_OWNER"
INTEGRATION_WRITE = "integration:write"


def require_same_organization(context: AccessContext, organization_id: str) -> None:
    if context.organization_id != organization_id:
        raise SourceRegistryError(
            "L1-FORBIDDEN", "action is not authorized", status=403, safe_details={"scope": "denied"}
        )


def require_write(context: AccessContext) -> None:
    if not context.roles.intersection({PLATFORM_ADMIN, INTEGRATION_ENGINEER, INTEGRATION_WRITE}):
        raise SourceRegistryError("L1-FORBIDDEN", "action is not authorized", status=403)


def require_admin(context: AccessContext) -> None:
    if PLATFORM_ADMIN not in context.roles:
        raise SourceRegistryError("L1-FORBIDDEN", "action is not authorized", status=403)


def allowed_actions(
    context: AccessContext, lifecycle: SourceLifecycle
) -> tuple[AllowedAction, ...]:
    actions = [AllowedAction.READ]
    if lifecycle is SourceLifecycle.ARCHIVED:
        return tuple(actions)
    if context.roles.intersection({PLATFORM_ADMIN, INTEGRATION_ENGINEER, INTEGRATION_WRITE}):
        actions.extend(
            [AllowedAction.UPDATE_METADATA, AllowedAction.CREATE_CONFIG, AllowedAction.PUBLISH]
        )
    if PLATFORM_ADMIN in context.roles:
        if lifecycle is SourceLifecycle.ACTIVE:
            actions.append(AllowedAction.DISABLE)
        if lifecycle in {SourceLifecycle.DRAFT, SourceLifecycle.DISABLED}:
            actions.append(AllowedAction.ARCHIVE)
    return tuple(actions)
