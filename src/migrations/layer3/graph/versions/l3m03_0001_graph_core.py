"""Base graph ledger and tenant-scoped constraints."""

STATEMENTS = (
    "CREATE CONSTRAINT l3m03_entity_key IF NOT EXISTS FOR (n:GraphEntity) "
    "REQUIRE (n.organization_id, n.stable_id) IS UNIQUE",
    "CREATE CONSTRAINT l3m03_page_key IF NOT EXISTS FOR (n:GraphPageReceipt) "
    "REQUIRE (n.organization_id, n.route_id, n.page_key) IS UNIQUE",
    "CREATE CONSTRAINT l3m03_scope_key IF NOT EXISTS FOR (n:CurrentScopeProjection) "
    "REQUIRE (n.organization_id, n.scope_key) IS UNIQUE",
    "CREATE INDEX l3m03_entity_type IF NOT EXISTS FOR (n:GraphEntity) "
    "ON (n.organization_id, n.entity_type)",
)

__all__ = ["STATEMENTS"]
