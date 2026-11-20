"""Fixed parameterized Cypher families; callers never provide Cypher fragments."""

WRITE_PAGE_RECEIPT = """
MERGE (p:GraphPageReceipt {
  organization_id: $organization_id, route_id: $route_id, page_key: $page_key
})
ON CREATE SET p.page_checksum = $page_checksum, p.graph_root = $graph_root,
              p.accepted_count = $accepted_count, p.committed_at = datetime()
RETURN p.page_checksum AS page_checksum, p.graph_root AS graph_root
"""

READ_PAGE_RECEIPT = """
MATCH (p:GraphPageReceipt {
  organization_id: $organization_id, route_id: $route_id, page_key: $page_key
})
RETURN p.page_checksum AS page_checksum, p.graph_root AS graph_root,
       p.accepted_count AS accepted_count
"""

UPSERT_ENTITY = """
MERGE (e:GraphEntity {organization_id: $organization_id, stable_id: $stable_id})
ON CREATE SET e.entity_type = $entity_type
WITH e WHERE e.entity_type = $entity_type
MERGE (v:GraphEntityVersion {organization_id: $organization_id, stable_id: $stable_id,
      snapshot_id: $snapshot_id, snapshot_version: $snapshot_version,
      snapshot_checksum: $snapshot_checksum})
ON CREATE SET v.materialized_checksum = $materialized_checksum,
              v.evidence_root = $evidence_root
MERGE (e)-[:HAS_VERSION]->(v)
RETURN v.snapshot_checksum AS checksum
"""

UPSERT_RELATION = """
MATCH (source:GraphEntity {organization_id: $organization_id, stable_id: $source_stable_id})
MATCH (target:GraphEntity {organization_id: $organization_id, stable_id: $target_stable_id})
MERGE (r:GraphRelationIdentity {organization_id: $organization_id, relation_id: $relation_id})
ON CREATE SET r.relation_type = $relation_type, r.source_stable_id = $source_stable_id,
              r.target_stable_id = $target_stable_id
MERGE (rv:GraphRelationVersion {organization_id: $organization_id,
      relation_id: $relation_id, relation_version: $relation_version,
      relation_checksum: $relation_checksum})
ON CREATE SET rv.materialized_checksum = $materialized_checksum,
              rv.evidence_root = $evidence_root
MERGE (r)-[:HAS_VERSION]->(rv)
MERGE (rv)-[:SOURCE]->(source)
MERGE (rv)-[:TARGET]->(target)
RETURN rv.relation_checksum AS checksum
"""

UPSERT_MANIFEST = """
MERGE (m:GraphManifest {organization_id: $organization_id, scope_key: $scope_key,
      manifest_id: $manifest_id, manifest_version: $manifest_version,
      manifest_checksum: $manifest_checksum})
RETURN m.manifest_checksum AS checksum
"""

UPSERT_MEMBERSHIP = """
MATCH (m:GraphManifest {organization_id: $organization_id, scope_key: $scope_key,
      manifest_id: $manifest_id, manifest_version: $manifest_version,
      manifest_checksum: $manifest_checksum})
MERGE (membership:GraphMembership {organization_id: $organization_id,
      scope_key: $scope_key, manifest_id: $manifest_id, object_key: $object_key})
ON CREATE SET membership.object_kind = $object_kind, membership.state = 'MATERIALIZED',
              membership.object_checksum = $object_checksum
MERGE (m)-[:CONTAINS]->(membership)
RETURN membership.object_checksum AS checksum
"""

NEIGHBORS = """
MATCH (anchor:GraphEntity {organization_id: $organization_id, stable_id: $anchor_stable_id})
MATCH (rv:GraphRelationVersion {organization_id: $organization_id})-[:SOURCE|TARGET]->(anchor)
MATCH (rv)-[:SOURCE|TARGET]->(neighbor:GraphEntity {organization_id: $organization_id})
WHERE neighbor <> anchor AND rv.relation_id > $after
RETURN neighbor, rv ORDER BY rv.relation_id, neighbor.stable_id LIMIT $limit
"""


def path_query(depth: int) -> str:
    if depth not in {1, 2, 3}:
        raise ValueError("path depth must be 1-3")
    return f"""
MATCH p=(source:GraphEntity {{organization_id: $organization_id, stable_id: $anchor_stable_id}})
  -[:SOURCE|TARGET*{depth * 2}]->
  (target:GraphEntity {{organization_id: $organization_id, stable_id: $target_stable_id}})
WHERE all(n IN nodes(p) WHERE n.organization_id = $organization_id)
RETURN p ORDER BY [n IN nodes(p) | coalesce(n.stable_id, n.relation_id)] LIMIT $limit
"""


__all__ = [
    "NEIGHBORS",
    "READ_PAGE_RECEIPT",
    "UPSERT_ENTITY",
    "UPSERT_MANIFEST",
    "UPSERT_MEMBERSHIP",
    "UPSERT_RELATION",
    "WRITE_PAGE_RECEIPT",
    "path_query",
]
