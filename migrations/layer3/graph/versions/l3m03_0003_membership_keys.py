"""Keys for the labels the writer actually uses (GraphManifest, GraphMembership).

``l3m03_0002`` indexed ``ObjectMembership``, which nothing writes; every membership ``MERGE``
therefore scanned all memberships. These constraints also back the visibility updates.
"""

STATEMENTS = (
    "CREATE CONSTRAINT l3m03_manifest_key IF NOT EXISTS FOR (n:GraphManifest) "
    "REQUIRE (n.organization_id, n.scope_key, n.manifest_id, n.manifest_version) IS UNIQUE",
    "CREATE CONSTRAINT l3m03_graph_membership_key IF NOT EXISTS FOR (n:GraphMembership) "
    "REQUIRE (n.organization_id, n.scope_key, n.manifest_id, n.object_key) IS UNIQUE",
    "CREATE INDEX l3m03_graph_membership_state IF NOT EXISTS FOR (n:GraphMembership) "
    "ON (n.organization_id, n.scope_key, n.state)",
)

__all__ = ["STATEMENTS"]
