<!-- as-built-note -->
> **Ghi chú as-built (2026-12-01).** Nội dung bên dưới là nghiên cứu và phương án được cân nhắc **ở giai đoạn thiết kế**, giữ lại để trình bày lý do lựa chọn. Những điểm hiện thực khác với thiết kế ban đầu:
>
> - Ranh giới thiết kế gồm cả database/API/MCP; chỉ MongoDB được hiện thực.
> - Kích thước batch chốt 500.
>
> Hành vi hiện tại xem [spec.md](spec.md) và [plan.md](plan.md).

<!-- as-built-note -->-end
# Phase 0 Research — L2-M02 Database, API & MCP Ingestion

**Date**: 2026-10-26  
**Status**: Complete; no unresolved clarification remains.

## R01 — Layer 1 reader compatibility gate

**Decision**: Treat the current Layer 1 MongoDB reader as insufficient for M02 acceptance. Before
M02 business implementation, the Layer 1 owner MUST version and verify a structured-read contract
with an integrity-bound keyset cursor, count and byte budgets, provider observation metadata,
current reference authorization on every call and lossless BSON values/checksum. A new major is
preferred because cursor and checksum semantics change; an additive minor is acceptable only with
an explicit compatibility decision that rejects legacy offset cursors for M02.

**Rationale**: The current reader uses `skip(offset)`, an unbound decimal cursor, `default=str`
checksums, count-only limits, a local post-read clock and a stale caller-supplied reference. M02
cannot repair those guarantees without importing Layer 1 internals or inventing a second contract.

**Alternatives considered**: accept v1 as-is (cannot prove AC03/05/09); query Layer 1 tables for
revocation (constitutional violation); wrap the offset cursor in M02 (still unstable and unbound).

## R02 — Deterministic MongoDB pagination

**Decision**: Use keyset pagination sorted by `_id` ascending with simple binary collation. The
published asset MUST declare one immutable `_id` BSON type from `ObjectId`, UTF-8 string, signed
integer or UUID binary subtype 4. Mixed `_id` types fail publication/read validation in MVP. The
Layer 1-owned opaque cursor binds the complete source/manifest/reference/asset/adapter scope, last
typed `_id`, page sequence, ordering/collation, filter/projection digest, read-policy version,
observation mode and expiry.

**Rationale**: `_id` is unique and supports stable keyset continuation. Offset pagination shifts
under inserts/deletes and becomes slower at large offsets. MongoDB comparison predicates are
type-bracketed, so mixed-type `_id` traversal cannot safely reuse one `$gt` cursor.

**Alternatives considered**: `skip()` offsets (unstable); `$natural` order (not contractual);
mixed-type aggregation pagination (too broad for MVP); process-held cursor/session (not crash
resumable).

## R03 — Observation semantics

**Decision**: Make observation mode explicit and versioned. `BATCH_OBSERVED` is the MVP default:
each batch carries provider observation time/boundary and deterministic key progression but does
not claim a point-in-time collection snapshot. If policy requires exact snapshot consistency, the
Layer 1 reader MUST provide a durable snapshot boundary or fail `SNAPSHOT_UNAVAILABLE`. The
published `provider_version` remains provenance and MUST NOT be called an immutable snapshot unless
the provider proves it.

**Rationale**: A new provider call per batch cannot preserve an in-memory session across crashes.
Majority reads provide durable visibility, not one immutable image. Honest observation semantics
avoid silent mixing or false snapshot claims.

**Alternatives considered**: label majority reads as snapshots (incorrect); keep a long-lived
server cursor (not recoverable); silently restart after snapshot expiry (duplicates/omissions).

## R04 — Filter, projection and resource budgets

