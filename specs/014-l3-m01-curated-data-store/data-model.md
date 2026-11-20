# Data Model: L3-M01 — Curated Data Store

**Status**: DESIGN — physical names remain plan-owned until migration review
**Owner**: L3-M01
**Schema boundary**: `layer3_curated` only

## 1. Modeling rules

1. `organization_id` is part of every primary/unique/foreign lookup boundary.
2. Stable business identity, immutable content version and manifest membership are separate concepts.
3. Artifact identity + version + checksum is immutable. A checksum mismatch never updates a row.
4. L3-M04 owns manifest registry, receipt, source-reference catalog and authoritative current head.
   M01 stores verified pointers and a local visibility projection supplied through a public contract.
5. M01 stores processed values only. It does not store raw Mongo records, PDFs, sealed L2 copies or
   provider credentials.
6. JSON-shaped field/value data has a closed/versioned contract. Values used for predicates, joins,
   uniqueness or ordering receive explicit typed columns.
7. Published history is retained. Corrections use successor versions and membership transitions,
   never in-place mutation or hard delete.

## 2. Entity relationship overview

```text
CuratedArtifactVersion 1 ──< CuratedPageReceipt
          │
          ├──< RecordVersion >── RecordIdentity
          ├──< DocumentElementVersion >── DocumentIdentity
          ├──< EntityVersion >── EntityIdentity
          ├──< EntityMemberVersion
          ├──< EntityRelationVersion
          └──< SemanticFactVersion >── SemanticFactIdentity

Any versioned object 1 ──< CuratedMembership >── ManifestBinding
Any versioned object 1 ──< CuratedReferenceBinding >── verified L3-M04 pointer

CurrentScopeProjection ── selects one manifest binding per (organization, scope)
Current read = object version + active membership matching CurrentScopeProjection
```

`ManifestBinding` is an M01-local immutable projection of the exact manifest identity needed for
membership and reads. It is not the L3-M04 registry and cannot create receipts or choose a head.

## 3. Integrity anchors

### 3.1 `curated_artifact_version`

One exact published artifact accepted for M01 materialization.

| Field | Rule |
| --- | --- |
| `organization_id` | Required tenant key |
| `artifact_id`, `artifact_version` | Owner-issued exact identity; immutable |
| `artifact_checksum` | SHA-256 lowercase hex; immutable conflict guard |
| `group_kind` | One of `NORMALIZED_RECORDS`, `NORMALIZED_TEXT`, `ENTITY_RESOLUTION`, `SEMANTIC_ARTIFACTS` |
| `producer_module` | One of `L2-M04`, `L2-M05`, `L2-M06` and consistent with group |
| `contract_name`, `contract_version` | Exact owner public contract used to read |
| `expected_item_count`, `expected_root` | Pinned expected verification values |
| `materialization_state` | `MATERIALIZING`, `VERIFIED`, `FAILED_INTEGRITY` |
| `verified_item_count`, `verified_root` | Set only when all pages reconcile |
| `created_at`, `verified_at` | UTC audit times |

Primary identity: `(organization_id, artifact_id, artifact_version)`. A unique constraint includes
checksum for lookup but application validation distinguishes exact replay from conflict.

Allowed transition: `MATERIALIZING → VERIFIED | FAILED_INTEGRITY`. `FAILED_INTEGRITY` cannot become
`VERIFIED` for the same identity/version/checksum; a corrected owner artifact requires a new version.

### 3.2 `curated_page_receipt`

M01-owned local idempotency evidence, not the L3-M04 materialization checkpoint.

| Field | Rule |
| --- | --- |
| Artifact key | Exact parent artifact identity/version |
| Manifest/group key | Exact route that authorized the page |
| `page_key` | Stable opaque owner page identity/cursor hash |
| `page_number` | Positive when owner supplies it; otherwise null |
| `page_checksum` | Exact owner page checksum |
| `item_count`, `item_root` | Canonical M01 materialized-item result |
| `inserted_count`, `unchanged_count` | Must sum to accepted count |
| `reference_validation_receipt_id/checksum` | Exact L3-M04 validation proof |
| `idempotency_key_hash` | Hash only; raw key is not retained |
| `committed_at`, `correlation_id` | UTC/audit binding |

Unique identity: `(organization_id, manifest_id, manifest_version, group_kind, artifact_id,
artifact_version, page_key)`. Same key + checksum returns the prior result. Same key + different checksum
is `L3-M01-INTEGRITY-CONFLICT`.

## 4. Manifest membership and visibility

### 4.1 `manifest_binding`

Immutable local identity received from L3-M04:

- organization, scope key, manifest ID/version/checksum;
- manifest lifecycle at routing time;
- M08 completeness (`COMPLETE` or `PARTIAL`);
- exact L3-M04 route/reference-validation binding;
- registered time and correlation ID.

It contains no manifest registry state machine, omission body or receipt authority.

### 4.2 `curated_membership`

