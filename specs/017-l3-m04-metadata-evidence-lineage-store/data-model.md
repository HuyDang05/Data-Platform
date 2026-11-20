# Data Model: L3-M04 — Metadata, Evidence & Lineage Store

All records are owned by L3-M04 in PostgreSQL schema `layer3_catalog`. Physical column types and DDL
syntax are implementation details, but the keys, relationships and transitions below are binding.
Every tenant-owned key begins with `organization_id` even where abbreviated in prose.

## 1. Canonical identities and roots

### Manifest identity

Exact identity:

```text
(organization_id, scope_key, manifest_id, manifest_version, manifest_checksum)
```

Conflict identity:

```text
(organization_id, scope_key, manifest_version)
```

The first key admits exact replay. The second prevents the same scope/version from acquiring a different
manifest/checksum. `logical_id`, `root_run_id`, `generation`, `quality_report_id`, `lineage_root`,
`workflow_snapshot_id`, `input_root`, `policy_root` and completeness are immutable manifest attributes.

### Entry identity

```text
(manifest identity, group_kind, artifact_id, artifact_version, artifact_checksum)
```

Semantic conflict identity omits checksum. The same artifact may appear in multiple manifests; membership
is therefore separate from artifact/catalog identity.

### Canonical root profiles

- `L3-M04-MANIFEST-ROOT-1`: ordered group metadata, entry identities and omission identities.
- `L3-M04-ENTRY-ROOT-1`: entry identity, references, store obligations and verified store roots.
- `L3-M04-RECEIPT-ROOT-1`: manifest identity/completeness, ordered entry outcomes, omissions and store totals.
- `L3-M04-REFERENCE-ROOT-1`: ordered exact source/evidence/catalog reference identities.
- `L3-M04-LINEAGE-ROOT-1`: ordered typed lineage edges including exact endpoint versions/checksums.

Owner roots from M08/M01/M02/M03/L2 retain their original names. M04 never relabels a local root as an
owner checksum.

## 2. Manifest registry

### `m04_manifest_registry`

Key: exact manifest identity. Additional unique guard: conflict identity.

Fields:

- `logical_id`, `root_run_id`, `generation`;
- lifecycle `PUBLISHED | SUPERSEDED | REVOKED`;
- completeness `COMPLETE | PARTIAL`;
- quality/lineage/workflow/input/policy roots;
- producer contract/schema version;
- manifest root and observed M08 head reference/revision;
- registered/last-observed/superseded/revoked timestamps;
- sanitized integrity status/error and correlation ID.

Rules:

- immutable producer identity/root fields after insert;
- exact replay only updates observation metadata, never content;
- alternate checksum marks the incoming attempt conflict and leaves original unchanged;
- lifecycle may only move `PUBLISHED -> SUPERSEDED | REVOKED`; audit history is retained.

### `m04_manifest_group`

Key: `(manifest identity, group_kind)`.

Fields: required/applicable, applicability proof/reference, owner module, expected entry count/root and route
targets. Unknown group/owner combinations fail before job creation.

### `m04_manifest_entry`

Key: exact entry identity; conflict guard omits checksum.

Fields:

- logical ID, producer, accepted flag, required/applicable flags, size, retention class;
- ordered evidence/source reference IDs and reference-set root;
- applicable store obligations `M01 | M02 | M03 | M04`;
- state `PENDING | FETCHED | VERIFIED | INDEXED | FAILED_INTEGRITY | FAILED_RETRYABLE`;
- attempt/error/next retry, accumulated count/root and verified timestamp.

Rules:

- only accepted entry of an applicable published group becomes materializable;
- all required store obligations must verify before `INDEXED`;
- `FAILED_INTEGRITY` cannot become `INDEXED` on the same exact version.

### `m04_manifest_omission`

Key: `(manifest identity, group_kind, target_id, reason_code, omitted_root)`.

Fields: omitted count/root, owner target ref, quality result ref if public, recorded timestamp.

