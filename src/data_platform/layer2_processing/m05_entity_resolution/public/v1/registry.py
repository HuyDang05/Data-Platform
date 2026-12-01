"""DRAFT L2-M05 v1 contract registry."""

SUPPORTED_CONTRACTS = frozenset(
    {
        "ENTITY_RESOLUTION_POLICY:1.0",
        "ENTITY_MEMBER_VERSION:1.0",
        "ENTITY_CANDIDATE:1.0",
        "CANDIDATE_FEATURE_VECTOR:1.0",
        "ENTITY_LINK_DECISION:1.0",
        "ENTITY_REVIEW_REQUIREMENT:1.0",
        "CANONICAL_ENTITY_SNAPSHOT:1.0",
        "ENTITY_RELATION:1.0",
        "ENTITY_TRANSITION:1.0",
        "ENTITY_RESOLUTION_EVALUATION:1.0",
        "ENTITY_RESOLUTION_CHECKPOINT:1.0",
        "ENTITY_RESOLUTION_BATCH_REFERENCE:1.0",
        "ENTITY_RESOLUTION_BATCH_PAGE:1.0",
        "DECIDE_ENTITY_REVIEW:1.0",
        "ENTITY_REVIEW_DECISION:1.0",
    }
)


def supports(message_type: str, version: str) -> bool:
    return f"{message_type}:{version}" in SUPPORTED_CONTRACTS


__all__ = ["SUPPORTED_CONTRACTS", "supports"]
