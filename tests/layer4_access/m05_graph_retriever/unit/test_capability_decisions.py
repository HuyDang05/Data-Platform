"""Capability proof gates run before traversal."""

import pytest

from data_platform.layer4_access.m05_graph_retriever.domain.capabilities import (
    ProofState,
    validate_proofs,
)
from data_platform.layer4_access.m05_graph_retriever.domain.errors import (
    CapabilityError,
    ReasonCode,
)
from tests.layer4_access.support.graph_retriever_support import capability, proofs


@pytest.mark.unit
def test_all_required_dimensions_are_supported_pre_traversal() -> None:
    values = proofs()
    validate_proofs(values)
    capability().assert_executable(values, has_cursor=False)


@pytest.mark.unit
def test_unproven_dimension_and_cursor_are_fail_closed() -> None:
    with pytest.raises(CapabilityError) as caught:
        capability().assert_executable(proofs(state=ProofState.UNPROVEN), has_cursor=False)
    assert caught.value.code is ReasonCode.FILTER_UNSUPPORTED
    with pytest.raises(CapabilityError) as cursor:
        capability().assert_executable(proofs(), has_cursor=True)
    assert cursor.value.code is ReasonCode.CURSOR_INVALID