Links a versioned M01 object to an exact manifest.

| Field | Rule |
| --- | --- |
| Manifest key | Exact `manifest_binding` |
| `object_kind` | `RECORD`, `DOCUMENT_ELEMENT`, `ENTITY`, `ENTITY_MEMBER`, `ENTITY_RELATION`, `SEMANTIC_FACT` |
| `object_identity`, `object_version` | Stable canonical key and immutable version |
| Artifact key | Exact owner artifact that supplied the object |
| `membership_state` | `MATERIALIZED`, `CURRENT`, `HISTORICAL`, `REVOKED` |
| `valid_from`, `tombstoned_at` | UTC; tombstone is membership-local |

Unique identity: manifest + object kind + identity + version. Membership does not clone business rows.

### 4.3 `current_scope_projection`

M01-local projection of the head authorized by L3-M04.

| Field | Rule |
| --- | --- |
| `(organization_id, scope_key)` | Primary identity |
| Manifest ID/version/checksum | Must reference a fully verified local manifest binding |
| Receipt ID/checksum | L3-M04-issued; receipt state in command must be `COMPLETED` |
| `head_version` | Monotonic; lower versions cannot replace higher versions |
| `projection_version` | CAS counter for command replay/concurrency |
| `activated_at`, `correlation_id` | Audit binding |

One transaction validates expected previous head/projection version, switches prior current memberships
to `HISTORICAL`, promotes the new manifest's materialized memberships to `CURRENT`, and stores the new
projection. A revoked command moves matching memberships to `REVOKED`; it never selects a predecessor.

Current reads require the selector to match this projection. A mismatch returns a not-ready/conflict
result rather than silently serving the prior head.

## 5. Records and field states

### 5.1 `record_identity`

Stable record lookup identity:

- organization;
- collection;
- canonical business key when available;
- source record reference and stable `record_key` derived by versioned canonicalization.

At least business key or source record reference is required. Uniqueness is
`(organization_id, collection, record_key)`.

### 5.2 `record_version`

- record identity + record version;
- artifact identity/version;
- event time and source asset ID when applicable;
- typed core projections needed by accepted query paths: customer/order/ticket ID, amount, currency,
  status (nullable because absence state remains in the field map);
- complete `fields` document under contract version `curated-fields.v1`;
- record checksum and created time.

The `fields` document maps canonical path to:

| Property | Rule |
| --- | --- |
| `state` | Exactly one of seven M04 states |
| `value` | Present only for `VALID`; retains normalized type/shape |
| `empty_subtype` | Required only for `EMPTY` |
| `classification` and binding ref | Required for every returnable field |
| `evidence_reference_ids` | Non-empty and organization-consistent |
| `field_checksum` | Exact owner field checksum |

Typed core projection must equal the corresponding `VALID` field value. It remains null for all other
states but the field map preserves why it is null.

Indexes required by accepted queries:

- `(organization_id, collection, business_key)` where business key exists;
- `(organization_id, source_record_reference)`;
- `(organization_id, event_at)` only if cursor ordering uses event time;
- GIN/JSON index only after a measured query justifies it.

## 6. Documents and elements

### 6.1 `document_identity`

Stable organization + document ID with optional source asset ID. It does not contain raw PDF bytes or
provider credentials.

### 6.2 `document_element_version`

- document and stable element identity/version;
- artifact identity/version;
- owner source element ID and parent element ID;
- unique `reading_order` within document version;
- element role/kind, heading/section path, text and text checksum;
- page number plus line/span/cell/citation locator under a versioned locator shape;
- classification/access-policy binding;
- source asset pointer and evidence/source reference pointers;
- element checksum.

Rules:

- reading order is positive, unique and monotonically ordered per document version;
- parent is in the same document/version and precedes child where applicable;
- table cell coordinates appear only for cells;
- supplied text must match its checksum;
- citation locator is mandatory for served text.

Indexes: `(organization_id, document_id, version, reading_order)`,
`(organization_id, source_asset_id)` and exact element identity lookup.

## 7. Canonical entities

### 7.1 `entity_identity`

Stable M05-owned identity unique on `(organization_id, entity_id)`, with entity type:
`CUSTOMER`, `ORDER`, `TICKET_COMPLAINT`, `DOCUMENT`, or `DOCUMENT_MENTION`.

M01 never synthesizes or merges an entity ID.

### 7.2 `entity_version`

- entity identity + M05 snapshot/version;
- snapshot ID/checksum and predecessor snapshot ID;
- artifact identity/version;
- typed business identifiers used by Customer 360;
- full canonical attribute bindings with M04 value/evidence references and classification;
- policy checksum and version checksum.

Unique `(organization_id, entity_id, entity_version)`. Index latest/history lookup on
`(organization_id, entity_id, entity_version DESC)`; current selection still uses membership, not MAX.

### 7.3 `entity_member_version`

