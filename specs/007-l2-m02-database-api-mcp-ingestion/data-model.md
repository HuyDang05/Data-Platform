# Data Model — L2-M02 Database, API & MCP Ingestion

**Status**: Phase 1 design  
**Owner**: L2-M02  
**Schema**: `layer2_processing`  
**Table prefix**: `m02_`  
**Planned revision**: `l2m02_0001_nosql_ingestion` after `l2m01_0001`

M02 metadata/state is PostgreSQL-authoritative. Raw-envelope bodies live in an M02-owned immutable
content store behind a port; the database stores identities, checksums, byte ranges and visibility
receipts, not raw documents. No table has a foreign key into Layer 1, M01, M04 or Layer 3.

## Aggregate boundaries

### Ingestion session aggregate

`IngestionSession` owns one accepted M01 step/effect binding, current fencing token, read policy,
monotonic checkpoint sequence and lifecycle state. It never changes source/manifest/asset binding.

### Batch commit aggregate

`RawEnvelopeBatchReceipt` owns one semantic input checkpoint, one immutable content key, ordered
record index, read/drift observations and the following checkpoint. A batch becomes externally
readable only when its receipt is `COMMITTED` in the same transaction that advances the session.

### Command/status delivery aggregates

`CommandInboxRecord` deduplicates M01 delivery. `StatusOutboxRecord` carries a reference-only M01
status. Broker acknowledgement is not the source of truth for either ingestion output or progress.

## Public value model

### TypedBsonValueV1

Recursive tagged union:

| Tag | Value representation | Rule |
| --- | --- | --- |
| `DOCUMENT` | ordered entries `{key, value}` | retain source order; reject duplicate keys |
| `ARRAY` | ordered values | order is significant |
| `NULL` | no value | distinct tag |
| `BOOLEAN` | boolean | no numeric coercion |
| `STRING` | UTF-8 string | preserve exact Unicode scalar sequence |
| `INT32`, `INT64` | signed decimal string | width is part of value |
| `DOUBLE` | 16-char IEEE-754 bit hex | preserve `-0`, NaN payload and infinities |
| `DECIMAL128` | 32-char BID byte hex | preserve exact 128-bit representation |
| `DATE_TIME` | signed epoch-millisecond string | BSON stores no source timezone |
| `OBJECT_ID` | 24 lower-hex characters | exact 12 bytes |
| `BINARY` | subtype byte + base64 bytes | UUID subtypes remain opaque binary |
| `TIMESTAMP` | unsigned seconds + increment | not converted to datetime |
| `REGEX` | pattern + sorted option string | inert data; never executed |
| `MIN_KEY`, `MAX_KEY` | no value | distinct ordering sentinels |

JavaScript/Code, Code-with-scope, Undefined, DBPointer, Symbol, malformed BSON and duplicate keys
are rejected before any batch becomes visible.

### RawEnvelopeV1

| Field group | Required content |
| --- | --- |
| Contract | `schema_version=1.0`, `message_type=RAW_ENVELOPE` |
| Workflow | organization, run, step, snapshot, command, semantic effect and fencing identity |
| Source | source/config/manifest/version/reference/asset and exact adapter pin |
| Provider | provider asset ID/version and observation mode/boundary |
| Record | stable `record_id`, typed canonical `_id`, ordered `TypedBsonValueV1` document |
| Integrity | `record_checksum`, encoding/checksum algorithm versions |
| Pagination | batch ID/sequence, input cursor digest and source checkpoint reference |
| Time | provider `source_observed_at`, M02 `ingested_at` in UTC |
| Provenance | versioned, reference-only provider/source provenance |

Raw credential, Atlas URI and resolved secret fields do not exist.

### RawEnvelopeBatchReferenceV1

Small immutable public reference with organization/run/step/source/manifest/asset binding; batch
reference and sequence; foundation `ImmutableArtifactReferenceV1` of kind
`RAW_ENVELOPE_BATCH`; record count/canonical byte size; batch checksum/format version; source
observation interval; and an M02 checkpoint reference. It contains no envelope body.

### RawEnvelopeBatchReadRequestV1

