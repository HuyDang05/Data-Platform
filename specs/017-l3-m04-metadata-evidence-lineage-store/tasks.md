---
description: "Dependency-ordered implementation tasks for L3-M04 Metadata, Evidence & Lineage Store"
---

# Tasks: L3-M04 — Metadata, Evidence & Lineage Store

**Input**: `spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/`, `quickstart.md`, and `traceability.md`.
**Baseline**: `main` at `46515535f97e282c22305f8c515850cb2c900a04`.
**Rule**: Follow architecture dependencies; never promote DRAFT contracts or BLOCKED checkpoints from file presence alone.

## Format

`- [ ] T001 [P?] [C|D|A|I|S|T|E] Action with exact file path`

## Phase 1 — Contract checkpoint

- [X] T001 [C] Add M08 completeness, quality report, lineage root, root run and generation fields to `PublishedManifestV2` and its projection in `src/data_platform/layer2/quality_review/public/v2/manifests.py` and `src/data_platform/layer2/quality_review/application/queries/read_layer3_manifest.py`
- [X] T002 [C] Add tenant-bound deterministic published-manifest/head cursor request, page and reader protocols in `src/data_platform/layer2/quality_review/public/v2/manifests.py`
- [X] T003 [C] Normalize the legacy published event to the canonical `layer2.artifact-manifest.*.v1` family while retaining a deprecated input alias in `src/data_platform/layer2/quality_review/public/v1/events.py` and `src/data_platform/layer2/quality_review/application/thesis_quality.py`
- [X] T004 [T] Lock M08 additive fields, exact reads, bounded cursor restart and event alias compatibility in `tests/layer2/contract/quality_review/test_l3_manifest_reader.py`
- [X] T005 [P] [C] Add safe M04 source/evidence metadata to owner contracts in `src/data_platform/layer2/cleaning_normalization/public/v2/evidence.py`, `src/data_platform/layer2/entity_resolution/public/v2/reader.py`, and `src/data_platform/layer2/semantic_enrichment/public/v1/reader.py`
- [X] T006 [P] [C] Add M02 verification, catalog and reference roots without exposing M07 masked payload in `src/data_platform/layer2/chunking_embedding/public/v2/reader.py`
- [X] T007 [T] Add producer-consumer cases for Drive/Mongo availability, missing owner metadata, tenant/root mismatch and M07 payload denial in `tests/layer2/contract/metadata_lineage/test_source_evidence_readers.py`
- [X] T008 [P] [C] Implement strict identities, checksums, availability enums and trusted request context DTOs in `src/data_platform/layer3/metadata_lineage/public/v1/common.py`
- [X] T009 [P] [C] Implement manifest intake DTOs matching the design schema in `src/data_platform/layer3/metadata_lineage/public/v1/intake.py`
- [X] T010 [P] [C] Implement reference-validation and receipt DTOs matching the design schemas in `src/data_platform/layer3/metadata_lineage/public/v1/reference_validation.py` and `src/data_platform/layer3/metadata_lineage/public/v1/receipt.py`
- [X] T011 [P] [C] Implement completed-head eligibility DTOs in `src/data_platform/layer3/metadata_lineage/public/v1/head.py`
- [X] T012 [P] [C] Implement bounded current/pinned lineage DTOs in `src/data_platform/layer3/metadata_lineage/public/v1/lineage.py`
- [X] T013 [P] [C] Implement safe status and authorized idempotent resync DTOs in `src/data_platform/layer3/metadata_lineage/public/v1/status.py` and `src/data_platform/layer3/metadata_lineage/public/v1/resync.py`
- [X] T014 [T] Validate Pydantic/JSON Schema/example parity, unknown-major rejection and additional-field rejection in `tests/layer3/contract/metadata_lineage/test_v1_schema_parity.py`
- [X] T015 [C] Register all M08→M04 and M04 V1 boundaries as DRAFT with owners and compatibility policy in `integration/layer3/contract-registry.md`

**Checkpoint C1**: T001–T015 are reviewed and machine-verifiable before T016 starts; DRAFT is not described as published.

## Phase 2 — Framework-free domain

