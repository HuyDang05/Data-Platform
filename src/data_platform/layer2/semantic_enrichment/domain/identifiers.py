"""Organization-scoped immutable semantic identifiers."""

from dataclasses import dataclass


def _required(value: str, field: str) -> None:
    if not value or len(value) > 128:
        raise ValueError(f"{field} must contain 1..128 characters")


@dataclass(frozen=True, slots=True)
class SemanticIdentity:
    organization_id: str
    logical_id: str
    artifact_id: str
    version: int
    predecessor_id: str | None = None

    def __post_init__(self) -> None:
        _required(self.organization_id, "organization_id")
        _required(self.logical_id, "logical_id")
        _required(self.artifact_id, "artifact_id")
        if self.version < 1:
            raise ValueError("version must be positive")
        if (self.version == 1) != (self.predecessor_id is None):
            raise ValueError("only version 1 omits predecessor_id")
        if self.predecessor_id == self.artifact_id:
            raise ValueError("artifact cannot supersede itself")


@dataclass(frozen=True, slots=True)
class SessionIdentity:
    organization_id: str
    run_id: str
    step_id: str
    generation: int

    def __post_init__(self) -> None:
        for field, value in (
            ("organization_id", self.organization_id),
            ("run_id", self.run_id),
            ("step_id", self.step_id),
        ):
            _required(value, field)
        if self.generation < 0:
            raise ValueError("generation cannot be negative")


@dataclass(frozen=True, slots=True)
class WorkIdentity:
    session: SessionIdentity
    work_unit_id: str
    effect_key: str

    def __post_init__(self) -> None:
        _required(self.work_unit_id, "work_unit_id")
        if len(self.effect_key) != 64:
            raise ValueError("effect_key must be a SHA-256 digest")


__all__ = ["SemanticIdentity", "SessionIdentity", "WorkIdentity"]