Organization plus exact artifact ID/version/checksum and expected source binding. M02 authorizes
the caller/module and returns only a committed matching batch. Wrong tenant/checksum/binding is a
non-disclosing not-found outcome.

## Persisted entities

### CommandInboxRecord — `m02_command_inbox`

| Field | Rule |
| --- | --- |
| `organization_id`, `command_id` | Composite primary identity |
| `command_digest` | Canonical SHA-256; same ID/different digest conflicts |
| `run_id`, `step_run_id`, `snapshot_id` | Exact M01 context |
| `semantic_effect_key` | Immutable M01 effect binding |
| `fencing_token`, `attempt` | Accepted command attempt |
| `delivery_count` | Monotonic, starts at 1 |
| `outcome`, `reason_code` | Immutable first outcome/safe failure |
| `session_id` | Present when accepted |
| `first_received_at`, `last_received_at` | UTC |

### IngestionSession — `m02_ingestion_sessions`

| Field | Rule |
| --- | --- |
| `organization_id`, `session_id` | Tenant-first primary identity |
| `run_id`, `step_run_id`, `semantic_effect_key` | Unique active effect binding |
| source/config/manifest/reference/asset | Immutable exact source binding |
| adapter key/version/checksum | Immutable pin |
| provider database/collection/version | Published scope only |
| `read_policy_version`, `ordering_version`, `bson_format_version` | Immutable semantics |
| `state` | State machine below |
| `current_fencing_token` | Monotonic; lower status/command cannot mutate |
| `current_checkpoint_sequence` | Monotonic, starts at 0 |
| `revision` | Optimistic concurrency value |
| `deadline_at`, `created_at`, `updated_at`, `terminal_at` | UTC lifecycle |

Unique `(organization_id, semantic_effect_key, source_binding_digest)` prevents duplicate sessions.

### RawEnvelopeBatchReceipt — `m02_batch_receipts`

| Field | Rule |
| --- | --- |
| `organization_id`, `batch_reference_id` | Tenant-first identity |
| `session_id`, `sequence` | Unique monotonic batch position |
| `semantic_batch_key` | Unique input-checkpoint/effect identity |
| `batch_id` | Ordered records plus next-cursor identity |
| `input_cursor_digest`, `next_cursor_digest` | No unbound cursor identity |
| `content_key`, `content_checksum` | Immutable content-addressed storage identity |
| `format_version` | Canonical serialized batch format |
| `record_count`, `raw_bson_bytes`, `canonical_bytes` | Bounded safe metrics |
| `source_observed_from/to`, `ingested_at` | Observation and ingestion times |
| `state` | `STAGED`, `COMMITTED`, `QUARANTINED` |
| `committed_at` | Required only for visible batch |

Same semantic key with another batch/content digest quarantines the session; it never overwrites.

### RawEnvelopeIndex — `m02_raw_envelope_index`

| Field | Rule |
| --- | --- |
| organization/batch/ordinal | Composite primary identity |
| `record_id`, `record_checksum`, `typed_id_checksum` | Stable immutable identity/integrity |
| `content_offset`, `content_length` | Range inside canonical batch blob |

Unique `(organization_id, batch_reference_id, record_id)`. No raw values are stored in this row.

### IngestionCheckpoint — `m02_ingestion_checkpoints`

| Field | Rule |
| --- | --- |
| organization/session/sequence | Composite immutable identity |
| `checkpoint_reference_id` | Public reference identity |
| `prior_checkpoint_reference_id` | Null only for sequence zero |
| `opaque_cursor`, `cursor_digest` | Layer 1-owned token plus integrity identity |
| `binding_digest` | Source/manifest/asset/adapter/policy/order/observation binding |
| `batch_reference_id` | Exact committed output preceding this checkpoint |
| `is_terminal` | True only at EOF |
| `committed_at` | UTC |

The opaque cursor is not a credential. It is encrypted at rest when policy classifies provider
location/observation material as sensitive. No update/delete operation is exposed.

### ReadObservation — `m02_read_observations`

Batch identity, provider version, database/collection scope digest, observation mode/boundary,
source time interval, safe count/byte metrics and read-policy version. It contains no query text,
credential or raw field value.

