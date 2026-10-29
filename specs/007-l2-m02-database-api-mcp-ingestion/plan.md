# Implementation Plan: L2-M02 — Database, API & MCP Ingestion

**Branch metadata**: `007-l2-m02-database-api-mcp-ingestion`
**Working branch at planning time**: `main`  
**Date**: 2026-10-26  
**Spec**: [spec.md](spec.md)

## Summary

Implement L2-M02 as the sole owner of published MongoDB ingestion, lossless raw-envelope output,
schema-drift observation and durable read checkpoints. M02 consumes only M01's versioned
`INGEST_RECORDS` command and Layer 1's versioned public structured-reader boundary. It returns
reference-only status to M01 and exposes committed raw batches to M04 through an M02-owned reader.

The first delivery is blocked on two owner-contract convergence items: Layer 1 must replace its
offset/lossy/static-reference MongoDB read semantics with bound keyset, byte-bounded, BSON-safe,
currently authorized reads; M01 recovery must resend the last committed M02 checkpoint. M02 MUST
not compensate with Layer 1/M01 table access.

PostgreSQL `layer2_processing.m02_*` rows are authoritative for session, dedupe, visibility and
checkpoint state. Raw-envelope bodies use an M02-owned immutable content port with staged-content/
SQL-visibility semantics. The local filesystem adapter is checkpoint-only and is neither Layer 3
nor a production object store.

## Scope lock

### Included

- DRAFT v1 typed BSON, raw envelope, batch reference/read, checkpoint and drift contracts.
- Producer/consumer convergence with M01 step command/status and Layer 1 asset read contracts.
- Exact published MongoDB Atlas database/collection reads only.
- Framework-free binding, identity, BSON codec, drift, batch and checkpoint invariants.
- Durable command/session/batch/checkpoint/outbox state and M02-owned immutable content port.
- Keyset `_id` pagination, full-document projection, empty filter, count/byte bounds and explicit
  batch-observation semantics.
- Idempotent redelivery/resume, staged-content crash recovery, reference revocation and safe errors.
- Module-local consumer/worker/composition behind CP-L2-00/M01 capability gates.
- Contract, architecture, migration, Atlas, security, recovery, performance and CP-L2-01 evidence.

### Excluded

- PostgreSQL/REST/OpenAPI/MCP/DynamoDB/Cassandra ingestion acceptance.
- Drive/file extraction and all M03 behavior.
- Normalization, cleaning, entity/semantic work, chunking/embedding or quality decisions.
- Command-supplied MongoDB filter/projection/pipeline/sort expressions.
- Direct Layer 1/M01/M04 table access or imports of their internals.
- `Layer3ArtifactPortV1`, Layer 3 storage/catalog/search/vector ownership.
- Global runtime activation, new Docker/Kubernetes topology and production object-store selection.
- Claiming M04 correctness from a protocol consumer fixture.

## Constitution check — pre-design

| Gate | Result | Plan evidence |
| --- | --- | --- |
| One owning module and no feature-first package | PASS | All business behavior is owned by `layer2/database_api_mcp_ingestion`; shared code remains technical contracts only. |
| Versioned contract precedes implementation | PASS | DRAFT schemas/examples and L1/M01 compatibility gates precede domain/application work. |
| Domain remains framework-free | PASS | Typed BSON, identity, drift and checkpoint rules use framework-free values; PyMongo stays in infrastructure. |
| Cross-module access uses public contracts only | PASS | L1 reader, M01 command/status and M04 raw-batch reader are versioned boundaries; no internal import/table query is permitted. |
| Data/migration ownership is explicit | PASS | M02 alone writes `m02_*` and its content store; no cross-module foreign key/write exists. |
| Secrets, tenant scope, retries and audit are designed | PASS | Current authorization, opaque credentials, tenant-first keys, bounded retry, fencing and redacted evidence are mandatory. |
| Verification and evidence gates are defined | PASS | Quickstart/traceability separate local fixtures, live Atlas and CP-L2-01 status. |

No constitutional exception or ADR is required. Implementing against the current unsafe offset
reader, writing Layer 3 directly or mounting globally before evidence would fail these gates.

## Technical context

