"""Deterministic frozen-corpus quality, grounding, calibration and cost metrics."""

from dataclasses import dataclass
from math import sqrt


@dataclass(frozen=True, slots=True)
class EvaluationMetrics:
    precision: float
    recall: float
    f1: float
    grounding_rate: float
    mean_cost_microunits: float
    wilson_lower_bound: float


def evaluate(
    expected: set[str],
    predicted: set[str],
    grounded: set[str],
    costs: tuple[int, ...],
) -> EvaluationMetrics:
    true_positive = len(expected & predicted)
    precision = true_positive / len(predicted) if predicted else 1.0
    recall = true_positive / len(expected) if expected else 1.0
    f1 = 0.0 if precision + recall == 0 else 2 * precision * recall / (precision + recall)
    grounding = len(predicted & grounded) / len(predicted) if predicted else 1.0
    sample = len(predicted)
    if sample == 0:
        lower = 1.0
    else:
        z = 1.96
        center = precision + z * z / (2 * sample)
        margin = z * sqrt((precision * (1 - precision) + z * z / (4 * sample)) / sample)
        lower = (center - margin) / (1 + z * z / sample)
    return EvaluationMetrics(
        precision,
        recall,
        f1,
        grounding,
        sum(costs) / len(costs) if costs else 0.0,
        lower,
    )


__all__ = ["EvaluationMetrics", "evaluate"]