- [X] T016 [D] Define integrity, lifecycle, authorization, stale-fence, missing-lineage and rebuild-retention errors with safe codes in `src/data_platform/layer3/metadata_lineage/domain/errors.py`
- [X] T017 [D] Implement canonical manifest/group/entry/omission identities, exact roots and duplicate/conflict rules in `src/data_platform/layer3/metadata_lineage/domain/manifests.py`
- [X] T018 [P] [D] Implement job and entry states, legal transitions, retry classification and deterministic job/route/page keys in `src/data_platform/layer3/metadata_lineage/domain/jobs.py`
- [X] T019 [P] [D] Implement lease acquisition/renewal, monotonic revision/fence and verified page-checkpoint invariants in `src/data_platform/layer3/metadata_lineage/domain/checkpoints.py`
- [X] T020 [P] [D] Implement provider source references and `PRESENT | NOT_PROVIDED | NOT_APPLICABLE` rules in `src/data_platform/layer3/metadata_lineage/domain/references.py`
- [X] T021 [P] [D] Implement typed evidence pointers, forward/reverse lineage edges, required-link break rules and bounded traversal types in `src/data_platform/layer3/metadata_lineage/domain/lineage.py`
- [X] T022 [D] Implement receipt roots/counts, store summaries and completed-only eligibility that permits valid M08 `PARTIAL` in `src/data_platform/layer3/metadata_lineage/domain/receipts.py`
- [X] T023 [D] Implement monotonic head CAS, pinned snapshot token and scope-local membership/history/revocation invariants in `src/data_platform/layer3/metadata_lineage/domain/membership.py`
- [X] T024 [P] [D] Implement safe capability, lag and audit/metric value objects without business payloads in `src/data_platform/layer3/metadata_lineage/domain/operations.py`
- [X] T025 [D] Export only framework-free M04 domain symbols in `src/data_platform/layer3/metadata_lineage/domain/__init__.py`

**Checkpoint D1**: replay, conflict, fencing, completion, head, membership and lineage rules are framework-free.

## Phase 3 — Application and ports

- [X] T026 [A] Define transaction, registry, job, checkpoint, receipt, head, catalog, lineage, inbox/outbox, cursor and resync repository ports in `src/data_platform/layer3/metadata_lineage/ports/persistence.py`
- [X] T027 [P] [A] Define exact M08 manifest/head cursor reader ports and lifecycle normalization boundary in `src/data_platform/layer3/metadata_lineage/ports/manifest_reader.py`
- [X] T028 [P] [A] Define M01/M02/M03 page-write, readback verification and visibility ports in `src/data_platform/layer3/metadata_lineage/ports/store_writers.py`
- [X] T029 [P] [A] Define M04/M05/M06/M07 source/evidence reader and validation ports in `src/data_platform/layer3/metadata_lineage/ports/source_evidence.py`
- [X] T030 [P] [A] Define trusted authorization, clock, signed cursor, audit and metrics ports in `src/data_platform/layer3/metadata_lineage/ports/audit.py`
- [X] T031 [A] Implement one event/reconciliation/resync registration path with persisted M08 truth, dedupe and checksum conflict handling in `src/data_platform/layer3/metadata_lineage/application/commands/register_manifest.py`
- [X] T032 [A] Implement bounded deterministic claim intent, lease renewal and fencing decisions against ports in `src/data_platform/layer3/metadata_lineage/application/commands/claim_job.py`
- [X] T033 [A] Implement exact page routing, prior-effect verification and atomic verified checkpoint recording in `src/data_platform/layer3/metadata_lineage/application/commands/record_page.py`
- [X] T034 [A] Implement source/evidence/lineage validation and completed-only receipt finalization in `src/data_platform/layer3/metadata_lineage/application/commands/finalize_receipt.py`
- [X] T035 [A] Implement deterministic owner visibility commands followed by verified monotonic head advancement in `src/data_platform/layer3/metadata_lineage/application/commands/advance_head.py`
- [X] T036 [P] [A] Implement supersede/revoke handling that removes eligibility but preserves history in `src/data_platform/layer3/metadata_lineage/application/commands/apply_lifecycle.py`
- [X] T037 [A] Implement authorized verify/repair/rebuild requests with retention preflight in `src/data_platform/layer3/metadata_lineage/application/commands/resync_manifest.py` and `src/data_platform/layer3/metadata_lineage/application/commands/rebuild.py`
- [X] T038 [A] Implement tenant/purpose-bound head, lineage and safe status queries in `src/data_platform/layer3/metadata_lineage/application/queries/resolve_head.py`, `src/data_platform/layer3/metadata_lineage/application/queries/read_lineage.py`, and `src/data_platform/layer3/metadata_lineage/application/queries/read_status.py`