**Runtime/dependencies**: Python 3.12.11; existing Pydantic 2.13.5, SQLAlchemy 2.0.52, Alembic
1.19.2, psycopg 3.3.5, PyMongo 4.19.0, Celery 5.6.3, Redis client 6.4.0, pytest 9.1.1,
jsonschema 4.25.1, Ruff 0.16.6 and mypy 2.3.1. No new dependency.

**Storage/migration namespace**: M02 owns `layer2_processing.m02_*` and revision
`l2m02_0001_nosql_ingestion`, which revises `l2m01_0001` in the single Layer 2 lineage. M02 owns an
immutable content-store port; local filesystem implementation is development/checkpoint-only.

**External systems**: M01 JSON step command/status; Layer 1 public published-asset reader; MongoDB
Atlas through the existing PyMongo infrastructure dependency; PostgreSQL; existing JSON-only
Celery/Redis delivery; future M04 public protocol consumer.

**Performance budgets**: provider request target 500/hard 1,000 records; target 8 MiB/hard 16 MiB
raw BSON; canonical batch target 8 MiB/hard 32 MiB; single canonical envelope hard 24 MiB;
provider timeout 10 seconds; 99% bounded batches reach durable output or classified outcome within
30 seconds; status claims target 100/hard 200; memory bounded by one page plus one canonical spool.

**Compatibility strategy**: M02 contracts start strict DRAFT `1.0`. Additive optional provenance
requires registered minor plus fixture evidence. BSON tags/encoding, identity/checksum material,
cursor binding and raw-batch format changes require a new major and migration/dual-reader decision.
Layer 1 read convergence is owner-versioned; M01 generic artifact/checkpoint shapes are reused rather
than adding raw payload fields.

**Open technical unknowns**: None. Production content-store technology and deployment/SLO
hardening are explicitly deferred; they do not alter the M02 port or identity semantics.

## Blocking owner-contract convergence

### Layer 1 structured reader

Before M02 implementation consumes live data, the Layer 1 owner must provide executable producer
fixtures and registry/ADR changes proving:

- keyset `_id` pagination with one published `_id` type and bound opaque cursor;
- empty filter/full projection, simple binary collation and exact published collection;
- count plus raw-BSON byte bounds before materializing an oversized page;
- BSON-preserving records/checksum and provider observation boundary;
- current reference/capability/revocation validation on every call;
- no legacy offset cursor accepted for M02.

A new major reader contract is preferred. If the owner keeps major v1 before production release,
the compatibility decision must document why the semantic hardening is safe and update every
producer/consumer fixture. M02 adds no duplicate L1 contract.

### M01 checkpoint redelivery

M01 recovery/dispatch must attach the last committed M02 `CheckpointReferenceV1` to a recovered
attempt while preserving semantic effect key and fencing. Producer/consumer fixtures must prove
new attempts resume rather than start at collection beginning. M02 never queries M01 persistence.

### M04 consumer

Planning may use a deterministic M04 protocol consumer of `RawEnvelopeBatchReaderV1`; contract
maturity remains DRAFT until the future M04-owned spec and compatibility evidence accept it.

## Core design

### Command intake and session

1. Strictly parse an M01 command for `L2-M02/INGEST_RECORDS`.
2. Validate tenant, workflow/fence, source/manifest/reference/asset/adapter binding and checkpoint.
3. Deduplicate by organization/command digest and semantic effect/source binding.
4. Create or resume one fenced `IngestionSession` with immutable read/order/BSON policy versions.
5. Return the prior outcome for redelivery; same ID/different digest quarantines without mutation.

### Published read and BSON codec

- Build `AssetReadRequest` only from canonical command handoff and sealed policy.
- Layer 1 reauthorizes reference and exact collection before every provider call.
- Cursor traversal is `_id` keyset with a single declared supported `_id` type.
- M02 converts provider BSON to the tagged lossless tree. Envelope retains field order; checksum
  view recursively sorts document keys and preserves array order/type tags/exact bits.
- JavaScript/deprecated/duplicate-key/malformed BSON fails the complete page; no coercion occurs.

### Drift observation

