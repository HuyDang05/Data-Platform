import os

import pytest


@pytest.mark.skipif(
    not os.getenv("M07_REAL_EMBEDDING_PROFILE"),
    reason="blocked: pinned real M07 embedding profile is not configured",
)
def test_pinned_real_embedding_profile_is_explicitly_configured() -> None:
    assert os.environ["M07_REAL_EMBEDDING_PROFILE"]