**Checkpoint A1**: use cases depend only on public DTOs, domain objects and ports; all triggers converge on T031.

## Phase 4 — Infrastructure and adapters

- [X] T039 [I] Define all `layer3_catalog` mappings, uniqueness guards and tenant-safe indexes in `src/data_platform/layer3/metadata_lineage/infrastructure/db/models.py`
- [X] T040 [I] Add the owned Alembic environment and initial forward migration in `migrations/layer3/catalog/env.py`, `migrations/layer3/catalog/script.py.mako`, `migrations/layer3/catalog/versions/l3m04_0001_catalog_core.py`, and `alembic-layer3-catalog.ini`
- [X] T041 [I] Implement bounded pool/runtime capability states in `src/data_platform/layer3/metadata_lineage/infrastructure/db/runtime.py`
- [X] T042 [I] Implement transactional repositories, CAS predicates and `FOR UPDATE SKIP LOCKED` claims in `src/data_platform/layer3/metadata_lineage/infrastructure/db/repositories.py`
- [X] T043 [P] [I] Implement signed tenant-bound deterministic reconciliation and lineage cursors in `src/data_platform/layer3/metadata_lineage/infrastructure/db/cursors.py`
- [X] T044 [I] Adapt the M08 V2 exact reader and cursor without private repository access in `src/data_platform/layer3/metadata_lineage/infrastructure/adapters/m08_manifest.py`
- [X] T045 [P] [I] Adapt M01 public write/readback/visibility and verify counts/roots/checksums in `src/data_platform/layer3/metadata_lineage/infrastructure/adapters/m01_curated.py`
- [X] T046 [P] [I] Adapt M02 public write/readback/visibility and verify chunk/vector/catalog/reference roots in `src/data_platform/layer3/metadata_lineage/infrastructure/adapters/m02_vector.py`
- [X] T047 [P] [I] Adapt M03 public write/readback/visibility and verify Neo4j roots after unknown commits in `src/data_platform/layer3/metadata_lineage/infrastructure/adapters/m03_graph.py`
- [X] T048 [P] [I] Adapt public source/evidence readers while denying M07 payload access in `src/data_platform/layer3/metadata_lineage/infrastructure/adapters/m04_normalized.py`, `src/data_platform/layer3/metadata_lineage/infrastructure/adapters/m05_entities.py`, `src/data_platform/layer3/metadata_lineage/infrastructure/adapters/m06_semantics.py`, and `src/data_platform/layer3/metadata_lineage/infrastructure/adapters/source_references.py`
- [X] T049 [I] Implement event alias normalization, reference-only inbox dedupe and canonical outbox publication in `src/data_platform/layer3/metadata_lineage/infrastructure/messaging/relay.py` and `src/data_platform/layer3/metadata_lineage/infrastructure/messaging/outbox.py`
- [X] T050 [P] [I] Implement redacted audit and component latency/count/retry/lag metrics in `src/data_platform/layer3/metadata_lineage/infrastructure/audit.py`
- [X] T051 [I] Wire M04 as real authority behind existing owner adapters in `src/data_platform/layer3/curated_store/infrastructure/adapters/m04_metadata.py`, `src/data_platform/layer3/vector_index/infrastructure/adapters/m04_metadata.py`, and `src/data_platform/layer3/knowledge_graph/infrastructure/adapters/m04_metadata.py`
- [X] T052 [I] Extend architecture rules to allow exactly four Layer 3 modules and forbid M04 private imports in `scripts/check_architecture.py`

**Checkpoint I1**: fresh migration, role isolation, exact readback and transactional recovery exist before checkpoint evidence.

## Phase 5 — Public surfaces, composition and workers

