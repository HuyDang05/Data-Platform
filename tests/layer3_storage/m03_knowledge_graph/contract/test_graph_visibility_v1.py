import pytest
from pydantic import ValidationError

from data_platform.layer3_storage.m03_knowledge_graph.public.v1.visibility import (
    GraphVisibilityResultV1,
)


@pytest.mark.contract
def test_visibility_stale_result_requires_safe_error() -> None:
    with pytest.raises(ValidationError):
        GraphVisibilityResultV1(status="STALE", projection_version=1, changed_membership_count=0)
