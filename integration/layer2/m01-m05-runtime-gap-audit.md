# Layer 2 M01-M05 runtime integration audit

Baseline: `ac6c3ee0c967bb0ab82a2a04ea35997186d0916c` (2026-10-29).

Legend: **yes** means the capability is wired in the shared application runtime, **partial**
means an isolated adapter/contract or fixture exists but is not wired end-to-end, and **no**
means the product slice is absent.

| Area | Domain logic | Persistence adapter | Worker task | Runtime registration | Real queue | Bootstrap mount | Management API | UI | E2E evidence |
|---|---|---|---|---|---|---|---|---|---|
| M01 Processing Workflow | yes | partial: SQL schema/CAS primitives exist; composition uses `InMemoryWorkflowStore` | partial | no | descriptor only | no | capabilities only | no | module fixtures only |
| M02 Database/API/MCP ingestion | yes | partial: SQL schema/repositories exist; composition uses in-memory metadata | partial | no | descriptor only | no | capabilities only | no | module fixtures only |
| M03 Document extraction | yes | partial: SQL schema/repositories exist and composition accepts a UoW, but global runtime does not provide it | partial | no | descriptor only | no | capabilities only | no | module fixtures only |
| M04 Cleaning/normalization | yes | partial: SQL schema/repositories exist; composition fixes in-memory metadata | partial | no | descriptor only | no | no | no | module fixtures only |
| M05 Entity resolution | yes | partial: SQL schema/repositories exist; composition fixes in-memory metadata/local index | partial | no | descriptor only | no | no | no | gold fixtures only |
| Layer 1 publication -> M01 | contracts and outbox yes | Layer 1 outbox yes; M01 durable inbox not wired | no shared consumer | no | no | no | handoff is Layer 1 projection only | no process/replay action | contract fixture only |
| Shared migration/runtime | n/a | migrations `l2m01_0001` through `l2m05_0001` exist | n/a | no | worker listens only foundation and Layer 1 | `RuntimeContainer` has no Layer 2 | readiness checks only foundation + Layer 1 heads | n/a | no restart evidence |

## Concrete gaps found

1. `data_platform.bootstrap.RuntimeContainer` builds Foundation and Layer 1 only. Its worker
   listens to `foundation.v1` and `layer1.m03.runs.v1`; the common migration runner knows only
   the Foundation and Layer 1 namespaces.
2. `data_platform.layer2.composition` composes only M01-M03 and always returns
   `business_runtime_mounted=False`. M04 and M05 are absent.
3. M01's SQL tables model inbox, semantic intake, runs, snapshots, steps, controls, deliveries,
   checkpoint references and effect receipts, but no complete SQL `WorkflowStore` implements the
   public persistence port. The management composition therefore cannot survive a restart.
4. M02, M04 and M05 module compositions construct their in-memory repositories internally. This
   prevents the composition root from supplying durable development/runtime adapters.
5. Module worker registration files describe tasks and queues, but the shared Celery application
   does not register or route those tasks. Layer 1 publication outbox is not connected to M01's
   canonical manifest consumer in the shared process.
6. Layer 5 exposes `/layer2/capabilities` only. It has no Layer 2 run, branch, step, output, entity,
   process, retry or cancel facade. The existing `/runs` namespace is Layer 1 validation/discovery.
7. The React application has no distinct Layer 2 navigation or overview/run/entity pages. Existing
   operation pages must not be relabelled as Layer 2 runs.
8. Existing checkpoint documents are correctly still `IN PROGRESS`; module fixtures are not proof
   of a mounted, restart-safe product flow.

## Change sequence

1. Add the missing durable repository/UoW wiring and make all five compositions dependency-injected.
2. Add a local-development Layer 2 composition and canonical `thesis-m01-m05-v1` policy, with
   M06-M08 disabled and M05 auto-link gated off.
3. Register the Layer 1 publication consumer, M01-M05 command/status tasks, queues and recovery
   tasks in the shared Celery runtime.
4. Extend the ordered migration/readiness chain with the isolated Layer 2 migration namespace.
5. Add a Layer 5 Layer 2 facade and explicit `/api/management/v1/layer2/*` routes.
6. Add separate Layer 2 overview, processing-run list/detail and entity result views; add the
   eligible-manifest process/replay action to source detail.
7. Update the one-command development launcher/runbook and add backend, frontend and browser
   integration coverage. Live provider checks remain conditional on credentials and are reported
   as skipped otherwise.

## Implementation status after this integration pass

- M01 is mounted with the SQL workflow store, durable inbox/run/step/checkpoint/control/effect
  state, and a transactional SQL command outbox. Layer 1 canonical publication events reach M01.
- M02 is mounted with SQL metadata, local immutable development content, a registered Celery task,
  bounded page ingestion, and `ProcessingStepStatusV1` feedback to M01.
- M03-M05 compositions and SQL adapters are mounted. Their stable `process_step` task names and
  module-owned queues are registered and dispatched by the shared Celery application. Each
  executor now seals its owner output, emits terminal `ProcessingStepStatusV1`, and asks M01 to
  continue eligible successors; management therefore reports M03, M04, and M05 as `AVAILABLE`.
- Historical MongoDB publications without explicit `_id` BSON metadata receive a read-only
  compatibility projection while new manifests persist `id_bson_type`. Replay renews operational
  deadlines and effect identities only for unfinished work, preserving successful receipts.
- Live local evidence: replay run `01a18f17-a4a3-7b72-9e11-0667387982fb` completed 11 MongoDB
  assets with 33 successful M02-M05 steps, 11 raw batches, 11 normalization batches, and 11 entity
  resolution batches; it remained `SUCCEEDED` after a full API/worker restart.
- The Layer 2 Management API and React routes are present and read durable M01 projections. M05
  artifact projections never synthesize a decision or a fake M08 review action.
- The management read model now relates each published asset to its ordered M02/M03-M05 steps and
  immutable artifacts, groups replay attempts without deleting history, and consumes M04/M05 data
  only through public readers. The UI presents safe tables/drawers instead of raw JSON and calls a
  row an entity only when a canonical M05 snapshot actually exists.
- The ordered migration chain includes the Layer 2 namespace and head `l2r_0001`.
- CP-L2-01, CP-L2-02, and CP-L2-03 remain **IN PROGRESS** until their formal checkpoint evidence
  packages are reviewed; this runtime verification does not silently promote governance state.

