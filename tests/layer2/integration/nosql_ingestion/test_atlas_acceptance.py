import os

import pytest


@pytest.mark.integration
def test_live_atlas_acceptance_is_explicitly_gated() -> None:
    if os.getenv("DATA_PLATFORM_RUN_LIVE_ATLAS") != "1":
        pytest.skip("LIVE PENDING: set DATA_PLATFORM_RUN_LIVE_ATLAS=1 with approved safe fixture")
    pytest.fail("live Atlas fixture is not configured in this environment")
