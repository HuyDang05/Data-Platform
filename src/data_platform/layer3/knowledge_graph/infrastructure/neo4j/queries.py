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
              v.evidence_root = $evidence_root,
              v.evidence_reference_ids = $evidence_reference_ids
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
              rv.evidence_root = $evidence_root,
              rv.evidence_reference_ids = $evidence_reference_ids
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

# --- Batched page writes ------------------------------------------------------------------
# One page is written with a handful of UNWIND statements instead of one round trip per
# object (~1000 per page against a remote AuraDB). Every row is returned so the caller can
# verify immutability: a missing row (type conflict, absent endpoint) or a different stored
# checksum fails the page.

UPSERT_ENTITIES = """
UNWIND $rows AS row
MERGE (e:GraphEntity {organization_id: $organization_id, stable_id: row.stable_id})
ON CREATE SET e.entity_type = row.entity_type
WITH e, row WHERE e.entity_type = row.entity_type
MERGE (v:GraphEntityVersion {organization_id: $organization_id, stable_id: row.stable_id,
      snapshot_id: row.snapshot_id, snapshot_version: row.snapshot_version,
      snapshot_checksum: row.snapshot_checksum})
ON CREATE SET v.materialized_checksum = row.materialized_checksum,
              v.evidence_root = row.evidence_root,
              v.evidence_reference_ids = row.evidence_reference_ids
MERGE (e)-[:HAS_VERSION]->(v)
RETURN row.stable_id AS key, v.snapshot_checksum AS checksum
"""

UPSERT_RELATIONS = """
UNWIND $rows AS row
MATCH (source:GraphEntity {organization_id: $organization_id, stable_id: row.source_stable_id})
MATCH (target:GraphEntity {organization_id: $organization_id, stable_id: row.target_stable_id})
MERGE (r:GraphRelationIdentity {organization_id: $organization_id, relation_id: row.relation_id})
ON CREATE SET r.relation_type = row.relation_type, r.source_stable_id = row.source_stable_id,
              r.target_stable_id = row.target_stable_id
MERGE (rv:GraphRelationVersion {organization_id: $organization_id,
      relation_id: row.relation_id, relation_version: row.relation_version,
      relation_checksum: row.relation_checksum})
ON CREATE SET rv.materialized_checksum = row.materialized_checksum,
              rv.evidence_root = row.evidence_root,
              rv.evidence_reference_ids = row.evidence_reference_ids
MERGE (r)-[:HAS_VERSION]->(rv)
MERGE (rv)-[:SOURCE]->(source)
MERGE (rv)-[:TARGET]->(target)
RETURN row.relation_id AS key, rv.relation_checksum AS checksum
"""

# A cross-batch relation waits on its manifest until activation (see RESOLVE_DEFERRED).
UPSERT_DEFERRED_RELATIONS = """
MATCH (m:GraphManifest {organization_id: $organization_id, scope_key: $scope_key,
      manifest_id: $manifest_id, manifest_version: $manifest_version,
      manifest_checksum: $manifest_checksum})
UNWIND $rows AS row
MERGE (d:GraphDeferredRelation {organization_id: $organization_id, scope_key: $scope_key,
      manifest_id: $manifest_id, manifest_version: $manifest_version,
      relation_id: row.relation_id})
ON CREATE SET d.relation_type = row.relation_type, d.relation_version = row.relation_version,
              d.relation_checksum = row.relation_checksum,
              d.source_stable_id = row.source_stable_id,
              d.target_stable_id = row.target_stable_id,
              d.materialized_checksum = row.materialized_checksum,
              d.evidence_root = row.evidence_root,
              d.evidence_reference_ids = row.evidence_reference_ids, d.state = 'PENDING'
MERGE (m)-[:DEFERS]->(d)
RETURN row.relation_id AS key, d.relation_checksum AS checksum
"""

