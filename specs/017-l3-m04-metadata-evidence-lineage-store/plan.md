# Implementation Plan: L3-M04 — Metadata, Evidence & Lineage Store

**Branch**: `017-l3-m04-metadata-evidence-lineage-store` | **Date**: 2026-11-20 |
**Spec**: [spec.md](spec.md) | **Checkpoints**: L3-CP02 and L3-CP06

## Summary

Create one module-first `layer3.metadata_lineage` package backed by the owned PostgreSQL schema
`layer3_catalog`. It consumes the real M08 published-manifest projection, normalizes event, polling
and manual resync into one idempotent intake, issues exact routes to M01–M03, persists fenced
page/entry progress, verifies store effects, completes immutable receipts and advances an independent
L3 current head with monotonic compare-and-swap.

Catalog, source references, evidence and lineage are tenant-bound metadata/pointers only. M04 never
copies raw Mongo/PDF/sealed artifacts, opens M07 vector payloads or writes M01–M03 business state.
Cross-store completion is a verified saga/reconciliation workflow, not a distributed transaction.
L4 receives bounded read-only head/lineage ports; L5 receives status and audited resync only.

CP02 establishes registry/checkpoint/receipt/head authority and unblocks existing M01–M03 skeletons;
CP06 closes provider source references, full lineage, L5, rebuild and E2E/benchmark evidence.

## Constitution check

- [x] **One owner**: registry, jobs, checkpoints, receipts, heads, catalog pointers,
  source/evidence/lineage and M04 outbox belong to L3-M04; materialization stays composition.
- [x] **Contract first**: strict DRAFT V1 schemas precede implementation; M08/L2 deltas receive
  producer-consumer tests.
- [x] **Framework-free domain**: identities, transitions, fencing, completeness, CAS, membership and
  lineage use standard-library values; Pydantic/SQLAlchemy/Celery stay outside domain.
- [x] **Public boundaries**: consume only `public.vN` contracts; no private ORM/repository import,
  direct cross-schema query or cross-module write.
- [x] **Owned persistence**: `layer3_catalog`, `alembic_version_l3_m04`, roles and migrations are independent.
- [x] **Safe operation**: trusted tenant/purpose, reference-only secrets/messages, bounded pages/retries/
  pools, fenced leases and audited privileged effects.
- [x] **Evidence before claims**: fake/local lanes prove logic only; CP02/06 stay BLOCKED until exact
  entry gates, real migrations/stores, immutable commit and reports pass.

### Post-design re-evaluation

PASS. No constitutional exception is required. Gaps are closed with producer-owned versioned contracts,
never private access. PostgreSQL owns the durable saga while Neo4j remains independently committed and
verified. `SKIP LOCKED` is confined to queue-like job claims; current correctness uses conditional CAS.
Missing upstream facts fail closed or remain explicit `PARTIAL/MISSING`.

## Technical context

**Language/runtime**: Python 3.12.11; Pydantic 2.13.5; SQLAlchemy 2.0.52; Alembic 1.19.2;
psycopg 3.3.5; Celery 5.6.3 + Redis 6.4.0; pytest 9.1.1, ruff 0.16.6, mypy 2.3.1.
No new dependency.

**Storage/migration namespace**: PostgreSQL `layer3_catalog`; version table
`layer3_catalog.alembic_version_l3_m04`; `migrations/layer3/catalog/`; separate migrator/writer/
reader roles; logical table names use `m04_` prefix.

**External systems**:

- L2-M08 `PublishedManifestReaderV2` plus bounded published-manifest cursor contract.
- L2-M04/M05/M06 safe evidence/source projections; M07 protected payload remains M02-only.
- L3-M01/M02/M03 write verification and visibility ports.
- PostgreSQL/Supabase for M04; Neo4j only through M03 public contracts.
- Layer 4 head/lineage reads; Layer 5 status/resync gateway.

**Performance/operation budgets**:

- pages default 100, maximum 500; bounded job claim batch, memory, result and connection pool;
- one current fence per job; contract maximum 10 attempts;
- 21,170 Mongo references target ≤15 minutes and 1,390 file references ≤10 minutes after readers
  are ready, with queue/network/L2/catalog/graph/verification reported separately;
- 100% required entries verified; replay/resync duplicates zero;
- lineage default limit 100, maximum 500, maximum 12 edges per traversal request.

**Compatibility strategy**:

- Add optional `completeness`, `quality_report_id`, `lineage_root`, `workflow_snapshot_id`,
  `input_root`, `policy_root` to `PublishedManifestV2`; current producer always supplies them and M04
  fails closed when completion-critical fields are absent.
- Add `PublishedManifestCursorReaderV1` for deterministic V2/head scans without broadening exact read.
- Canonical lifecycle events are `layer2.artifact-manifest.{published,superseded,revoked}.v1`.
  Normalize legacy `layer2.m08.manifest.published.v1` in one measured/deprecated relay adapter.
- Widen L2 M04/M05/M06 allowlists only for safe `L3-M04` metadata/evidence. M07 authorization stays M02-only.
- M04 V1 rejects unknown fields/majors. Identity/root/authorization/completion semantic changes require V2.

## Key technical decisions

1. Manifest key is `(org,scope,manifest_id,version,checksum)` with a second uniqueness guard on
   `(org,scope,version)` to detect alternate checksum.