**Decision**: MVP filter is `{}` and projection is the complete published document; `_id` is always
included. Command-supplied query expressions are forbidden. Default provider request is 500
records and 8 MiB raw BSON; hard limits are 1,000 records and 16 MiB raw BSON per structured page.
M02 canonical batch storage has an 8 MiB target, 32 MiB hard limit and 24 MiB per-envelope hard
limit to cover a legal 16 MiB MongoDB document plus typed encoding overhead. Whole records only;
oversized single records fail without partial output.

**Rationale**: Two-dimensional bounds keep memory independent of collection size. Empty
filter/full projection preserve source meaning and prevent query/projection injection. Separate raw
BSON and canonical-storage limits make overhead explicit.

**Alternatives considered**: count-only limits (unbounded bytes); arbitrary filter/projection
allowlists (scope and meaning risk); silently truncate a document (data corruption).

## R05 — Lossless BSON representation

**Decision**: `RawEnvelopeV1` owns a typed BSON tree. Documents are ordered key/value entry lists;
arrays preserve order. Tags cover null, boolean, string, int32, int64, IEEE-754 double bits,
Decimal128 BID bytes, epoch-millisecond date, ObjectId, binary subtype plus bytes, Timestamp,
Regex, MinKey, MaxKey, nested document and array. Original field order is retained in the envelope;
the checksum view recursively sorts document keys by UTF-8 bytes and never reorders arrays.

**Rationale**: An untyped dictionary or relaxed JSON loses numeric/BSON distinctions. Canonical
Extended JSON is useful for fixtures but has wrapper-key ambiguity and is not the authoritative
internal value model. A tagged tree supports lossless round-trip plus order-independent checksum.

**Alternatives considered**: relaxed Extended JSON (lossy); canonical Extended JSON as sole model
(wrapper ambiguity and incomplete bit fidelity); raw BSON checksum (field reordering changes hash);
plain `Any` values (implicit coercion risk).

## R06 — BSON allowlist and rejection policy

**Decision**: Support all R05 types, including exact double bits for negative zero, NaN and
infinities; preserve binary UUID subtypes as opaque binary rather than converting to language UUID.
Reject JavaScript/Code, Code-with-scope, deprecated Undefined/DBPointer/Symbol, malformed BSON and
duplicate document keys as `UNSUPPORTED_BSON`. Regex remains inert data and is never executed.

**Rationale**: The allowlist covers normal Atlas documents while excluding executable/deprecated or
ambiguously decoded values. Exact bits/bytes preserve raw meaning.

**Alternatives considered**: normalize NaNs or UUIDs (not lossless); stringify unsupported types
(silent semantic change); accept duplicate keys after dictionary decoding (information already
lost).

## R07 — Record, batch and checksum identity

**Decision**: Record identity hashes a v1 domain separator, exact source binding and typed canonical
`_id`; body checksum hashes a separate domain separator, source binding and canonical typed document.
The semantic batch key hashes contract major, source binding, policy/order versions and input
checkpoint/cursor digest. Batch ID additionally includes ordered record IDs/checksums and next-
cursor digest. Content key hashes canonical serialized batch bytes.

**Rationale**: Separate identities distinguish “same record, changed body” from another record and
let rereads deduplicate without hiding source mutation. Domain separators prevent cross-purpose
hash reuse.

**Alternatives considered**: body checksum as record ID (updates look like new records); M01 command
ID as batch ID (retry/recovery coupling); sequence-only identity (not portable across resume).

## R08 — Output ownership and M04 boundary

**Decision**: M02 owns raw-envelope storage and retrieval. It exposes `RawEnvelopeV1`,
`RawEnvelopeBatchReferenceV1`, `RawEnvelopeBatchReadRequestV1` and
`RawEnvelopeBatchReaderV1`. `ProcessingStepStatusV1.output_artifacts` carries only the foundation
immutable artifact identity/checksum; M04 resolves it through the M02 public reader. M02 MUST NOT
use `Layer3ArtifactPortV1` for raw ingestion output.

**Rationale**: M01 stays payload-blind, M04 avoids table access, and raw ingestion remains owned by
the producing Layer 2 module rather than being mislabeled as production Layer 3 data.