# At activation every batch of the manifest is materialized: a deferred relation becomes a real
# relation (+ membership) when both endpoints are members of this manifest with an allowed type
# pair; otherwise it is kept, marked with why it was skipped. Idempotent (only PENDING rows).
RESOLVE_DEFERRED = """
MATCH (m:GraphManifest {organization_id: $organization_id, scope_key: $scope_key,
      manifest_id: $manifest_id, manifest_version: $manifest_version,
      manifest_checksum: $manifest_checksum})-[:DEFERS]->(d:GraphDeferredRelation)
WHERE d.state = 'PENDING'
OPTIONAL MATCH (sm:GraphMembership {organization_id: $organization_id, scope_key: $scope_key,
      manifest_id: $manifest_id, object_key: d.source_stable_id})
OPTIONAL MATCH (tm:GraphMembership {organization_id: $organization_id, scope_key: $scope_key,
      manifest_id: $manifest_id, object_key: d.target_stable_id})
OPTIONAL MATCH (source:GraphEntity {organization_id: $organization_id,
      stable_id: d.source_stable_id})
OPTIONAL MATCH (target:GraphEntity {organization_id: $organization_id,
      stable_id: d.target_stable_id})
WITH m, d, source, target,
     sm IS NOT NULL AND tm IS NOT NULL AND source IS NOT NULL AND target IS NOT NULL AS inside
WITH m, d, source, target, inside,
     inside AND any(a IN $allowed WHERE a.relation_type = d.relation_type
                    AND a.source_type = source.entity_type
                    AND a.target_type = target.entity_type) AS typed
SET d.state = CASE WHEN typed THEN 'RESOLVED'
                   WHEN inside THEN 'SKIPPED_ENDPOINT_TYPE'
                   ELSE 'SKIPPED_OUTSIDE_MANIFEST' END
WITH m, d, source, target, typed WHERE typed
MERGE (r:GraphRelationIdentity {organization_id: $organization_id, relation_id: d.relation_id})
ON CREATE SET r.relation_type = d.relation_type, r.source_stable_id = d.source_stable_id,
              r.target_stable_id = d.target_stable_id
MERGE (rv:GraphRelationVersion {organization_id: $organization_id,
      relation_id: d.relation_id, relation_version: d.relation_version,
      relation_checksum: d.relation_checksum})
ON CREATE SET rv.materialized_checksum = d.materialized_checksum,
              rv.evidence_root = d.evidence_root,
              rv.evidence_reference_ids = d.evidence_reference_ids
MERGE (r)-[:HAS_VERSION]->(rv)
MERGE (rv)-[:SOURCE]->(source)
MERGE (rv)-[:TARGET]->(target)
MERGE (membership:GraphMembership {organization_id: $organization_id,
      scope_key: $scope_key, manifest_id: $manifest_id, object_key: d.relation_id})
ON CREATE SET membership.object_kind = 'RELATION_VERSION', membership.state = 'MATERIALIZED',
              membership.object_checksum = d.relation_checksum
MERGE (m)-[:CONTAINS]->(membership)
RETURN count(d) AS resolved
"""

DEFERRED_OUTCOMES = """
MATCH (m:GraphManifest {organization_id: $organization_id, scope_key: $scope_key,
      manifest_id: $manifest_id, manifest_version: $manifest_version,
      manifest_checksum: $manifest_checksum})-[:DEFERS]->(d:GraphDeferredRelation)
RETURN d.state AS state, count(d) AS count
"""

UPSERT_MEMBERSHIPS = """
MATCH (m:GraphManifest {organization_id: $organization_id, scope_key: $scope_key,
      manifest_id: $manifest_id, manifest_version: $manifest_version,
      manifest_checksum: $manifest_checksum})
UNWIND $rows AS row
MERGE (membership:GraphMembership {organization_id: $organization_id,
      scope_key: $scope_key, manifest_id: $manifest_id, object_key: row.object_key})
ON CREATE SET membership.object_kind = row.object_kind, membership.state = 'MATERIALIZED',
              membership.object_checksum = row.object_checksum
MERGE (m)-[:CONTAINS]->(membership)
RETURN row.object_key AS key, membership.object_checksum AS checksum
"""


READ_PROJECTION = """
MATCH (p:CurrentScopeProjection {organization_id: $organization_id, scope_key: $scope_key})
RETURN p.version AS version, p.manifest_id AS manifest_id,
       p.manifest_version AS manifest_version, p.manifest_checksum AS manifest_checksum,
       coalesce(p.revoked, false) AS revoked
"""

READ_VISIBILITY_COMMAND = """
MATCH (c:VisibilityCommandReceipt {organization_id: $organization_id, command_id: $command_id})
RETURN c.command_checksum AS command_checksum, c.projection_version AS projection_version,
       c.changed_membership_count AS changed_membership_count
"""

MANIFEST_MATERIALIZED = """
MATCH (m:GraphManifest {organization_id: $organization_id, scope_key: $scope_key,
      manifest_id: $manifest_id, manifest_version: $manifest_version,
      manifest_checksum: $manifest_checksum})
RETURN count(m) AS found
"""

# CAS: only the expected projection version advances (MERGE locks the projection node).
ADVANCE_PROJECTION = """
MERGE (p:CurrentScopeProjection {organization_id: $organization_id, scope_key: $scope_key})
ON CREATE SET p.version = 0
WITH p WHERE p.version = $expected_projection_version
SET p.version = p.version + 1, p.manifest_id = $manifest_id,
    p.manifest_version = $manifest_version, p.manifest_checksum = $manifest_checksum,
    p.receipt_id = $receipt_id, p.revoked = $revoked, p.updated_at = datetime()
RETURN p.version AS version
"""

