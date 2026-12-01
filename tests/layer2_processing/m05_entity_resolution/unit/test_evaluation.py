from data_platform.layer2_processing.m05_entity_resolution.domain import evaluate, promotable


def test_exact_pair_metrics_and_repeatable_checksum() -> None:
    positive = {("a", "b"), ("c", "d")}
    negative = {("a", "c"), ("b", "d")}
    metrics = evaluate(positive, negative, {("a", "b"), ("a", "c")}, positive | negative)
    assert (metrics.tp, metrics.fp, metrics.tn, metrics.fn) == (1, 1, 1, 1)
    assert metrics.precision_bp == metrics.recall_bp == 5000
    assert (
        metrics.checksum
        == evaluate(positive, negative, {("a", "b"), ("a", "c")}, positive | negative).checksum
    )
    assert not promotable(metrics, positive_count=200, negative_count=1000)