- [X] T053 [S] Export the reviewed M04 V1 public surface in `src/data_platform/layer3/metadata_lineage/public/v1/__init__.py` and `src/data_platform/layer3/metadata_lineage/__init__.py`
- [X] T054 [S] Compose repositories, adapters, authorization, audit, commands and queries with truthful capability states in `src/data_platform/layer3/metadata_lineage/composition.py`
- [X] T055 [S] Add bounded registration, reconciliation, materialization, lifecycle, outbox and resync tasks with ack-after-durable-state in `src/data_platform/layer3/metadata_lineage/workers/tasks.py` and `src/data_platform/layer3/metadata_lineage/workers/registration.py`
- [X] T056 [S] Connect M04 authority and worker routing without creating a fifth materializer in `src/data_platform/layer3/composition.py`, `src/data_platform/layer3/materialization.py`, and `src/data_platform/layer3/workers/tasks.py`
- [X] T057 [P] [S] Expose M04 capability/lag/store health in `src/data_platform/foundation/contracts/health.py`, `src/data_platform/foundation/infrastructure/health/probes.py`, and `src/data_platform/foundation/application/use_cases/get_health.py`
- [X] T058 [S] Add the L4 read-only completed-head and bounded lineage boundary in `src/data_platform/layer4/metadata_lineage.py`
- [X] T059 [S] Add L5 safe status and authorized idempotent resync endpoints in `src/data_platform/layer5/management_gateway/contracts.py`, `src/data_platform/layer5/management_gateway/application.py`, and `src/data_platform/layer5/management_gateway/api.py`

**Checkpoint S1**: M08 never waits for M04; L4 is read-only and L5 is limited to status/resync.

## Phase 6 — Mandatory tests and verification

- [X] T060 [P] [T] Test identities, roots, replay/conflict, group routing and omission exclusion in `tests/layer3/unit/metadata_lineage/test_manifest_invariants.py`
- [X] T061 [P] [T] Test job transitions, retry bounds, page-7 resume and stale fence rejection in `tests/layer3/unit/metadata_lineage/test_job_checkpoint_recovery.py`
- [X] T062 [P] [T] Test valid `PARTIAL` completion with 332 fixture omissions and missing required links in `tests/layer3/unit/metadata_lineage/test_receipt_completion.py`
- [X] T063 [P] [T] Test monotonic v2-before-v1 CAS, pinned snapshots, scope tombstones, shared membership and revoke history in `tests/layer3/unit/metadata_lineage/test_head_membership.py`
- [X] T064 [P] [T] Test Drive/Mongo availability, typed evidence edges, required breaks and bounded traversal in `tests/layer3/unit/metadata_lineage/test_source_lineage.py`
- [X] T065 [T] Test trigger convergence, event-resync race, authorization and crash recovery with fakes in `tests/layer3/unit/metadata_lineage/test_application_flows.py`
- [ ] T066 [T] Test migration, constraints/indexes/grants, repositories, cursors and concurrent claims on disposable PostgreSQL in `tests/layer3/integration/metadata_lineage/test_catalog_persistence.py`
- [X] T067 [T] Test M01/M02/M03 commit-before-checkpoint recovery, visibility and zero duplicate effects in `tests/layer3/integration/metadata_lineage/test_store_reconciliation.py`
- [X] T068 [P] [T] Test worker ack/retry bounds, cursor atomicity, outbox dedupe and truthful health in `tests/layer3/integration/metadata_lineage/test_workers_and_health.py`
- [X] T069 [P] [T] Test tenant/purpose isolation, cursor tampering, role denial and raw/secret/PII/internal-ID leakage in `tests/layer3/security/metadata_lineage/test_boundary_security.py`
- [X] T070 [P] [T] Test framework-free domain, public-only imports, exactly four modules and L4/L5 boundaries in `tests/layer3/architecture/metadata_lineage/test_module_boundaries.py`
- [ ] T071 [T] Prove CP02 duplicate/conflict, lost event, race, page-7 crash, stale fence, PARTIAL completion, head, revoke and M08 independence in `tests/layer3/e2e/checkpoints/test_cp02_metadata_lineage.py`
- [ ] T072 [T] Prove CP06 Mongo/Drive lineage, Neo4j partial commit recovery, replay audit, rebuild equality and retention failure in `tests/layer3/e2e/checkpoints/test_cp06_lineage_rebuild.py`
- [ ] T073 [T] Measure fixed 21,170 Mongo and 1,390 file manifests with component timing and bounded resources in `tests/layer3/performance/metadata_lineage/test_cp06_budgets.py`

**Checkpoint T1**: skipped/xfail/fake-only lanes cannot satisfy CP02 or CP06.

## Phase 7 — Evidence and documentation

