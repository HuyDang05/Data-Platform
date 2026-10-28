# ruff: noqa: E501

import pytest

from data_platform.layer2.entity_resolution.infrastructure.gold_evaluator import (
    DeterministicGoldEvaluator,
)


def test_gold_split_must_not_leak_clusters() -> None:
    evaluator = DeterministicGoldEvaluator()
    report = evaluator.evaluate({"cal"}, {"hold"}, {("a", "b")}, {("a", "c")}, {("a", "b")}, {("a", "b")})
    assert report.tp == 1 and report.fp == 0
    with pytest.raises(ValueError):
        evaluator.evaluate({"same"}, {"same"}, set(), set(), set(), set())
