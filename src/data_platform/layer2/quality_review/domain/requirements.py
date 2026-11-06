"""Review requirement identity and intake deduplication."""

from dataclasses import dataclass

from .canonicalization import canonical_hash


def requirement_id(
    org: str, producer: str, target_version: str, issue_set_hash: str, policy_root: str
) -> str:
    return canonical_hash(
        "L2-M08-REQUIREMENT-V1", [org, producer, target_version, issue_set_hash, policy_root]
    )


@dataclass(frozen=True, slots=True)
class ReviewRequirement:
    requirement_id: str
    organization_id: str
    target_id: str
    target_version: int
    generation: int
    issue_codes: tuple[str, ...]
    allowed_actions: tuple[str, ...]
    required_role: str
    blocking: bool

    def __post_init__(self) -> None:
        if not self.issue_codes or len(set(self.issue_codes)) != len(self.issue_codes):
            raise ValueError("issue codes must be non-empty and unique")


__all__ = ["ReviewRequirement", "requirement_id"]