- exact M05 member/membership identities/checksums;
- entity ID/version and member state;
- exact normalized output/source record or element reference;
- confidence/decision/evidence roots;
- artifact and manifest membership.

Member identity is owner-issued; M01 does not derive new membership candidates.

### 7.4 `entity_relation_version`

- owner `relation_id` and version/checksum;
- subject entity ID, predicate/relation type, object entity ID;
- confidence and evidence root/pointers;
- artifact and manifest membership.

Both endpoints must exist in the same organization or the page fails reference validation. Index both
`(organization_id, subject_id, predicate)` and `(organization_id, object_id, predicate)`.

## 8. Semantic facts

### 8.1 `semantic_fact_identity`

Stable M06 logical/fact ID and semantic key unique within organization. It does not imply currentness.

### 8.2 `semantic_fact_version`

- fact identity + owner version and predecessor;
- artifact kind and typed fact value/value state;
- non-empty subject IDs;
- processor basis (`RULE`, `MODEL`, or both) and policy/profile roots;
- confidence breakdown and decision score;
- fixed disposition `ACCEPTED`;
- acceptance basis (`MACHINE` or `HUMAN_REVIEWED`) and applied review receipt pointer when present;
- non-empty evidence bindings/root and artifact checksum;
- artifact and manifest membership.

Constraints reject any non-accepted disposition, missing evidence, unsupported subject organization,
or accepted value that cannot be resolved through its protected/public payload contract.

Indexes: `(organization_id, fact_key)`, subject lookup using a normalized association if measured query
requires it, and exact fact identity/version. Do not depend on an unbounded JSON array scan.

## 9. Reference bindings

### `curated_reference_binding`

Normalized pointer association from any versioned object to L3-M04-owned catalog entries:

- organization, object kind/identity/version;
- reference kind `EVIDENCE` or `SOURCE`;
- reference ID and optional exact checksum;
- classification/access-policy reference when applicable;
- L3-M04 validation receipt ID/checksum;
- validation time.

The table stores no provider body. Unique by object + reference kind + reference ID. A required
reference set must be validated as a whole against the page root before commit.

Indexes support `(organization_id, reference_id)` and object-to-reference lookup.

## 10. Authorization and safe projections

M01 stores the complete accepted normalized value under its writer role. Layer 4 has no table grant.
Infrastructure implements read-only projections that:

- require trusted organization/auth context at the application port;
- select only memberships matching the supplied visibility selector;
- return classification and provenance;
- omit values outside authorized data scopes;
- never implement request-time masking policy (Layer 4 responsibility);
- never expose internal page receipts, idempotency hashes or unrestricted PII columns.

Negative grants prove the Layer 4 database role cannot select base PII-bearing tables or perform DML.

## 11. Canonicalization and checksums

- UTF-8, normalized contract-defined JSON, stable key ordering and no volatile fields are used for
  M01-owned item/page roots.
- Owner checksums are verified with the owner's declared algorithm; M01 does not recalculate them using
  a different shape and claim equality.
- M01 records both owner page checksum and its own versioned materialized item/page root.
- Root algorithm/version is part of the write contract and page receipt.
- Counts are per item kind/group. Aggregate manifest reference count is never treated as record count.

## 12. State transitions

### Artifact

```text
MATERIALIZING ──all pages/count/root/reference checks──> VERIFIED
       └────────integrity mismatch────────────────────> FAILED_INTEGRITY
```

### Membership

```text
MATERIALIZED ──M04 completed-head activation──> CURRENT
CURRENT ──successor activation───────────────> HISTORICAL
CURRENT/MATERIALIZED ──revocation────────────> REVOKED
HISTORICAL remains immutable/auditable
```

### Visibility command

- exact replay: returns prior result;
- same command ID with another checksum: conflict;
- lower head version or wrong expected projection version: conflict/no mutation;
- receipt state other than `COMPLETED`: validation failure;
- head artifact set not fully verified: not ready/no mutation.

## 13. Retention and deletion

- Normal operation does not hard-delete published object versions or page receipts.
- Retention/erasure uses a separately approved tombstone/redaction lifecycle with audit and reference
  reachability checks; it is not inferred from manifest omission.
- Disposable integration environments may be rebuilt only through an explicit guarded script.
- Rollback disables composition and uses forward corrective migrations; downgrade does not drop history.

## 14. Migration sequence

1. Create schema, independent version table and owner/writer/reader roles.
2. Create artifact, page receipt, manifest binding, membership and current projection anchors.
3. Create record/document/entity/member/relation/fact identity and version tables.
4. Create reference bindings and safe read projections.
5. Add uniqueness/check constraints and minimal B-tree indexes.
6. Load deterministic fixtures and validate grants/current/history behavior.
7. Add any JSON/partial/performance index only from measured CP03 query plans in a forward revision.

Fresh-database upgrade, repeated upgrade/check-first behavior, restricted-role access and corrective
roll-forward are mandatory migration tests.
