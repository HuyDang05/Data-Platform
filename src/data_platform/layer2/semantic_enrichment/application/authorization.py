"""Fail-closed semantic authorization guards."""

from dataclasses import dataclass

from data_platform.layer2.semantic_enrichment.domain.errors import (
    SemanticDomainError,
    SemanticErrorCode,
)


@dataclass(frozen=True, slots=True)
class AccessBinding:
    organization_id: str
    access_root: str
    sensitivity: int
    deny: bool = False
    revoked: bool = False


def require_access(
    requested_organization_id: str,
    source: AccessBinding,
    output: AccessBinding | None = None,
) -> None:
    if source.organization_id != requested_organization_id:
        raise SemanticDomainError(SemanticErrorCode.ORGANIZATION_MISMATCH)
    if source.deny or source.revoked:
        raise SemanticDomainError(SemanticErrorCode.REFERENCE_REVOKED)
    if output is not None:
        if output.organization_id != requested_organization_id:
            raise SemanticDomainError(SemanticErrorCode.ORGANIZATION_MISMATCH)
        if output.sensitivity < source.sensitivity:
            raise SemanticDomainError(SemanticErrorCode.REFERENCE_REVOKED)


__all__ = ["AccessBinding", "require_access"]