- Compare bounded field-path/type signatures between records and prior committed observation.
- Emit `FIELD_ADDED`, `FIELD_REMOVED`, `TYPE_CHANGED` and `MIXED_SHAPE` metadata only.
- Never copy raw values into drift/audit/log rows. Overflow uses a bounded count marker.
- Drift is informational unless the sealed policy defines a safety bound; M04 owns normalization.

### Durable batch visibility

1. Build a complete canonical batch in a bounded spool and calculate record/batch/content identities.
2. Stage content idempotently at its deterministic content key.
3. In one SQL transaction, verify revision/fence/input checkpoint; insert receipt/index/evidence/
   next checkpoint; advance session; and insert reference-only status outbox.
4. Mark the receipt committed and expose it through the M02 reader only after SQL commit.
5. Retry reuses staged content/receipt. Invisible orphan content is removed by bounded cleanup.

### Status, completion and recovery

- Intermediate success returns checkpoint and raw-batch artifact references only; terminal EOF
  returns final checkpoint/receipt and `SUCCEEDED`.
- Retryable provider failures preserve input checkpoint and M01 deadline/budget/effect key.
- Reference inactive, stale cursor, source mutation ambiguity or effect conflict fails closed.
- Outbox publish/ack redelivery uses deterministic status identity and never exposes raw content.

## Concrete structure

```text
src/data_platform/layer2/database_api_mcp_ingestion/
├── domain/
│   ├── bson_values.py
│   ├── canonicalization.py
│   ├── identifiers.py
│   ├── bindings.py
│   ├── batches.py
│   ├── checkpoints.py
│   ├── drift.py
│   ├── sessions.py
│   └── errors.py
├── application/
│   ├── commands/
│   │   ├── consume_step.py
│   │   ├── ingest_next_batch.py
│   │   └── recover_ingestion.py
│   ├── queries/
│   │   └── read_raw_batch.py
│   ├── models.py
│   └── authorization.py
├── ports/
│   ├── asset_reader.py
│   ├── persistence.py
│   ├── raw_content.py
│   ├── messaging.py
│   ├── policy.py
│   ├── clock.py
│   └── audit.py
├── infrastructure/
│   ├── db/
│   ├── content/
│   │   └── local.py
│   ├── messaging/
│   ├── layer1_reader.py
│   └── bson_codec.py
├── public/v1/
├── workers/
└── composition.py

migrations/layer2/versions/
└── l2m02_0001_nosql_ingestion.py

tests/layer2/
├── contract/database_api_mcp_ingestion/
├── unit/database_api_mcp_ingestion/
├── integration/database_api_mcp_ingestion/
├── security/database_api_mcp_ingestion/
├── performance/database_api_mcp_ingestion/
├── e2e/checkpoints/
└── fixtures/database_api_mcp_ingestion/

specs/007-l2-m02-database-api-mcp-ingestion/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── contracts/
├── quickstart.md
└── traceability.md
```

No PostgreSQL/REST/MCP/DynamoDB/Cassandra adapter, normalization code, Layer 3 writer or management
API is added by this module plan.

## Design artifacts

- [research.md](research.md): cursor, BSON, ownership, atomicity and compatibility decisions.
- [data-model.md](data-model.md): typed BSON values, aggregates, tables, transitions and visibility.
- [contracts/README.md](contracts/README.md): DRAFT schemas/examples and versioning policy.
- [quickstart.md](quickstart.md): reproducible contract/local/Atlas/checkpoint validation.
- [traceability.md](traceability.md): requirement-to-design/test/evidence targets.

## Delivery sequence

1. Converge Layer 1 structured-reader and M01 checkpoint-redelivery owner contracts; update shared
   fixtures/registry/ADR without promoting CP-L2-01.
2. Review/register M02 DRAFT schemas and shared M01/M04 protocol fixtures.
3. Implement framework-free typed BSON codec, binding/identity, batch, drift, checkpoint and session
   state with golden vectors and exhaustive failures.
4. Implement application use cases and ports for command intake, Layer 1 reads, raw content,
   persistence, status/outbox, policy, clock and audit.
