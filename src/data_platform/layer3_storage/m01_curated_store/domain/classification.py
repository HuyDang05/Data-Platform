"""Classification rules for curated items (framework-free).

M04 normalized fields carry their owner-bound classification. M05 entities/relations and M06
semantic facts carry none, so M01 applies one named, versioned Layer 3 policy instead of guessing.
"""

LEVEL_ORDER: tuple[str, ...] = ("PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED")

#: Policy for derived items whose producer publishes no classification.
DERIVED_ITEM_LEVEL = "INTERNAL"
DERIVED_ITEM_BINDING = "l3-m01-derived-item-classification:v1"


def strictest(levels: tuple[str, ...]) -> str:
    """The most restrictive level of a non-empty set; unknown levels fail closed."""
    if not levels or any(level not in LEVEL_ORDER for level in levels):
        raise ValueError("unknown or empty classification")
    return max(levels, key=LEVEL_ORDER.index)


__all__ = ["DERIVED_ITEM_BINDING", "DERIVED_ITEM_LEVEL", "LEVEL_ORDER", "strictest"]