RETIRE_CURRENT_MEMBERSHIPS = """
MATCH (m:GraphMembership {organization_id: $organization_id, scope_key: $scope_key,
      state: 'CURRENT'})
WHERE m.manifest_id <> $manifest_id
SET m.state = 'HISTORICAL'
RETURN count(m) AS changed
"""

ACTIVATE_MEMBERSHIPS = """
MATCH (m:GraphMembership {organization_id: $organization_id, scope_key: $scope_key,
      manifest_id: $manifest_id})
WHERE m.state <> 'CURRENT'
SET m.state = 'CURRENT'
RETURN count(m) AS changed
"""

REVOKE_MEMBERSHIPS = """
MATCH (m:GraphMembership {organization_id: $organization_id, scope_key: $scope_key,
      manifest_id: $manifest_id})
WHERE m.state IN ['CURRENT', 'MATERIALIZED']
SET m.state = 'REVOKED'
RETURN count(m) AS changed
"""

WRITE_VISIBILITY_COMMAND = """
CREATE (c:VisibilityCommandReceipt {organization_id: $organization_id,
        command_id: $command_id, command_checksum: $command_checksum,
        projection_version: $projection_version,
        changed_membership_count: $changed_membership_count,
        deferred_resolved: $deferred_resolved,
        deferred_skipped_outside_manifest: $deferred_skipped_outside_manifest,
        deferred_skipped_endpoint_type: $deferred_skipped_endpoint_type,
        applied_at: datetime()})
RETURN c.projection_version AS projection_version
"""


# --- Bounded reads ------------------------------------------------------------------------
# A relation is stored as ``(rv)-[:SOURCE]->(source)`` and ``(rv)-[:TARGET]->(target)``, so one
# graph hop is ``(n)<-[a]-(rv)-[b]->(n')`` with ``type(a) <> type(b)``. Every relation and entity
# on a hop must carry a membership of the selected manifest in one of ``$states``; ``$first`` is
# ``SOURCE`` (outgoing), ``TARGET`` (incoming) or ``ANY``. Only depth 1-3 strings exist.


def _member(alias: str, key: str, kind: str, checksum: str | None = None) -> str:
    check = "" if checksum is None else f" AND {alias}.object_checksum = {checksum}"
    return (
        f"MATCH ({alias}:GraphMembership {{organization_id: $organization_id, "
        f"scope_key: $scope_key, manifest_id: $manifest_id, object_key: {key}}})\n"
        f"WHERE {alias}.state IN $states AND {alias}.object_kind = '{kind}'{check}\n"
    )


_ANCHOR = (
    "MATCH (n0:GraphEntity {organization_id: $organization_id, stable_id: $anchor_stable_id})\n"
    + _member("mn0", "n0.stable_id", "ENTITY_VERSION")
)


def _hop(index: int, *, role: str) -> str:
    node = f"n{index}"
    previous = ", ".join(f"n{value}" for value in range(index))
    if role == "TARGET":
        end = f" AND {node}.stable_id = $target_stable_id"
    elif role == "VIA":
        end = (
            f" AND {node}.stable_id <> $target_stable_id"
            f" AND (size($entity_types) = 0 OR {node}.entity_type IN $entity_types)"
        )
    else:  # NEIGHBOR
        end = (
            f" AND (size($entity_types) = 0 OR {node}.entity_type IN $entity_types)"
            f" AND rv{index}.relation_id > $after"
        )
    return (
        f"MATCH (n{index - 1})<-[a{index}:SOURCE|TARGET]-"
        f"(rv{index}:GraphRelationVersion {{organization_id: $organization_id}})"
        f"-[b{index}:SOURCE|TARGET]->({node}:GraphEntity {{organization_id: $organization_id}})\n"
        f"WHERE type(a{index}) <> type(b{index}) AND ($first = 'ANY' OR type(a{index}) = $first)"
        f" AND NOT {node} IN [{previous}]{end}\n"
        f"MATCH (ri{index}:GraphRelationIdentity {{organization_id: $organization_id, "
        f"relation_id: rv{index}.relation_id}})\n"
        f"WHERE size($relation_types) = 0 OR ri{index}.relation_type IN $relation_types\n"
        + _member(
            f"mr{index}",
            f"rv{index}.relation_id",
            "RELATION_VERSION",
            f"rv{index}.relation_checksum",
        )
        + _member(f"mn{index}", f"{node}.stable_id", "ENTITY_VERSION")
    )


NEIGHBORS = (
    _ANCHOR
    + _hop(1, role="NEIGHBOR")
    + "RETURN rv1.relation_id AS relation_id, rv1.relation_checksum AS relation_checksum,\n"
    "       mr1.state AS relation_state, n1.stable_id AS stable_id,\n"
    "       mn1.object_checksum AS checksum, mn1.state AS state\n"
    "ORDER BY relation_id LIMIT $limit\n"
)


