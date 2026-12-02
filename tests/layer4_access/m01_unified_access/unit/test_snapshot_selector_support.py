"""An unserved snapshot selector is refused before any work, never answered from CURRENT.

Regression for the defect found by TC-SYS-004 on the disposable stack: a PINNED query on
manifest v1 was answered from the CURRENT v2 snapshot because the head port only serves CURRENT.
"""

import asyncio

import pytest

from data_platform.layer4_access.m01_unified_access.application import ExecuteKnowledgeQuery
from data_platform.layer4_access.m01_unified_access.domain.errors import SnapshotUnavailable
from data_platform.layer4_access.m01_unified_access.public.v1.query import (
    PinnedSnapshotSelectorV1,
    SnapshotPinV1,
)
from tests.layer4_access.support.unified_access_support import Heads, dependencies, query

pytestmark = [pytest.mark.tc("TC-L4-005", "TC-SYS-004"), pytest.mark.req("FR-13")]


def pinned_query():  # noqa: ANN201 - KnowledgeQueryV1
    pin = SnapshotPinV1(
        scope_key="scope", manifest_id="manifest-v1", manifest_version=1, manifest_checksum="a" * 64
    )
    return query().model_copy(update={"snapshot_selector": PinnedSnapshotSelectorV1(pins=(pin,))})


def test_pinned_selector_is_refused_when_heads_serve_only_current() -> None:
    calls: list[str] = []
    with pytest.raises(SnapshotUnavailable, match="PINNED"):
        asyncio.run(ExecuteKnowledgeQuery(dependencies(calls)).execute(pinned_query(), object()))
    assert calls == []  # no identity, quota, policy, head or retrieval call happened


def test_a_port_declaring_pinned_support_is_allowed_to_serve_it() -> None:
    class PinnedHeads(Heads):
        selector_modes = frozenset({"CURRENT", "PINNED"})

    calls: list[str] = []
    response = asyncio.run(
        ExecuteKnowledgeQuery(dependencies(calls, heads=PinnedHeads(calls))).execute(
            pinned_query(), object()
        )
    )
    assert response.status == "ANSWERED" and "heads" in calls


def test_current_selector_is_unchanged() -> None:
    calls: list[str] = []
    response = asyncio.run(ExecuteKnowledgeQuery(dependencies(calls)).execute(query(), object()))
    assert response.status == "ANSWERED"
