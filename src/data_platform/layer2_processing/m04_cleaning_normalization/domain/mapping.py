"""Exact versioned source-to-canonical mapping selection."""

from dataclasses import dataclass

from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    MappingPolicyV1,
    MappingRuleV1,
)


@dataclass(frozen=True, slots=True)
class MappingDecision:
    rule: MappingRuleV1 | None
    observation_code: str | None = None
    review_required: bool = False


def select_rule(policy: MappingPolicyV1, source_path: str) -> MappingDecision:
    matches = tuple(rule for rule in policy.rules if source_path in rule.source_paths)
    if len(matches) > 1:
        raise ValueError("mapping policy has duplicate source paths")
    if matches:
        return MappingDecision(matches[0])
    if policy.unknown_field_action.value == "REJECT":
        return MappingDecision(None, "UNMAPPED_FIELD", False)
    if policy.unknown_field_action.value == "IGNORE":
        return MappingDecision(None)
    return MappingDecision(None, "UNMAPPED_FIELD", True)


def map_enum(rule: MappingRuleV1, raw: str) -> tuple[str | None, str | None]:
    mapping = dict(rule.enum_map)
    return (mapping[raw], None) if raw in mapping else (None, "UNMAPPED_ENUM")


__all__ = ["MappingDecision", "map_enum", "select_rule"]