Rules: never creates route/catalog membership; contributes only to completeness/audit denominator.

## 3. Job, route, lease and checkpoint

### `m04_materialization_job`

Logical key: exact manifest identity. All event/reconcile/resync triggers point to this row.

Fields:

- state `PENDING | RUNNING | COMPLETED | PARTIAL_FAILED | FAILED_INTEGRITY |
  FAILED_RETRYABLE | SUPERSEDED_BEFORE_SYNC | REVOKED`;
- revision, attempt, maximum attempts, next retry/deadline;
- lease owner/acquired/expiry and monotonic fencing token;
- trigger observations and first/latest correlation IDs;
- required/verified/failed/omitted counts;
- created/started/finished timestamps and safe failure.

Rules:

- only current revision+fence can mutate progress;
- acquisition increments both revision and fence;
- exact duplicate trigger does not create a second job;
- terminal integrity/revoked states are not generic retry candidates.

### `m04_materialization_route`

Key: deterministic route ID derived from manifest+group+artifact+version+checksum+target store.

Fields: store owner, public contract/version, exact artifact and expected owner roots, state, dispatch/attempt
timestamps, last safe error.

An entry may have multiple routes (for example entity resolution to M01 and M03). A route does not select
latest and cannot change target store after creation.

### `m04_materialization_checkpoint`

Key: `(route_id, page_key)`; page conflict guard omits page checksum.

Fields:

- page number/start cursor/next cursor and page checksum;
- expected/accepted/inserted/unchanged/rejected counts;
- owner item root and store item root/profile;
- job revision/fence/attempt that recorded the checkpoint;
- state `COMMITTED | VERIFIED | CONFLICT`;
- committed/verified timestamps and safe error.

Rules:

- stored only after store commit/result is available;
- exact replay returns the previous logical effect;
- alternate page checksum is integrity conflict;
- checkpoint advancement and outbox record are atomic in M04.

### `m04_store_verification`

Key: `(route_id, store_module, artifact identity)`.

Fields: expected and observed totals/roots, projection/receipt IDs, reference/evidence roots, state
`PENDING | VERIFIED | FAILED_INTEGRITY | RETRYABLE`, timestamps/error.

This is M04's normalized view of existing M01/M02/M03 public results; it does not replace owner receipts.

## 4. Reference validation

### `m04_reference_validation_receipt`

Key: `(organization_id, receipt_id)`; unique checksum.

Fields:

- manifest/entry identity;
- ordered reference IDs and `L3-M04-REFERENCE-ROOT-1`;
- resolved/missing/invalid counts;
- state `VALID | INVALID | PARTIAL`;
- required missing codes, generated/expiry timestamps and receipt checksum.

Rules:

- only `VALID` can authorize a required store route;
- `PARTIAL` is allowed only when all missing fields are optional by producer contract;
- receipt cannot validate references from another tenant/manifest entry.

## 5. Receipt and head

### `m04_materialization_receipt`

Key: `(organization_id, receipt_id)`; unique `(manifest identity, receipt_revision)` and checksum.

Fields:

- manifest identity and M08 completeness;
- state `PENDING | PARTIAL_FAILED | FAILED_INTEGRITY | COMPLETED | REVOKED`;
- required/verified/failed entry counts and omissions grouped by reason;
- per-store counts/roots/projection tokens;
- catalog/reference/evidence/lineage roots;
- started/finished timestamps, correlation and safe failures;
- immutable `L3-M04-RECEIPT-ROOT-1`/checksum.

Completion predicate:

```text
all required applicable published entries INDEXED
and every applicable store verification VERIFIED
and all required source/evidence/lineage references VALID
and manifest lifecycle is not REVOKED
```

M08 `PARTIAL` does not alter this predicate; omissions are outside the entry numerator.

### `m04_current_head`

Key: `(organization_id, scope_key)`.

Fields:

