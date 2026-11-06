"""Bounded three-valued semantic conditions."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class TruthValue(StrEnum):
    TRUE = "TRUE"
    FALSE = "FALSE"
    UNKNOWN = "UNKNOWN"


class ConditionOperator(StrEnum):
    ATOM = "ATOM"
    AND = "AND"
    OR = "OR"
    NOT = "NOT"


def tri_not(value: TruthValue) -> TruthValue:
    if value == TruthValue.TRUE:
        return TruthValue.FALSE
    if value == TruthValue.FALSE:
        return TruthValue.TRUE
    return TruthValue.UNKNOWN


def tri_and(values: tuple[TruthValue, ...]) -> TruthValue:
    if TruthValue.FALSE in values:
        return TruthValue.FALSE
    if TruthValue.UNKNOWN in values:
        return TruthValue.UNKNOWN
    return TruthValue.TRUE


def tri_or(values: tuple[TruthValue, ...]) -> TruthValue:
    if TruthValue.TRUE in values:
        return TruthValue.TRUE
    if TruthValue.UNKNOWN in values:
        return TruthValue.UNKNOWN
    return TruthValue.FALSE


@dataclass(frozen=True, slots=True)
class Condition:
    operator: ConditionOperator
    truth_value: TruthValue
    expression_code: str | None = None
    children: tuple[Condition, ...] = ()

    def __post_init__(self) -> None:
        if self.operator == ConditionOperator.ATOM:
            if not self.expression_code or self.children:
                raise ValueError("ATOM requires an expression and no children")
        elif self.operator == ConditionOperator.NOT:
            if self.expression_code or len(self.children) != 1:
                raise ValueError("NOT requires exactly one child")
        elif self.expression_code or len(self.children) < 2:
            raise ValueError("AND/OR require at least two children")
        if self.depth > 5 or self.node_count > 50:
            raise ValueError("condition exceeds depth or node limit")

    @property
    def depth(self) -> int:
        return 1 + max((child.depth for child in self.children), default=0)

    @property
    def node_count(self) -> int:
        return 1 + sum(child.node_count for child in self.children)

    def evaluate(self) -> TruthValue:
        if self.operator == ConditionOperator.ATOM:
            return self.truth_value
        values = tuple(child.evaluate() for child in self.children)
        if self.operator == ConditionOperator.NOT:
            return tri_not(values[0])
        if self.operator == ConditionOperator.AND:
            return tri_and(values)
        return tri_or(values)


__all__ = [
    "Condition",
    "ConditionOperator",
    "TruthValue",
    "tri_and",
    "tri_not",
    "tri_or",
]