### SchemaDriftObservation — `m02_schema_drift_observations`

Organization/batch identity, drift class, safe field path or field-path hash, prior/current BSON
type signature, affected record count, first/last ordinal and observation time. A bounded overflow
record preserves total omitted observation count without copying raw values.

### StatusOutboxRecord — `m02_status_outbox`

Organization/status/command/session identity; serialized strict `ProcessingStepStatusV1` digest;
checkpoint and artifact-reference identities; state (`PENDING`, `PUBLISHED`, `ACKNOWLEDGED`,
`ABANDONED`); publish attempts; next attempt and publish/ack times. Serialized status is validated
to contain no raw document or credential fields.

### ContentStagingRecord — `m02_content_staging`

Optional local operational index: organization, deterministic content key/checksum, staged time,
linked receipt or null, cleanup eligibility and attempt count. It contains no body. A bounded
collector removes only unreferenced content older than the safety window.

## Session state transitions

```text
RECEIVED -> VALIDATING
VALIDATING -> READING | QUARANTINED | FAILED | REFERENCE_INACTIVE
READING -> COMMITTING | RETRY_WAIT | QUARANTINED | FAILED | REFERENCE_INACTIVE
COMMITTING -> READING | SUCCEEDED | RETRY_WAIT | QUARANTINED | FAILED
RETRY_WAIT -> READING | FAILED | REFERENCE_INACTIVE
SUCCEEDED | FAILED | QUARANTINED | REFERENCE_INACTIVE -> terminal
```

Guards:

- Only the current fencing token and expected revision may transition a session.
- `READING` requires a currently authorized reference and last committed checkpoint.
- `COMMITTING` requires a complete bounded page and fully staged deterministic content.
- Checkpoint sequence advances only with a `COMMITTED` batch receipt and status-outbox intent.
- EOF commits a terminal checkpoint before `SUCCEEDED`.
- Terminal sessions return their prior receipt/status on redelivery and never reopen.

## Batch visibility protocol

1. Canonicalize a complete page in a bounded spool and calculate all identities.
2. Stage immutable content by deterministic content key; repeated identical stage is a no-op.
3. Begin SQL transaction and verify session revision/fence/input checkpoint.
4. Insert or verify receipt/index/observations/checkpoint.
5. Advance session checkpoint/revision and insert reference-only status-outbox record.
6. Mark receipt `COMMITTED` and commit SQL.
7. Publish status asynchronously; M02 public reader exposes only committed receipt/content pairs.

Crashes before step 6 leave no visible checkpoint/output. A blob staged without SQL commit is an
invisible orphan. Crashes after step 6 reuse the receipt and outbox identity.

## Relationships

```text
CommandInboxRecord       * ── 1 IngestionSession
IngestionSession         1 ── * RawEnvelopeBatchReceipt
RawEnvelopeBatchReceipt  1 ── * RawEnvelopeIndex
RawEnvelopeBatchReceipt  1 ── 1 IngestionCheckpoint
RawEnvelopeBatchReceipt  1 ── * ReadObservation
RawEnvelopeBatchReceipt  1 ── * SchemaDriftObservation
IngestionSession         1 ── * StatusOutboxRecord
RawEnvelopeBatchReceipt  1 ── 1 immutable content object
```

## Index, retention and migration rules

- All operational indexes start with `organization_id`; worker indexes include state/time/fence.
- No cross-module foreign key or write exists.
- Dedupe/session/batch/checkpoint/checksum tombstones outlive the configured replay/audit window so
  cleanup cannot enable duplicate effects.
- Raw content retention is M02 policy. Deletion requires expired retention plus no active/replay
  reference; metadata retains deletion evidence and checksum.
- Migration verification covers fresh/repeated upgrade, exact Layer 2 head, only `m02_*` ownership,
  tenant uniqueness, CAS/fencing, immutable receipts/checkpoints and forward corrective rollback.
- Operational rollback disables M02 composition/consumers, drains or expires leases and preserves
  committed content, receipts and checkpoints; it does not drop data.
