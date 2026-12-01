from datetime import UTC, datetime, timedelta

import pytest

from data_platform.layer2_processing.m05_entity_resolution.application import authorize
from data_platform.layer2_processing.m05_entity_resolution.infrastructure import LocalBlockingIndex


def test_foreign_organization_is_non_disclosing() -> None:
    index = LocalBlockingIndex()
    index.add("org-a", "same-digest", "member")
    assert index.lookup("org-b", "same-digest", 10) == ()
    now = datetime.now(UTC)
    with pytest.raises(ValueError, match="NOT_FOUND"):
        authorize("org-b", "org-a", 1, 1, now + timedelta(seconds=1), now)
