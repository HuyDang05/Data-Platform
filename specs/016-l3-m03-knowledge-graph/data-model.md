# Data Model: L3-M03 — Knowledge Graph Store

This model defines M03-owned graph state and invariant targets. Physical labels, relationship
syntax and indexes are finalized only after CP00 verifies the deployed AuraDB capabilities.

## 1. Ownership and graph boundary

- L3-M03 owns every graph object, constraint/index migration, page receipt, verification
  root, membership and current-scope projection.
- M05 owns stable entity/relation truth. M06 owns semantic disposition, confidence and
  evidence. M04 owns route, reference validation, checkpoint, receipt and current head.
- M03 never writes M01/M02/M04 storage and never reads Layer 2 private repositories.
- Neo4j internal IDs are never public identities or persisted in public contracts.
- Every M03 object is tenant-bound by `organization_id`.

## 2. Canonicalization

`L3-M03-GRAPH-ROOT-1` uses canonical UTF-8 JSON, sorted object keys, preserved array order,
lowercase hexadecimal SHA-256 and normalized UTC timestamps where present.

A page root binds:

1. organization, route, scope and manifest identity/checksum;
2. group, producer and artifact identity/version/checksum;
3. exact owner batch/page roots and M04 reference-receipt root;
4. mapping descriptor root when conditional semantic projection is used;
5. ordered tuples for stable identities, versions, relations and memberships;
6. each owner checksum/evidence root and materialized checksum.

Owner roots are retained under their original names. M03 never relabels its root as an M05,
M06 or M08 checksum.

## 3. Stable entity

### `Entity`

Logical key: `(organization_id, stable_id)`.

Fields:

- `organization_id`;
- `stable_id` issued by M05;
- `entity_type`: `CUSTOMER | ORDER | TICKET_COMPLAINT | DOCUMENT_MENTION`;
- `created_at`;
- optional safe classification binding; no display name or PII.

Rules:

- unique across all runs/manifests in one organization;
- same stable ID in another organization is a different object;
- type cannot change for an existing stable identity;
- no current flag or manifest array is stored on the identity.

### `EntityVersion`

Logical key:
`(organization_id, stable_id, snapshot_id, snapshot_version, snapshot_checksum)`.

Fields:

- stable entity key;
- M05 snapshot ID/version/checksum and predecessor snapshot ID;
- artifact ID/version/checksum and exact batch root;
- evidence root and ordered evidence reference IDs;
- materialized checksum;
- state `MATERIALIZED | VERIFIED | FAILED_INTEGRITY`;
- created/verified timestamps.

Relationships:

- `Entity HAS_VERSION EntityVersion`;
- version membership is represented separately.

Rules:

- immutable after creation;
- same version/checksum is replay;
- same semantic version identity with a different checksum is conflict;
- attributes/protected payloads are not copied into graph.

## 4. Relation

### `RelationIdentity`

Logical key: `(organization_id, relation_id)`.

Fields:

- M05 owner relation ID;
- relation type;
- source and target stable IDs;
- source and target entity types.

Allowed direction matrix:

| Type | Source | Target |
| --- | --- | --- |
| `PLACED` | CUSTOMER | ORDER |
| `RAISED_BY` | TICKET_COMPLAINT | CUSTOMER |
| `CONCERNS_ORDER` | TICKET_COMPLAINT | ORDER |
| `MENTIONS` | DOCUMENT_MENTION | CUSTOMER |
| `COREFERS_WITH` | DOCUMENT_MENTION | DOCUMENT_MENTION |
| `MENTIONS_POLICY` | DOCUMENT_MENTION | DOCUMENT_MENTION |

No reverse relationship is materialized for traversal convenience.

### `RelationVersion`

Logical key:
`(organization_id, relation_id, relation_version, relation_checksum, relation_type,
source_stable_id, target_stable_id)`.

For current M05 V2, `relation_version` is the exact sealed entity-resolution
`batch_version` that owns the relation reference; M03 does not invent a per-relation
version. If M05 later publishes an explicit relation version, that semantic change must be
versioned and producer/consumer-tested before replacing this binding.

Fields:

- identity fields above;
- artifact ID/version/checksum and owner batch/page root;
- evidence root/reference IDs;
- optional producer confidence/validity only when supplied by public contract;
- optional M06 semantic artifact refs attached through deduplication;
- materialized checksum and verification state.

Rules:

- both endpoints must resolve to exact typed entity snapshots before the edge is admitted;
- direction/type/endpoints are immutable;
- M06 `upstream_relation` equal to this M05 relation attaches lineage to the same logical
  relation, not a second business edge;
- missing endpoint or unknown type leaves no edge.

Physical representation may be a directed Neo4j relationship plus a relation-version
identity object when needed for uniqueness/history. The CP00 capability result selects the
minimal representation that still proves uniqueness and version membership.

## 5. Conditional semantic projection

### `SemanticMappingDescriptor`

Logical key: `(mapping_id, mapping_version, mapping_root)`.

Fields:

- eligible M06 artifact kinds;
- semantic-key matcher and exact schema/policy roots;
- result node/relation type;
- subject/object endpoint rules;
- evidence/support requirements;
- allowed producer relation type;
- active/disabled state and approval reference.

Rules:

