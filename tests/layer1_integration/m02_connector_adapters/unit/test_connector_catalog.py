"""Canonical connector catalog and server-side capability policy tests."""

import pytest

from data_platform.layer1_integration.m02_connector_adapters.domain.catalog import (
    CATALOG_KEYS,
    ConnectorAction,
    DataKind,
    ProjectScope,
    RuntimeStatus,
    canonical_connector_catalog,
)


def test_catalog_contains_exactly_the_approved_fifteen_and_scope_partition() -> None:
    definitions = canonical_connector_catalog().list()
    assert {item.key for item in definitions} == CATALOG_KEYS
    assert len(definitions) == 15
    assert sum(item.project_scope is ProjectScope.THESIS_CORE for item in definitions) == 6
    assert sum(item.project_scope is ProjectScope.CATALOG_ONLY for item in definitions) == 9
    assert [item.key for item in definitions if item.runtime_status is RuntimeStatus.AVAILABLE] == [
        "mongodb"
    ]


def test_core_data_kinds_and_catalog_only_invariants_are_not_conflated() -> None:
    definitions = canonical_connector_catalog().list()
    core = [item for item in definitions if item.project_scope is ProjectScope.THESIS_CORE]
    shown = [item for item in definitions if item.project_scope is ProjectScope.CATALOG_ONLY]
    assert {kind for item in core for kind in item.accepted_data_kinds} == {
        DataKind.NOSQL,
        DataKind.UNSTRUCTURED_FILE,
    }
    assert all(not item.accepted_data_kinds for item in shown)
    assert all(
        item.allowed_actions == {ConnectorAction.VIEW}
        for item in definitions
        if item.key != "mongodb"
    )
    mongo = next(item for item in definitions if item.key == "mongodb")
    assert {
        ConnectorAction.CREATE_SOURCE,
        ConnectorAction.VALIDATE,
        ConnectorAction.DISCOVER,
    } <= mongo.allowed_actions


@pytest.mark.parametrize(
    "action",
    [
        ConnectorAction.CREATE_SOURCE,
        ConnectorAction.VALIDATE,
        ConnectorAction.DISCOVER,
        ConnectorAction.PUBLISH,
    ],
)
def test_external_postgresql_and_every_catalog_only_mutation_are_denied(
    action: ConnectorAction,
) -> None:
    catalog = canonical_connector_catalog()
    for definition in catalog.list():
        if definition.project_scope is not ProjectScope.CATALOG_ONLY:
            continue
        decision = catalog.evaluate(
            definition.key,
            action,
            compatible_binding=True,
            requested_data_kind=DataKind.NOSQL,
        )
        assert decision.allowed is False
        assert decision.code == "L1-CONNECTOR-CATALOG-ONLY"
        assert decision.reason


def test_available_mongodb_connector_allows_create_with_compatible_binding() -> None:
    decision = canonical_connector_catalog().evaluate(
        "mongodb",
        ConnectorAction.CREATE_SOURCE,
        compatible_binding=True,
        requested_data_kind=DataKind.NOSQL,
    )
    assert decision.allowed is True
    assert decision.code == "L1-CONNECTOR-ACTION-ALLOWED"
