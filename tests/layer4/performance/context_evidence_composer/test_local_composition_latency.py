from time import perf_counter

import pytest
from tests.layer4.context_evidence_composer_support import request

from data_platform.layer4.context_evidence_composer import build_context_evidence_composer


@pytest.mark.performance
def test_local_composition_is_bounded_and_replay_stable() -> None:
    facade = build_context_evidence_composer(enabled=True)
    started = perf_counter()
    results = [facade.compose(request()) for _ in range(100)]
    elapsed = perf_counter() - started
    assert elapsed < 3.0
    assert len({item.output_fingerprint for item in results}) == 1