**Alternatives considered**: raw payload in M01 status (contract violation); M04 reads M02 tables
(ownership violation); foundation local Layer 3 sink (development adapter, wrong owner).

## R09 — Durable visibility and crash recovery

**Decision**: Store state/metadata in PostgreSQL `layer2_processing.m02_*` and envelope bodies in an
M02-owned immutable content-addressed blob port. Local filesystem is allowed only for local
checkpoint evidence. Stage canonical content first; then one SQL transaction commits batch receipt,
record index, observations, immutable checkpoint, fenced session CAS and reference-only status
outbox. Public reads expose only SQL-`COMMITTED` receipts. Orphan staged blobs stay invisible and
are removed by bounded cleanup.

**Rationale**: This avoids distributed 2PC while ensuring a checkpoint never becomes visible ahead
of its output. Deterministic content keys make crash retries safe.

**Alternatives considered**: PostgreSQL JSONB/raw body (BSON loss/large rows); cross-store 2PC
(unnecessary); write checkpoint before content visibility (data loss); direct Layer 3 write (scope
violation).

## R10 — Retry, partial page and reference revocation

**Decision**: A provider failure before a complete bounded page yields no `StructuredBatch` and no
M02 commit. Retry reuses the last committed cursor/effect key. Every provider call reauthorizes the
current reference inside the Layer 1-owned boundary. Expiry/revocation preserves the last checkpoint
and returns a reference-inactive status; no automatic cursor reset or replacement reference.

**Rationale**: Partial-page acceptance cannot prove checksum or continuation. Static command copies
cannot prove live revocation, but M02 is forbidden from reading Layer 1 state directly.

**Alternatives considered**: commit partial records (ambiguous continuation); retry from zero
(duplicate effects); trust embedded reference forever (revocation gap).

## R11 — M01 retry checkpoint convergence

**Decision**: Before CP-L2-01 can pass, M01 MUST include the latest committed M02
`CheckpointReferenceV1` on retry/recovery commands. M02 never queries M01 state. This is an M01
owner-contract/application amendment with producer/consumer fixtures, not an M02 workaround.

**Rationale**: The current dispatcher emits `checkpoint=None`; recovery therefore cannot satisfy
resume semantics even if M02 persists a checkpoint.

**Alternatives considered**: M02 discovers checkpoint by M01 tables (forbidden); infer from cursor
alone (missing fenced outcome); always start from zero (duplicate effects).

## R12 — Compatibility, migration and activation

**Decision**: M02 public contracts begin DRAFT strict `1.0`. Raw-value tags, canonicalization,
record identity, batch identity or cursor-binding changes require a new major. Optional provenance
fields may be additive minor changes after fixture evidence. First migration is
`l2m02_0001_nosql_ingestion` revising `l2m01_0001`; only `m02_*` objects are owned. Module-local
composition remains gated and global workers stay unmounted until CP-L2-01 evidence is explicitly
approved.

**Rationale**: These semantics determine persisted identity and cannot drift safely. One Layer 2
migration lineage keeps a deterministic head without granting cross-module write access.

**Alternatives considered**: revision-free parallel M02 head (ambiguous upgrade order); mutate v1
identity semantics in place (stored checksum drift); global activation from local fixtures
(evidence-before-claims violation).

## Primary references

- MongoDB cursor `skip()` and range-query guidance:
  <https://www.mongodb.com/docs/manual/reference/method/cursor.skip/>
- MongoDB BSON comparison order and type bracketing:
  <https://www.mongodb.com/docs/manual/reference/bson-type-comparison-order/>
- MongoDB read concern and long-running query semantics:
  <https://www.mongodb.com/docs/manual/reference/read-concern/>
- MongoDB Extended JSON and BSON types:
  <https://www.mongodb.com/docs/manual/reference/mongodb-extended-json/>
  and <https://www.mongodb.com/docs/manual/reference/bson-types/>
