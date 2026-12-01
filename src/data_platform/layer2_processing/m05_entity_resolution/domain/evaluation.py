"""Exact gold-fixture evaluation and promotion gating."""

from dataclasses import dataclass

from .canonicalization import digest, round_half_even


@dataclass(frozen=True, slots=True)
class Metrics:
    tp: int
    fp: int
    tn: int
    fn: int
    precision_bp: int
    recall_bp: int
    candidate_recall_bp: int
    false_merge_bp: int
    false_split_bp: int
    checksum: str


def evaluate(
    gold_positive: set[tuple[str, str]],
    gold_negative: set[tuple[str, str]],
    predicted_links: set[tuple[str, str]],
    candidates: set[tuple[str, str]],
) -> Metrics:
    tp = len(predicted_links & gold_positive)
    fp = len(predicted_links & gold_negative)
    fn = len(gold_positive - predicted_links)
    tn = len(gold_negative - predicted_links)

    def ratio(numerator: int, denominator: int) -> int:
        return 0 if denominator == 0 else round_half_even(numerator * 10_000, denominator)

    values = (
        tp,
        fp,
        tn,
        fn,
        ratio(tp, tp + fp),
        ratio(tp, tp + fn),
        ratio(len(candidates & gold_positive), len(gold_positive)),
        ratio(fp, len(gold_negative)),
        ratio(fn, len(gold_positive)),
    )
    return Metrics(*values, digest("evaluation", values))


def promotable(metrics: Metrics, *, positive_count: int, negative_count: int) -> bool:
    return (
        positive_count >= 200
        and negative_count >= 1000
        and metrics.precision_bp >= 9950
        and metrics.candidate_recall_bp >= 9500
        and metrics.false_merge_bp <= 50
    )


__all__ = ["Metrics", "evaluate", "promotable"]
