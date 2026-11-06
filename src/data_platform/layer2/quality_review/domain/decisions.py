"""Immutable review decision and bounded patch policy."""

from dataclasses import dataclass

from .errors import ConflictError

ALLOWED_OPS = frozenset({"test", "add", "replace", "remove"})
FORBIDDEN_PREFIXES = (
    "/id",
    "/organization",
    "/version",
    "/provenance",
    "/source",
    "/checksum",
    "/acl",
    "/confidence",
)


@dataclass(frozen=True, slots=True)
class ReviewDecision:
    decision_id: str
    task_id: str
    action: str
    reason_code: str
    request_hash: str
    actor_id: str
    patch: tuple[dict[str, object], ...] = ()

    def __post_init__(self) -> None:
        if not self.reason_code:
            raise ValueError("reason code is required")
        if len(self.patch) > 20:
            raise ValueError("patch operation limit exceeded")
        if self.action == "EDIT" and not self.patch:
            raise ValueError("EDIT requires patch")
        for operation in self.patch:
            op, path = operation.get("op"), operation.get("path")
            if (
                op not in ALLOWED_OPS
                or not isinstance(path, str)
                or path.startswith(FORBIDDEN_PREFIXES)
            ):
                raise ValueError("patch operation/path is not allowed")


def reuse_duplicate(existing: ReviewDecision, request_hash: str) -> ReviewDecision:
    if existing.request_hash != request_hash:
        raise ConflictError("L2-IDEMPOTENCY-CONFLICT")
    return existing


__all__ = ["ALLOWED_OPS", "ReviewDecision", "reuse_duplicate"]