- disabled by default;
- unknown descriptor/version/root fails closed;
- Claim/Topic/Policy/Document mappings do not exist in MVP;
- changing identity, endpoint or canonical-root semantics requires a new contract version.

### `SemanticProjectionBinding`

Links an exact accepted M06 artifact to an existing entity/relation version or an enabled
semantic graph object.

Fields:

- artifact ID/logical ID/version/checksum;
- disposition `ACCEPTED`;
- evidence root and reference IDs;
- support coverage (must be complete);
- confidence copied from producer;
- applied review receipt ref when present;
- mapping descriptor identity/root;
- optional exact M05 upstream relation.

It stores pointers/metadata only, never protected payload.

## 6. Manifest and membership

### `ManifestRef`

Logical key:
`(organization_id, scope_key, manifest_id, manifest_version, manifest_checksum)`.

Fields include lifecycle observed through the M04 command, receipt identity/checksum and
created timestamp. It does not select itself as current.

### `ObjectMembership`

Logical key:
`(manifest_ref, object_kind, object_identity, object_version_checksum)`.

Fields:

- object kind `ENTITY_VERSION | RELATION_VERSION | SEMANTIC_BINDING`;
- object deterministic key/version checksum;
- state `MATERIALIZED | CURRENT | HISTORICAL | REVOKED`;
- valid-from, activated, tombstoned/revoked timestamps;
- source page receipt.

Rules:

- identity/history is not duplicated per manifest;
- removing one membership never deletes an identity still current elsewhere;
- omitted/unpublished/rejected items have no membership;
- PARTIAL manifest may become current for exactly its published entries.

### `CurrentScopeProjection`

Logical key: `(organization_id, scope_key)`.

Fields:

- current manifest identity/version/checksum;
- M04 completed receipt ID/checksum;
- graph projection version;
- last visibility command ID/checksum;
- state `CURRENT | REVOKED`;
- activated/revoked timestamp.

Rules:

- update uses expected previous manifest version and expected projection version CAS;
- current version cannot regress;
- late v1 fails after v2;
- CURRENT reads require exact token equality or return visibility mismatch/lag.

## 7. Materialization ledger

### `GraphArtifactVerification`

Logical key:
`(organization_id, artifact_id, artifact_version, artifact_checksum)`.

Fields:

- route/manifest/scope/group/producer;
- expected page/item/entity/relation/membership counts;
- accumulated verified counts/root;
- state `REGISTERED | MATERIALIZING | VERIFIED | FAILED_INTEGRITY`;
- safe failure code and timestamps.

### `GraphPageReceipt`

Logical key: `(organization_id, route_id, page_key)`; idempotency key is also unique.

Fields:

- request/page/owner checksum;
- accepted/inserted/unchanged/rejected counts by object kind;
- `L3-M03-GRAPH-ROOT-1` item root;
- committed timestamp and safe status/error.

Rules:

- commits atomically with all page graph mutations;
- exact replay returns prior effect;
- checksum/request conflict fails without mutation;
- M04 checkpoint is acknowledged only after receipt/root readback.

### `VisibilityCommandReceipt`

Logical key: `(organization_id, command_id)`.

Fields include command checksum, target head, expected CAS inputs, status, changed-membership
count, resulting projection version and timestamp. Same ID/different checksum is conflict.

## 8. Read projections

### Node result

- stable ID/type and entity-version checksum;
- artifact identity/checksum;
- manifest membership and current/historical state;
- evidence/source pointer IDs;
- no raw attributes, PII, protected payload or internal Neo4j ID.

### Edge result

- public relation ID/type/version/checksum;
- source/target stable IDs/types and stored direction;
- artifact/membership/evidence pointers;
- optional producer confidence/validity only when present.

### Path result

- ordered node and edge results;
- depth 1–3;
- all objects share the selected eligible snapshot;
- deterministic ordering key and opaque signed cursor.

## 9. State transitions

```text
REGISTERED -> MATERIALIZING -> VERIFIED
                    |
                    +-> FAILED_INTEGRITY

MATERIALIZED --M04 completed-head CAS--> CURRENT
CURRENT --successor activation---------> HISTORICAL
MATERIALIZED/CURRENT --revocation------> REVOKED
```

- Partial page effects do not exist because one page is one transaction.
- Verified content can exist before current activation for audit.
- Visibility lag is an observable read state, not a graph-object state.
- No transition from integrity failure to verified without a new exact artifact version.

## 10. Constraint and index targets

Subject to CP00 support:

- composite uniqueness for stable entity, entity version, manifest ref, page receipt,
  artifact verification, visibility command and current scope projection;
- relationship uniqueness when supported; otherwise deterministic ID + endpoint locking/
  readback or relation-identity node fallback;
- lookup indexes for organization + stable ID/type, manifest membership, scope projection,
  artifact identity, route/page and relation ID/type;
- no index on raw content because raw content is forbidden.

Migration commands are idempotent and recorded in the M03 graph migration ledger.

## 11. Retention and rebuild

Stable identities, immutable versions, relation versions, memberships and receipts are kept
for the project audit/rebuild horizon. Revocation removes serving eligibility, not history.
Rebuild reads exact published manifests and M05/M06 artifacts through M04 authority. AuraDB
Free is a rebuildable projection, not the only durable source of truth.