- current manifest identity/checksum and completed receipt ID/checksum;
- head revision and deterministic head token;
- per-store projection versions/tokens;
- eligibility `CURRENT | REVOKED | NOT_READY`;
- activated/revoked timestamps and last command correlation.

CAS rules:

- target receipt must be `COMPLETED` and exact manifest-bound;
- target version must be strictly greater than current, except exact replay returns unchanged;
- expected head revision and previous version must match;
- every required store token must match target manifest before state `CURRENT`;
- late lower/equal-different checksum cannot change head.

### `m04_visibility_command`

Key: `(organization_id, command_id)`; unique command checksum.

Fields: action, target store/scope/manifest/receipt, expected previous/projection versions, result projection
version/status, attempt/error/timestamps. It is the durable saga ledger for owner visibility commands.

## 6. Membership and catalog

### `m04_manifest_membership`

Key: `(manifest identity, catalog_object_id)`.

Fields: state `MATERIALIZED | CURRENT | HISTORICAL | REVOKED`, store pointer, activated/tombstoned/revoked
timestamps and visibility command ID.

Rules:

- identity/history is not copied per current scope beyond membership;
- successor activation changes scope membership but does not delete catalog objects;
- an object is globally unreferenced only when no current membership remains; M04 still retains history.

### `m04_artifact_catalog`

Key: `(organization_id, catalog_object_id)` with a deterministic unique owner pointer:
`(store_module, object_kind, public_object_id, object_version, object_checksum)`.

Fields:

- artifact/manifest entry binding, producer, classification/sensitivity;
- public store pointer (never internal DB/Neo4j ID);
- evidence/source reference set roots;
- quality/disposition metadata only when publicly supplied;
- catalog state `REGISTERED | VERIFIED | INVALID`; created/verified timestamps.

Kinds include curated record/document element/entity/fact, vector chunk/profile/vector-set pointer, graph
node/relation pointer, quality result and published artifact.

## 7. Source reference

### `m04_source_reference`

Key: `(organization_id, source_reference_id, reference_version, reference_checksum)`.

Common fields:

- provider `GOOGLE_DRIVE | MONGODB` and source asset ID;
- L2 run/root run/generation, sealed artifact/checksum;
- upstream L1 manifest/lineage exact ref when available;
- classification and public owner contract/version;
- field availability map and verified timestamp.

Drive variant:

- required: `file_id`;
- revision ID availability/value;
- modified time availability/value;
- provider checksum availability/value/algorithm.

Mongo variant:

- required: collection name and canonical `_id` representation/checksum;
- database/source asset reference when publicly supplied;
- document revision/provider checksum normally `NOT_PROVIDED` unless owner proves otherwise.

Availability enum: `PRESENT | NOT_PROVIDED | NOT_APPLICABLE`. The value must be null unless `PRESENT`.

## 8. Evidence and lineage

### `m04_evidence_pointer`

Key: `(organization_id, evidence_id, evidence_version, evidence_checksum)`.

Fields:

- evidence kind `RECORD | DOCUMENT | ENTITY | SEMANTIC | CHUNK | GRAPH_RELATION`;
- support role `PRIMARY | CORROBORATING | CONTRADICTING | CONTEXT`;
- exact artifact/catalog/source bindings;
- optional document locator: element/citation/page/line/code-point span with availability;
- origin producer/contract/version and classification;
- state `VERIFIED | PARTIAL | INVALID`, missing link codes and timestamps.

Non-document evidence must mark page/line/span `NOT_APPLICABLE`; no synthetic locator.

### `m04_lineage_edge`

Key: deterministic `(organization_id, edge_id, edge_version, edge_checksum)`.

Fields:

- typed endpoints (catalog/source/evidence/manifest/run) with exact version/checksum;
- edge kind `MATERIALIZED_FROM | SUPPORTED_BY | CITES | DERIVED_FROM | SOURCED_FROM |
  PRODUCED_BY_RUN | GOVERNED_BY_MANIFEST | SUPERSEDES`;