def _path(depth: int) -> str:
    hops = "".join(
        _hop(index, role="TARGET" if index == depth else "VIA") for index in range(1, depth + 1)
    )

    def listed(template: str, start: int) -> str:
        return ", ".join(template.format(i=index) for index in range(start, depth + 1))

    return (
        _ANCHOR + hops + f"RETURN [{listed('n{i}.stable_id', 0)}] AS node_ids,\n"
        f"       [{listed('mn{i}.object_checksum', 0)}] AS node_checksums,\n"
        f"       [{listed('mn{i}.state', 0)}] AS node_states,\n"
        f"       [{listed('rv{i}.relation_id', 1)}] AS relation_ids,\n"
        f"       [{listed('rv{i}.relation_checksum', 1)}] AS relation_checksums,\n"
        f"       [{listed('mr{i}.state', 1)}] AS relation_states\n"
        "ORDER BY node_ids, relation_ids LIMIT $limit\n"
    )


PATH_QUERIES = {depth: _path(depth) for depth in (1, 2, 3)}


def path_query(depth: int) -> str:
    """Paths of exactly ``depth`` hops; callers expand 1..max_depth for shortest-first order."""
    if depth not in PATH_QUERIES:
        raise ValueError("path depth must be 1-3")
    return PATH_QUERIES[depth]


READ_ENTITY_MEMBERSHIPS = (
    "UNWIND $stable_ids AS stable_id\n"
    + _member("m", "stable_id", "ENTITY_VERSION")
    + "RETURN m.object_key AS stable_id, m.object_checksum AS checksum, m.state AS state\n"
)

READ_ENTITY_DETAILS = """
UNWIND $items AS item
MATCH (e:GraphEntity {organization_id: $organization_id, stable_id: item.stable_id})
      -[:HAS_VERSION]->(v:GraphEntityVersion)
WHERE v.snapshot_checksum = item.checksum
RETURN e.stable_id AS stable_id, e.entity_type AS entity_type,
       v.snapshot_id AS snapshot_id, v.snapshot_checksum AS snapshot_checksum,
       v.materialized_checksum AS materialized_checksum,
       coalesce(v.evidence_reference_ids, []) AS evidence_reference_ids
"""

READ_RELATION_DETAILS = """
UNWIND $items AS item
MATCH (ri:GraphRelationIdentity {organization_id: $organization_id,
      relation_id: item.relation_id})-[:HAS_VERSION]->(rv:GraphRelationVersion)
WHERE rv.relation_checksum = item.checksum
MATCH (rv)-[:SOURCE]->(source:GraphEntity)
MATCH (rv)-[:TARGET]->(target:GraphEntity)
RETURN rv.relation_id AS relation_id, ri.relation_type AS relation_type,
       rv.relation_version AS relation_version, rv.relation_checksum AS relation_checksum,
       source.stable_id AS source_stable_id, source.entity_type AS source_type,
       target.stable_id AS target_stable_id, target.entity_type AS target_type,
       coalesce(rv.evidence_reference_ids, []) AS evidence_reference_ids
"""

# A pinned read sees only a manifest that was activated at some point and is not revoked.
PINNED_VISIBLE = """
MATCH (m:GraphMembership {organization_id: $organization_id, scope_key: $scope_key,
      manifest_id: $manifest_id})
WHERE m.state IN $states
RETURN m.state AS state LIMIT 1
"""


__all__ = [
    "ACTIVATE_MEMBERSHIPS",
    "ADVANCE_PROJECTION",
    "DEFERRED_OUTCOMES",
    "MANIFEST_MATERIALIZED",
    "NEIGHBORS",
    "PATH_QUERIES",
    "PINNED_VISIBLE",
    "READ_ENTITY_DETAILS",
    "READ_ENTITY_MEMBERSHIPS",
    "READ_PAGE_RECEIPT",
    "READ_PROJECTION",
    "READ_RELATION_DETAILS",
    "READ_VISIBILITY_COMMAND",
    "RESOLVE_DEFERRED",
    "RETIRE_CURRENT_MEMBERSHIPS",
    "REVOKE_MEMBERSHIPS",
    "UPSERT_DEFERRED_RELATIONS",
    "UPSERT_ENTITIES",
    "UPSERT_ENTITY",
    "UPSERT_MANIFEST",
    "UPSERT_MEMBERSHIP",
    "UPSERT_MEMBERSHIPS",
    "UPSERT_RELATION",
    "UPSERT_RELATIONS",
    "WRITE_PAGE_RECEIPT",
    "WRITE_VISIBILITY_COMMAND",
    "path_query",
]
