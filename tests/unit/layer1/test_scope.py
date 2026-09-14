"""US3 discovery-scope matching and versioning rules."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from uuid import UUID

import pytest

from data_platform.layer1.domain.scope import (
    DiscoveryScope,
    ObjectType,
    ScopeEffect,
    ScopeRule,
    scope_fingerprint,
)
from data_platform.layer1.domain.source import RegisteredSource, SourceHealth, SourceLifecycle

NOW = datetime(2026, 9, 14, 8, 0, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")


def _scope(*rules: ScopeRule) -> DiscoveryScope:
    return DiscoveryScope.create(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        version_number=1,
        rules=rules,
        created_by="local-developer",
        created_at=NOW,
    )


@pytest.mark.unit
@pytest.mark.parametrize(
    ("schema_pattern", "object_pattern", "schema", "name", "expected"),
    [
        ("public", "customer", "public", "customer", True),
        ("crm_*", "order?", "crm_eu", "orders", True),
        (r"literal\*schema", r"report\?", "literal*schema", "report?", True),
        (r"path\\name", "*", r"path\name", "customer", True),
        ("Sales Ops", "Quarterly Report", "Sales Ops", "Quarterly Report", True),
        ("public", "customer", "Public", "customer", False),
        ("public", "Customer", "public", "customer", False),
        ("crm_*", "order?", "crm_eu", "order_item", False),
    ],
)
def test_scope_glob_is_exact_escaped_and_case_sensitive(
    schema_pattern: str,
    object_pattern: str,
    schema: str,
    name: str,
    expected: bool,
) -> None:
    scope = _scope(
        ScopeRule(
            ScopeEffect.ALLOW,
            schema_pattern,
            object_pattern,
            (ObjectType.TABLE,),
        )
    )

    assert scope.includes(schema, name, ObjectType.TABLE) is expected


@pytest.mark.unit
def test_scope_filters_by_object_type_and_deny_always_wins() -> None:
    scope = _scope(
        ScopeRule(
            ScopeEffect.ALLOW,
            "public",
            "*",
            (ObjectType.TABLE, ObjectType.VIEW),
        ),
        ScopeRule(ScopeEffect.DENY, "public", "audit_*", (ObjectType.TABLE,)),
    )

    assert scope.includes("public", "customer", ObjectType.TABLE)
    assert scope.includes("public", "customer_view", ObjectType.VIEW)
    assert not scope.includes("public", "audit_log", ObjectType.TABLE)
    assert scope.includes("public", "audit_view", ObjectType.VIEW)
    assert not scope.includes("private", "customer", ObjectType.TABLE)


@pytest.mark.unit
def test_scope_requires_a_valid_allow_and_closed_object_type_set() -> None:
    deny = ScopeRule(ScopeEffect.DENY, "public", "*", (ObjectType.TABLE,))
    with pytest.raises(ValueError, match="at least one allow"):
        _scope(deny)
    with pytest.raises(ValueError, match="non-empty and unique"):
        ScopeRule(ScopeEffect.ALLOW, "public", "*", ())
    with pytest.raises(ValueError, match="non-empty and unique"):
        ScopeRule(
            ScopeEffect.ALLOW,
            "public",
            "*",
            (ObjectType.TABLE, ObjectType.TABLE),
        )
    with pytest.raises(ValueError, match="schema pattern"):
        ScopeRule(ScopeEffect.ALLOW, "", "*", (ObjectType.TABLE,))


@pytest.mark.unit
def test_scope_fingerprint_is_canonical_but_changes_with_business_semantics() -> None:
    allow = ScopeRule(
        ScopeEffect.ALLOW,
        "public",
        "*",
        (ObjectType.VIEW, ObjectType.TABLE),
    )
    deny = ScopeRule(ScopeEffect.DENY, "public", "audit_log", (ObjectType.TABLE,))
    reordered_allow = ScopeRule(
        ScopeEffect.ALLOW,
        "public",
        "*",
        (ObjectType.TABLE, ObjectType.VIEW),
    )

    assert scope_fingerprint((allow, deny)) == scope_fingerprint((deny, reordered_allow))
    assert scope_fingerprint((allow, deny)) != scope_fingerprint((allow,))


@pytest.mark.unit
def test_source_accepts_only_its_next_scope_and_preserves_connection_gate() -> None:
    connection_run_id = UUID("22222222-2222-4222-8222-222222222222")
    source = RegisteredSource.register(
        tenant_id="synthetic-tenant",
        name="CRM Demo",
        endpoint_fingerprint="a" * 64,
        created_at=NOW,
        source_id=SOURCE_ID,
    ).with_connection_result(
        configuration_version=1,
        run_id=connection_run_id,
        succeeded=True,
        now=NOW,
    )
    scope = replace(
        _scope(ScopeRule(ScopeEffect.ALLOW, "public", "*", (ObjectType.TABLE,))), version_number=2
    )

    updated = source.with_scope(scope, now=NOW)

    assert updated.current_scope_version == 2
    assert updated.lifecycle is SourceLifecycle.ACTIVE
    assert updated.health is SourceHealth.HEALTHY
    assert updated.latest_connection_run_id == connection_run_id
    assert source.current_scope_version == 1
    with pytest.raises(ValueError, match="next version"):
        source.with_scope(replace(scope, version_number=3), now=NOW)
    with pytest.raises(ValueError, match="belong to source tenant"):
        source.with_scope(replace(scope, tenant_id="alternate-tenant"), now=NOW)
