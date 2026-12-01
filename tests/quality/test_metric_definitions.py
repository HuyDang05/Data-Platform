import pytest
from hypothesis import given
from hypothesis import strategies as st
from tests.support.metrics import bootstrap_mean, classification, percentile, retrieval, wilson


def test_known_confusion_matrix_and_zero_denominators() -> None:
    assert classification(8, 2, 7, 3)["precision"] == 0.8
    assert classification(0, 0, 0, 0)["f1"] == 0
    with pytest.raises(ValueError):
        classification(-1, 0, 0, 0)


def test_success_at_k_is_not_fraction_of_relevant_documents() -> None:
    result = retrieval(["wrong", "right", "also-right"], {"right", "also-right", "missing"})
    assert result["success@1"] == 0
    assert result["success@5"] == 1
    assert result["mrr"] == 0.5
    assert 0 < result["ndcg@10"] < 1


@given(
    st.lists(
        st.floats(min_value=-1e6, max_value=1e6, allow_nan=False, allow_infinity=False),
        min_size=1,
        max_size=50,
    )
)
def test_quantiles_are_bounded_and_monotone(values: list[float]) -> None:
    assert min(values) <= percentile(values, 0.5) <= percentile(values, 0.95) <= max(values)


def test_wilson_and_bootstrap_are_reproducible() -> None:
    lo, hi = wilson(10, 10)
    assert 0.7 < lo < 1
    assert hi == pytest.approx(1)
    assert bootstrap_mean([0.0, 1.0, 1.0], iterations=100) == bootstrap_mean(
        [0.0, 1.0, 1.0], iterations=100
    )
