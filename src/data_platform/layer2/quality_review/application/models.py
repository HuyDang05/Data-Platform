from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Principal:
    principal_id: str
    organization_id: str
    roles: frozenset[str]
    scopes: frozenset[str]


@dataclass(frozen=True, slots=True)
class AcceptedResult:
    resource_id: str
    version: int
    state: str


__all__ = ["AcceptedResult", "Principal"]
