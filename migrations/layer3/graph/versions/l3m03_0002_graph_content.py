"""Immutable versions, relation identities, memberships and command constraints."""

STATEMENTS = (
    "CREATE CONSTRAINT l3m03_entity_version IF NOT EXISTS FOR (n:GraphEntityVersion) "
    "REQUIRE (n.organization_id, n.stable_id, n.snapshot_id, n.snapshot_version, "
    "n.snapshot_checksum) IS UNIQUE",
    "CREATE CONSTRAINT l3m03_relation_identity IF NOT EXISTS FOR (n:GraphRelationIdentity) "
    "REQUIRE (n.organization_id, n.relation_id) IS UNIQUE",
    "CREATE CONSTRAINT l3m03_relation_version IF NOT EXISTS FOR (n:GraphRelationVersion) "
    "REQUIRE (n.organization_id, n.relation_id, n.relation_version, "
    "n.relation_checksum) IS UNIQUE",
    "CREATE CONSTRAINT l3m03_visibility_command IF NOT EXISTS "
    "FOR (n:VisibilityCommandReceipt) REQUIRE (n.organization_id, n.command_id) IS UNIQUE",
    "CREATE INDEX l3m03_membership_scope IF NOT EXISTS FOR (n:ObjectMembership) "
    "ON (n.organization_id, n.scope_key, n.state)",
)

__all__ = ["STATEMENTS"]
