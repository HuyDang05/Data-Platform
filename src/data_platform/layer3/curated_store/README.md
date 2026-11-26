# L3-M01 Curated Data Store

> **Current state (2026-11-26).** Implemented and composed with the L3-M04 catalog by `layer3/runtime.py`; materializes M04/M05/M06 groups
> of published M08 manifests and serves Layer 4 reads in real development runs. Migration head `l3m01_0004`
> (`l3m01_0002`-`0004` add lookup indexes and keys).
> The sections below are the module's design and as-built notes; dated statements about readiness
> describe the day they were written. Formal checkpoint status stays as recorded in
> `docs/integration/`. Whole-system view: `docs/architecture/system-overview.md`.

M01 exposes only the DRAFT Python ports `CuratedWritePortV1`, `CuratedReadPortV1` and
`CuratedVisibilityPortV1`, plus the idempotent `layer3.materialization.v1` worker. It has no business
HTTP endpoint.

The module owns the independent PostgreSQL schema `layer3_curated` and Alembic version table
`layer3_curated.alembic_version_l3_m01`. The capability is off by default. When off, composition reports
`NOT_CONFIGURED`; when the L3-M04 validation/head dependency is absent it reports
`WAITING_FOR_L3_M04`. Neither state changes Layer 2 publication success.

M01 consumes only versioned public M04/M05/M06/M08/L3-M04 contracts. It must never use the legacy
raw Layer 3 artifact/publication ports, raw/object-store sinks, private Layer 2 repositories,
cross-schema SQL joins, or graph/vector state. L3-M04 retains reference, lineage, receipt and
current-head ownership.

## As-built boundaries

- `WriteCuratedPage` validates a reference receipt, canonicalizes a page root, enforces immutable
  artifact/page identity, bulk-writes objects and memberships and returns replay-safe counts.
- `ApplyVisibility` applies completed-receipt commands with projection-version CAS and retains
  historical memberships. The real completed receipt/head authority must be supplied by L3-M04.
- `SqlCuratedProjectionReader` provides bounded current or pinned reads through signed cursors.
  Authorization is evaluated before this adapter by trusted tenant, role, purpose, scope and
  classification context.
- M01 writes no vector/graph/catalog data and never joins another module's schema.

## Migration and roles

Use the independent configuration `migrations/alembic-layer3-curated.ini`. The chain head is `l3m01_0004`; `l3m01_0001` creates the
`layer3_curated` schema, constraints, indexes, safe projections and module roles. Only the migration
role owns DDL, the writer receives bounded DML, and Layer 4 receives safe read projection access.
Never point migration or grant tests at a shared Supabase project; use an isolated PostgreSQL
database and run the fresh upgrade, repeated upgrade and role matrix before promotion.

## Operations and rollback

The capability is disabled unless `DATA_PLATFORM_ENABLE_LAYER3_CURATED_RUNTIME` is set and an L3-M04 adapter
is provided. Health reports the capability status. The worker queue is
`layer3.materialization.v1`; page retries are safe because page identity, checksum and canonical root
must match. For an incident, stop that queue, leave existing rows intact, correct forward with a new
migration/manifest version and resume from L3-M04's last durable page receipt. Destructive downgrade
or deletion of historical memberships is not supported.

Checkpoint status is tracked in `docs/integration/layer3/checkpoints.md`. Current
limitations are: no isolated PostgreSQL evidence, no L3-M04 runtime, no Layer 4 consumer, no full
Quang Huy volume run, and full-repo coverage below 85%. Therefore M01 remains DRAFT and L3-CP03 is
BLOCKED even though all 52 local L3 tests pass.
