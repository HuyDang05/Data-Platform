"""Organization, role, action, and audience authorization."""

from .models import AccessContext

ROLE_ACTIONS = {
    "source-admin": frozenset({"validate", "discover", "publish", "read", "manage-reference"}),
    "source-operator": frozenset({"validate", "discover", "read"}),
    "source-viewer": frozenset({"read"}),
    "layer2-workload": frozenset({"resolve-reference"}),
}


class AccessDenied(PermissionError):
    """Non-disclosing denial used for foreign or unauthorized resources."""


def authorize(
    context: AccessContext,
    *,
    action: str,
    resource_organization_id: str,
    audience: str | None = None,
) -> None:
    if context.organization_id != resource_organization_id:
        raise AccessDenied("resource not found")
    if audience is not None and context.audience != audience:
        raise AccessDenied("resource not found")
    if not any(action in ROLE_ACTIONS.get(role, ()) for role in context.roles):
        raise AccessDenied("resource not found")