- assertion class `OWNER_ASSERTED | MATERIALIZATION_BINDING`; no free-form inferred fact;
- producer/contract, required flag, classification, state `VERIFIED | BROKEN | REVOKED`;
- missing/break reason and timestamps.

Rules:

- endpoint tenants match edge tenant;
- edge cannot upgrade inference into M08-accepted fact;
- required broken edge blocks entry/receipt completion;
- cycles are allowed only in version/supersession graph, but read traversal is always bounded.

### `m04_lineage_query_audit`

Key: request/correlation ID. Stores tenant, trusted actor/purpose, query kind/anchor, pinned head/manifest,
limits, result completeness/count and safe outcome. It never stores returned raw snippets/payload.

## 9. Reconciliation, event and resync state

### `m04_inbox`

Key: normalized event/dedupe ID. Fields include original/canonical event type, exact manifest reference,
payload checksum/reference, received/processed state and timestamps. Event payload remains reference-only.

### `m04_outbox`

Key: event ID. Events include receipt state, head advanced/revoked, lag and resync accepted/completed.
Fields are references, checksums, safe counts/status/correlation only.

### `m04_reconciliation_cursor`

Key: `(organization_id, cursor_kind, partition_key)`.

Fields: opaque producer cursor, last manifest/order watermark, scan lease/fence, last success/error and next run.
Cursor advances only in the same transaction that durably registers every item in the returned page.

### `m04_resync_request`

Key: `(organization_id, resync_id)`; idempotency key unique per tenant.

Fields: trusted actor/purpose, selector (manifest/scope/cursor range), mode `VERIFY_ONLY | REPAIR | REBUILD_TEST`,
reason/correlation, state `ACCEPTED | RUNNING | COMPLETED | FAILED | REBUILD_NOT_POSSIBLE`, counts/timestamps/error.

## 10. State transitions

```text
Manifest: PUBLISHED -> SUPERSEDED | REVOKED

Job: PENDING -> RUNNING -> COMPLETED
                    |     -> PARTIAL_FAILED
                    |     -> FAILED_RETRYABLE -> PENDING
                    |     -> FAILED_INTEGRITY
                    |     -> SUPERSEDED_BEFORE_SYNC | REVOKED

Entry: PENDING -> FETCHED -> VERIFIED -> INDEXED
                  |           |
                  +----------> FAILED_RETRYABLE -> PENDING (new attempt)
                  +----------> FAILED_INTEGRITY (terminal for exact version)

Membership: MATERIALIZED -> CURRENT -> HISTORICAL
                              |          |
                              +--------> REVOKED
```

No integrity failure becomes successful without a new exact version/contract truth. A failed visibility
activation leaves the previous head current and the new receipt completed-but-not-current.

## 11. Constraints and indexes

Mandatory uniqueness implements every key/conflict guard above. Additional indexes support:

- jobs by state/next retry/lease expiry and deterministic claim order;
- entries/routes/checkpoints by manifest/job/status;
- head by tenant/scope/version/token;
- catalog by artifact/store/object and current membership;
- source/evidence by stable provider identity and reverse catalog lookup;
- lineage by `(org, from_type, from_id)` and `(org, to_type, to_id)` plus edge kind/state;
- outbox/inbox by publish/process state and retry time;
- audit by tenant/correlation/time without payload indexes.

All foreign keys remain inside `layer3_catalog`. Cross-module references are validated values, not database FKs.

## 12. Retention and rebuild

Immutable manifests, entries, omissions, receipts, heads/history, catalog pointers and lineage are retained for
the configured audit horizon. Operational inbox/outbox/checkpoint data may be compacted only after receipt/head
and audit retention guarantees are met. Revocation removes eligibility, not history.

Rebuild preflight resolves every required L2 exact entry through public readers. The rebuilt target cannot become
current until counts/roots/source references/lineage and head match the recorded receipt. A retention gap remains
an auditable failed resync; it is never filled from private tables or guessed provider metadata.
