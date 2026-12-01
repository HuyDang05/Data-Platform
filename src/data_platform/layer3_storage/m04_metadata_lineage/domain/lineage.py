from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True, slots=True)
class LineageEdge:
    organization_id: str
    edge_id: str
    from_id: str
    to_id: str
    kind: Literal[
        "MATERIALIZED_FROM",
        "SUPPORTED_BY",
        "CITES",
        "DERIVED_FROM",
        "SOURCED_FROM",
        "PRODUCED_BY_RUN",
        "GOVERNED_BY_MANIFEST",
        "SUPERSEDES",
    ]
    checksum: str
    required: bool
    state: Literal["VERIFIED", "BROKEN", "REVOKED"]
    missing_reason: str | None = None

    def __post_init__(self) -> None:
        for endpoint in (self.from_id, self.to_id):
            prefix = endpoint.split(":", 1)[0]
            if prefix.startswith("org-") and prefix != self.organization_id:
                raise ValueError("LINEAGE_TENANT_MISMATCH")
        if self.state == "BROKEN" and not self.missing_reason:
            raise ValueError("BROKEN_EDGE_REQUIRES_REASON")


def trace_completeness(
    edges: tuple[LineageEdge, ...],
) -> tuple[Literal["COMPLETE", "PARTIAL", "MISSING"], tuple[str, ...]]:
    missing = tuple(
        sorted(
            {
                edge.missing_reason
                for edge in edges
                if edge.state == "BROKEN" and edge.missing_reason
            }
        )
    )
    if any(edge.required and edge.state == "BROKEN" for edge in edges):
        return "MISSING", missing
    if missing:
        return "PARTIAL", missing
    return "COMPLETE", ()


__all__ = ["LineageEdge", "trace_completeness"]
