import pytest

from data_platform.layer2.semantic_enrichment.infrastructure.evaluation import evaluate
from data_platform.layer2.semantic_enrichment.infrastructure.model.bounded_runner import (
    BoundedModelRunner,
    ExecutionMode,
)


def test_missing_profile_blocks_model_but_three_mode_metrics_are_deterministic() -> None:
    runner = BoundedModelRunner(None)
    with pytest.raises(ValueError, match="BLOCKED_CONFIGURATION"):
        runner.run(ExecutionMode.SINGLE_AGENT, ())
    metrics = [evaluate({"a"}, {"a"}, {"a"}, (10,)) for _ in range(3)]
    assert len(set(metrics)) == 1
    assert metrics[0].f1 == 1.0
