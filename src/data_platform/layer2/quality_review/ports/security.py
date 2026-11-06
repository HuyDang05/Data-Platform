from typing import Protocol


class SecurityPort(Protocol):
    def authorize(
        self, organization_id: str, principal_id: str, role: str, scope_id: str
    ) -> bool: ...
    def is_revoked(self, organization_id: str, reference_id: str) -> bool: ...


__all__ = ["SecurityPort"]
