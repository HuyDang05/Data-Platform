class StaticSecurityAdapter:
    def __init__(
        self, grants: set[tuple[str, str, str, str]], revoked: set[tuple[str, str]] | None = None
    ) -> None:
        self.grants = grants
        self.revoked = revoked or set()

    def authorize(self, organization_id: str, principal_id: str, role: str, scope_id: str) -> bool:
        return (organization_id, principal_id, role, scope_id) in self.grants

    def is_revoked(self, organization_id: str, reference_id: str) -> bool:
        return (organization_id, reference_id) in self.revoked


__all__ = ["StaticSecurityAdapter"]