5. Add M02 SQL metadata/repositories and `l2m02_0001`; verify fresh/repeated upgrade, lineage,
   tenant uniqueness, CAS/fencing and immutable receipts/checkpoints.
6. Add staged immutable content adapter, Layer 1 public reader adapter, JSON messaging/outbox and
   bounded orphan/recovery workers. Local content remains checkpoint-only.
7. Add capability-gated module composition. Keep global bootstrap unmounted until CP-L2-01 approval.
8. Run contract, codec/property, architecture, migration, persistence, crash, security, performance
   and live Atlas exact-scope/revocation tests; record evidence with skips/failures visible.
9. Update contract registry, dependency graph, traceability and CP-L2-01 status only from evidence.

## Test and evidence strategy

- **Contract**: JSON Schema/Pydantic parity; L1 producer/M02 consumer; M02 status/M01 consumer;
  M02 batch reference/M04 protocol consumer; unknown major/field/prohibited payload negatives.
- **Domain**: BSON round-trip and golden hashes; binding/cursor identity; record/batch IDs; drift;
  legal/illegal session/checkpoint transitions.
- **Integration**: PostgreSQL uniqueness/CAS/atomic outbox; content stage/visibility/orphan cleanup;
  reader error mapping; migration ownership and exact head.
- **Recovery**: fault injection before/after stage, within SQL, after commit, publish and ack; 100
  redeliveries; stale fence/cursor; same-ID/different-digest and source-mutation conflict.
- **Security**: tenant matrix; raw/secret/Atlas-URI canaries across SQL metadata, status, broker,
  logs, metrics, audit and errors; exact collection/least-privilege Atlas credential.
- **Performance**: count/byte boundaries, 1,000-record hard case, 24/32 MiB boundaries, 30-second
  batch outcome budget, bounded worker claims and memory evidence.
- **Architecture**: no PyMongo outside infrastructure, no Layer 1/M01/M04 internals, no Layer 3
  port, no cross-module SQL and no global mount.
- **Evidence**: exact commit/branch/tree, environment, migration heads, Atlas scope/fixture hashes,
  commands/results, coverage, warnings/skips/xfails and remaining external acceptance.

## Constitution check — post-design

| Gate | Result | Post-design confirmation |
| --- | --- | --- |
| Module-first ownership | PASS | State/content/contracts/adapters remain M02-owned. |
| Contract-first | PASS | Five reviewed M02 schemas plus two owner-contract convergence gates precede code. |
| Dependency direction | PASS | Domain is framework-free; infrastructure implements reader/content/persistence/messaging ports. |
| Data ownership | PASS | Only M02 writes `m02_*` and its content objects; public reader replaces table sharing. |
| Secure/recoverable | PASS | Current auth, opaque secrets, tenant-first CAS, bounded retries and crash protocol are explicit. |
| Evidence before claims | PASS | Local fixture, live Atlas and CP-L2-01 evidence are separately named; no automatic PASS. |
| Required sequence | PASS | Contract → domain → application/ports → adapters → workers → tests → evidence. |

## Risks and rollback

| Risk | Mitigation / rollback |
| --- | --- |
| Layer 1 reader remains offset/lossy/static-auth | Block live M02 implementation; amend owner contract, never add internal access. |
| M01 omits committed checkpoint on recovery | Block CP-L2-01; keep M02 consumer disabled until shared fixture passes. |
| Mutable collection mistaken for snapshot | Persist observation mode/boundary; fail `SNAPSHOT_UNAVAILABLE` when policy requires more. |
| Cross-store commit leaves orphan content | SQL visibility gate plus deterministic stage and bounded orphan cleanup. |
| Raw content leaks into orchestration/logs | Strict reference-only status, safe DTOs, canary tests and structured redaction. |
| BSON representation changes after persistence | Major version and explicit migration/dual-reader plan; never rewrite checksums silently. |
| Local adapter mistaken for production | Composition forbids it in production profile; evidence labels it LOCAL ONLY. |
| Runtime regression | Disable M02 capability/consumers, let leases expire, preserve committed receipts/content/checkpoints; apply forward corrective migration. |

This plan creates no code, migration or checkpoint PASS. Implementation starts only after reviewed
tasks preserve the blocking convergence order above.
