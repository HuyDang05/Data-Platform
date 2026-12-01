"""Query scoping and role-derived allowed-action tests."""

import pytest

from data_platform.layer1_integration.m01_source_registry.application.models import AccessContext
from data_platform.layer1_integration.m01_source_registry.application.projections import (
    SourceFilter,
)
from data_platform.layer1_integration.m01_source_registry.application.queries.history import (
    GetConfigHistory,
)
from data_platform.layer1_integration.m01_source_registry.application.queries.sources import (
    GetSource,
    ListSources,
)
from data_platform.layer1_integration.m01_source_registry.domain.enums import AllowedAction
from data_platform.layer1_integration.m01_source_registry.domain.errors import SourceRegistryError

from .fakes import MemoryState, MemoryUoWFactory
from .helpers import source, uuid7


def context(organization_id: str = "acme-data") -> AccessContext:
    return AccessContext(
        organization_id,
        "operator",
        frozenset({"INTEGRATION_ENGINEER"}),
        uuid7(40),
        uuid7(41),
    )


def test_queries_are_organization_scoped_and_sanitized() -> None:
    aggregate = source()
    state = MemoryState(sources={("acme-data", aggregate.source_id.value): aggregate})
    factory = MemoryUoWFactory(state)

    projection = GetSource(factory).execute(aggregate.source_id.value, context())
    history = GetConfigHistory(factory).execute(aggregate.source_id.value, context())

    assert AllowedAction.UPDATE_METADATA in projection.allowed_actions
    assert history[0]["version_no"] == 1
    assert "credential" not in history[0]

    with pytest.raises(SourceRegistryError) as caught:
        ListSources(factory).execute(SourceFilter("other-org"), context())
    assert caught.value.code == "L1-FORBIDDEN"