- [X] T074 [E] Document ownership, contracts, capability states, operations, recovery and retention in `src/data_platform/layer3/metadata_lineage/README.md`
- [ ] T075 [E] Record redacted CP02 commit, environment, commands, migrations/roles, contracts, race/recovery and roots in `integration/layer3/evidence/CP02/README.md`
- [ ] T076 [P] [E] Record redacted CP06 source-lineage, reconciliation, L4/L5, security, rebuild and performance evidence in `integration/layer3/evidence/CP06/README.md`
- [ ] T077 [E] Update CP02/CP06 status only from immutable passing evidence in `integration/layer3/checkpoints.md`
- [ ] T078 [E] Promote only verified contracts and retain event-alias retirement criteria in `integration/layer3/contract-registry.md`
- [ ] T079 [E] Reconcile every FR/AC/NFR row with exact code, test and evidence links in `specs/017-l3-m04-metadata-evidence-lineage-store/traceability.md`

## Dependencies and parallel work

- T001–T003 precede T004; T005–T006 precede T007; T008–T013 precede T014; T004/T007/T014/T015 close C1.
- T016–T025 require C1. `[P]` domain tasks touch independent files; T022 consumes T017/T020/T021 and T023 consumes T017/T022.
- T026–T030 require D1 and may run in parallel. T033 requires T031/T032, T034 requires T033, and T035 requires T034.
- T039–T043 require persistence ports; T044–T050 require matching public contracts/ports. T042 requires T039–T041; T051 requires T035/T045–T047.
- T053–T059 require their application/infrastructure dependencies. T055 requires T041/T042/T049/T054; T056 requires T051/T054/T055.
- T060–T065 start after their implementation subjects. T066 requires T039–T043; T067 requires T045–T047/T051; T068 requires T049/T054–T057; T069–T070 require all public surfaces.
- T071 requires T060–T070 and disposable PostgreSQL. T072 requires T071 plus real M01/M02/M03/Neo4j and retained L2 fixtures. T073 requires a correct CP06 candidate.
- T075 depends on T071; T076 depends on T072–T073. T077–T079 are strictly last and depend on cited evidence.

Parallel opportunities: T005/T006, T008–T013, T018–T021/T024, T026–T030, T043/T045–T048/T050, T057, T060–T064, and T069/T070.

## Requirement coverage

| Requirement group | Implementation | Tests | Evidence |
| --- | --- | --- | --- |
| FR001–006, BR01, AC01/07/11 | T001–T003, T017, T027, T031, T044, T049 | T004, T060, T065, T071 | T075, T079 |
| FR007–009, BR02, AC02/09 | T018–T019, T026, T032–T033, T042 | T061, T065–T068, T071 | T075, T079 |
| FR010–013, BR03, AC03/06 | T006, T022, T028–T029, T033–T034, T045–T048 | T062, T067, T071–T072 | T075–T076, T079 |
| FR014–017, BR04, AC04/12 | T023, T028, T035–T036, T045–T047, T051, T058 | T063, T067, T071–T072 | T075–T076, T079 |
| FR018–022, BR05, AC05 | T005–T007, T020–T021, T029, T034, T038, T048, T058 | T064, T069, T072 | T076, T079 |
| FR023–024, AC07/08 | T030–T031, T038, T041, T050, T054, T057–T059 | T065, T068–T071 | T075–T076, T079 |
| FR025–027, NFR04/06/08 | T024, T030, T041, T043, T050, T055, T057 | T068–T073 | T075–T076, T079 |
| FR028, AC10 | T002, T027, T037, T043–T044 | T072 | T076–T077, T079 |
| NFR01–03 | T017, T020–T023, T031–T035, T042–T051 | T060–T072 | T075–T079 |
| NFR05 | T041, T043, T055 | T073 | T076–T077, T079 |
| NFR07 | T041, T054, T057 | T068, T071 | T075, T077, T079 |

## Done when

- [ ] Every task has a unique sequential ID, one architecture label, an action and exact path.
- [ ] Contract checkpoint is complete before implementation and evidence remains last.
- [ ] Every FR, BR, AC and NFR maps to implementation, tests and evidence.
- [ ] No skipped/xfail/fake-only test is counted as evidence.
- [ ] DRAFT contracts are not described as published and BLOCKED gates are not inferred as passing.
