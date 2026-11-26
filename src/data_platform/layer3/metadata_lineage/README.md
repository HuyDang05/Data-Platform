# L3-M04 Metadata, Evidence & Lineage Store

> **Current state (2026-11-26).** Coordinator, routing, receipts, heads and resync run in development with the Celery queues `layer3.m04.v1`
> and `layer3.m0{1,2,3}.routes.v1` plus a periodic sync (beat); two real manifests were completed. Migration head
> `l3m04_0002`. Publish lag figures are not computed yet. Layer 5 shows status, resync, catalog and lineage.
> The sections below are the module's design and as-built notes; dated statements about readiness
> describe the day they were written. Formal checkpoint status stays as recorded in
> `docs/integration/`. Whole-system view: `docs/architecture/system-overview.md`.

M04 is the Layer 3 catalog authority. It registers exact published M08 manifests, coordinates the
existing M01/M02/M03 materializers, verifies their durable effects, records receipts and lineage,
and advances completed heads. It is not a fifth materializer and does not own business payloads.

## Ownership and boundaries

- M08 is the source of published-manifest truth. Intake always performs an exact
  `(organization, manifest, version, checksum)` read; events are hints, not authority.
- M01, M02 and M03 own curated, vector and graph storage. M04 calls only their public ports and
  records verification results after readback.
- L2-M04/M05/M06 expose safe source/evidence metadata. L2-M07 exposes verification metadata only;
  masked payload, vectors and source text never enter M04.
- Layer 4 receives only `HeadRead*V1` and `LineageRead*V1` through the read-only boundary in
  `data_platform.layer4.metadata_lineage`.
- Layer 5 receives safe status and authorized idempotent resync only. It cannot browse catalog
  tables, evidence payloads or owner-store internals.

The reviewed public contracts live under `public/v1`. Unknown fields and unknown major versions
fail closed. Lineage cursors are signed and bound to tenant and cursor kind.

## Capability states

| State | Meaning |
| --- | --- |
| `NOT_CONFIGURED` | Catalog database URL/runtime is disabled. |
| `NOT_MIGRATED` | Database is reachable but the owned `layer3_catalog` schema is absent. |
| `WAITING_FOR_DEPENDENCY` | Catalog is ready but a required public reader, authorizer or signing key is absent. |
| `DEGRADED` | A configured dependency is unavailable; no success is fabricated. |
| `AVAILABLE` | Schema and required dependencies are available for bounded work. |

M08 publication remains independent when M04 is disabled or degraded. Health reports only
allowlisted capability, lag and store-state metadata.

## Runtime and operations

The catalog uses the independent `migrations/alembic-layer3-catalog.ini` namespace with head
`l3m04_0002`. Workers use the `layer3.m04.v1` queue and acknowledge after the catalog transaction
commits. Registration, reconciliation, coordination, lifecycle, outbox and resync tasks have
bounded retries/deadlines. Claims use `FOR UPDATE SKIP LOCKED`; leases carry monotonic revision and
fence values. Page checkpoints advance only after an exact store readback verifies count and root.

Safe operator routes are:

- `GET /api/management/v1/layer3/status`
- `POST /api/management/v1/layer3/resync`

Both require tenant, principal, role and correlation headers. Resync additionally requires an
`Idempotency-Key`; duplicate keys within a tenant resolve to the same request.

## Recovery

1. Re-read the exact M08 manifest and compare checksum before any write.
2. Claim or reclaim a retryable job with a new fence.
3. For every route/page, read back the owner-store effect before replay. An already verified exact
   effect advances the checkpoint without duplicating the write.
4. A conflicting count, root, version or checksum is an integrity failure and cannot advance a
   receipt or head.
5. Finalize a `COMPLETED` or valid `PARTIAL` receipt only after every required published entry and
   required lineage link is verified.
6. Apply owner visibility, verify it, then compare-and-set the M04 head. Older or stale writers
   cannot replace a newer head.

Unknown store commits are recovered through readback, not blind retry. Revocation removes current
eligibility while preserving history and audit metadata.

## Retention and rebuild

Rebuild is permitted only from retained public M08/L2 truth. `REBUILD_TEST` verifies equality
without promoting a new head. If a required manifest, source reference, evidence pointer or owner
artifact has expired, M04 returns `L3-M04-REBUILD-NOT-POSSIBLE`; it never invents lineage or marks a
partial reconstruction complete.

Checkpoints (`docs/integration/layer3/checkpoints.md`) are marked passed only after the
real PostgreSQL/store scenarios pass. Unit or static-schema tests are not checkpoint evidence.