2. All triggers carry exact references; M04 reads and persists M08 V2 truth before dispatch.
3. Each M04 transition/checkpoint/outbox effect is one PostgreSQL transaction. External store commits
   happen separately and are reconciled by exact public results.
4. Claim jobs using `FOR UPDATE SKIP LOCKED`; acquisition/renewal increments revision and fence.
   Every progress mutation predicates on current revision+fence.
5. Route/page keys bind manifest/group/artifact/version/checksum/cursor/page. Existing effects are
   verified before replay; checksum conflict never upserts over truth.
6. Receipt completion requires every required non-omitted entry `INDEXED` with verified store/reference/
   evidence roots. M08 business `PARTIAL` remains distinct.
7. Apply deterministic visibility commands to stores, verify projection tokens, then CAS M04 head only
   for a greater version and completed receipt. Lag returns `NOT_READY`.
8. M04 stores scope/manifest pointer membership; owners apply store-local visibility. Shared identity is never deleted.
9. Store normalized exact catalog/source/evidence nodes and typed lineage edges with forward/reverse indexes.
10. Drive/Mongo provider metadata uses explicit `PRESENT | NOT_PROVIDED | NOT_APPLICABLE` availability.
11. M02 returns catalog/reference roots; M04 never receives M07 masked text/vector/vocabulary payload.
12. Rebuild reuses cursor/intake/materialization in a guarded disposable target; retention gap fails honestly.

## Concrete structure

```text
src/data_platform/layer3/metadata_lineage/
├── __init__.py
├── README.md
├── composition.py
├── domain/{errors.py,manifests.py,jobs.py,checkpoints.py,receipts.py,membership.py,references.py,lineage.py}
├── application/commands/{register_manifest.py,claim_job.py,record_page.py,finalize_receipt.py}
├── application/commands/{advance_head.py,apply_lifecycle.py,resync_manifest.py,rebuild.py}
├── application/queries/{resolve_head.py,read_lineage.py,read_status.py}
├── ports/{persistence.py,manifest_reader.py,store_writers.py,source_evidence.py,audit.py}
├── public/v1/{common.py,intake.py,receipt.py,head.py,reference_validation.py,lineage.py,status.py,resync.py}
├── infrastructure/db/{models.py,repositories.py,runtime.py,cursors.py}
├── infrastructure/adapters/{m08_manifest.py,m01_curated.py,m02_vector.py,m03_graph.py}
├── infrastructure/adapters/{m04_normalized.py,m05_entities.py,m06_semantics.py,source_references.py}
├── infrastructure/messaging/{relay.py,outbox.py}
├── infrastructure/audit.py
└── workers/{registration.py,tasks.py}

migrations/layer3/catalog/{env.py,script.py.mako,versions/}
alembic-layer3-catalog.ini
tests/layer3/{architecture,contract,unit,integration,security,performance}/metadata_lineage/
tests/layer3/e2e/checkpoints/{test_cp02_metadata_lineage.py,test_cp06_lineage_rebuild.py}
specs/017-l3-m04-metadata-evidence-lineage-store/
integration/layer3/evidence/{CP02,CP06}/
```

Top-level changes are additive in Layer 3 composition/materialization/workers, foundation settings/
health, L5 gateway, architecture checks, contract registry and checkpoint status. L2 changes remain
inside their owning public/application/composition/tests.

## Design artifacts

- [research.md](research.md): resolved decisions and rejected alternatives.
- [data-model.md](data-model.md): owned tables, keys, relationships, transitions and retention.
- [contracts/](contracts/): strict DRAFT V1 schemas/examples.
- [quickstart.md](quickstart.md): reproducible CP01/02/06 validation.
- [traceability.md](traceability.md): requirements → code/tests/evidence with initial status.

## Delivery sequence

1. M08 additive projection/cursor/event compatibility and producer-consumer tests.
2. M04/M05/M06 safe metadata deltas and Drive/Mongo source examples.
3. M04 V1 DTOs/schemas/examples and DRAFT registry entries.
4. Framework-free identities/states/roots/fencing/receipt/CAS/membership/lineage.
5. Application commands/queries/ports and deterministic crash/race fakes.
6. `layer3_catalog` models, forward migration, roles/grants, repositories and signed cursors.
7. M08/M01/M02/M03/L2 adapters and canonical event relay.
8. Composition, real authority injection, bounded workers and health.
9. CP02 contract/unit/architecture/migration/security/crash/race gates and evidence.
10. Store verification/current visibility/L4 lineage/head/L5 status-resync.
11. CP06 provider-source E2E, partial Neo4j success, rebuild, performance and leak scans.
12. Update as-built docs/checkpoints only after immutable evidence; retire event alias after zero use.

## Risks and rollback

- **M08 drift**: deploy producer additions first; disable intake on missing required facts, never infer.
- **Event alias duplication**: dedupe independent of event name; reconciliation remains authoritative.
- **Unknown store commit**: read back exact result; never compensate by deleting owner data.
- **Stale worker**: revision+fence rejects update; leases expire safely after worker rollback.
- **Visibility partial failure**: keep prior current, retry exact commands; never lower head.
- **Provider gap**: record explicit absence; block only contract-required links.
- **Migration failure**: stay `NOT_MIGRATED/NOT_CONFIGURED`; no destructive downgrade/reset.
- **Performance miss**: keep correctness and report CP06 failure; never weaken tenant/checksum/lineage.
- **Module rollback**: disable M04 independently; M08 continues publish; retain M04 rows/outbox for audit/replay.
