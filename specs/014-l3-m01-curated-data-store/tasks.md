---
description: "Dependency-ordered module implementation tasks for L3-M01 Curated Data Store"
---

# Tasks: L3-M01 — Curated Data Store

**Input**: `spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/`, `quickstart.md`, and `traceability.md`.
**Owner**: Layer 3 / L3-M01.
**Rule**: Contract → Domain → Application/Ports → Infrastructure/Adapters → Surface/Worker → Tests → Evidence.
**Checkpoint**: L3-CP03; CP00–CP02 are blocking prerequisites, not modules or substitute task groups.

## Format

`- [ ] T001 [P?] [C|D|A|I|S|T|E] Action with exact file path`

Labels: Contract, Domain, Application/Ports, Infrastructure/Adapters, Surface, Tests, Evidence.

## Phase 1 — Contract checkpoint

- [X] T001 [C] Define strict shared V1 identifiers, checksum, classification, authorization, reference and safe-error DTOs in `src/data_platform/layer3/curated_store/public/v1/common.py`
- [X] T002 [C] Implement DRAFT `CuratedWritePortV1` page/item/result DTOs matching `curated-write-v1.schema.json` in `src/data_platform/layer3/curated_store/public/v1/write.py`
- [X] T003 [P] [C] Implement DRAFT `CuratedReadPortV1` visibility/query/result DTOs matching `curated-read-v1.schema.json` in `src/data_platform/layer3/curated_store/public/v1/read.py`
- [X] T004 [P] [C] Implement DRAFT `CuratedVisibilityPortV1` command/result DTOs with `COMPLETED` receipt and monotonic projection guards in `src/data_platform/layer3/curated_store/public/v1/visibility.py`
- [X] T005 [C] Export only reviewed M01 V1 DTOs/protocols without infrastructure types in `src/data_platform/layer3/curated_store/public/v1/__init__.py`
- [X] T006 [P] [C] Add valid, replay, seven-state and checksum-conflict write examples in `specs/014-l3-m01-curated-data-store/contracts/examples/curated-write-v1.json`
- [X] T007 [P] [C] Add current, pinned, cursor and denied read examples in `specs/014-l3-m01-curated-data-store/contracts/examples/curated-read-v1.json`
- [X] T008 [P] [C] Add activate, replay, revoke and stale-head visibility examples in `specs/014-l3-m01-curated-data-store/contracts/examples/curated-visibility-v1.json`
- [X] T009 [C] Register the three M01 schemas, examples and runtime-schema parity checks in `scripts/verify_contracts.py`
- [X] T010 [T] Validate Draft 2020-12 schemas, external `$ref` resolution, examples and Pydantic parity in `tests/layer3/contract/curated_store/test_json_schemas.py`
- [X] T011 [P] [T] Test strict write envelopes, item discriminators, seven field states, 1–500 bounds and safe error shapes in `tests/layer3/contract/curated_store/test_curated_write_v1.py`
- [X] T012 [P] [T] Test current versus pinned visibility, typed queries, authorization context, cursor bounds and response provenance in `tests/layer3/contract/curated_store/test_curated_read_v1.py`
- [X] T013 [P] [T] Test completed-receipt-only activation, monotonic head, CAS/replay and revoke envelopes in `tests/layer3/contract/curated_store/test_curated_visibility_v1.py`
- [X] T014 [C] Finalize the candidate `PublishedManifestReaderV2` shape/lifecycle/materializable-entry semantics without claiming runtime maturity in `src/data_platform/layer2/quality_review/public/v2/manifests.py`
- [X] T015 [C] Finalize exact tenant/version/checksum projection from stored M08 manifests in `src/data_platform/layer2/quality_review/application/queries/read_layer3_manifest.py`
- [X] T016 [C] Wire the M08 V2 manifest reader into the existing runtime composition without changing publication independence in `src/data_platform/layer2/quality_review/composition.py`
- [X] T017 [T] Expand producer/consumer tests for read-by-ID, unknown version, tenant/checksum mismatch, superseded audit and revoked exclusion in `tests/layer2/contract/quality_review/test_l3_manifest_reader.py`
- [X] T018 [P] [C] Add the exact L3 curated materializer consumer to M04 V2 resolve/page/evidence requests without changing existing consumer defaults in `src/data_platform/layer2/cleaning_normalization/public/v2/reader.py`
- [X] T019 [C] Add additive artifact-to-batch/root plus field classification, document locator and source-asset bindings required by M01 in `src/data_platform/layer2/cleaning_normalization/public/v2/outputs.py`
- [X] T020 [T] Prove M04 exact consumer authorization, root/checksum, seven-state, locator and classification compatibility in `tests/layer2/contract/cleaning_normalization/test_l3_curated_reader.py`
- [X] T021 [P] [C] Add the exact L3 curated materializer consumer to M05 V2 batch reads while preserving M06/M08 behavior in `src/data_platform/layer2/entity_resolution/public/v2/reader.py`
- [X] T022 [T] Prove M05 artifact-to-batch binding, stable entity/member/relation IDs, endpoint tenant and evidence compatibility in `tests/layer2/contract/entity_resolution/test_l3_curated_reader.py`
- [X] T023 [P] [C] Add the exact L3 curated materializer consumer and accepted-only page semantics to M06 V1 reads in `src/data_platform/layer2/semantic_enrichment/public/v1/batches.py`
- [X] T024 [C] Expose additive processor basis, protected value binding and human-review basis needed by accepted curated facts in `src/data_platform/layer2/semantic_enrichment/public/v1/artifacts.py`
- [X] T025 [T] Prove M06 accepted-only artifact/body/value, processor, review-receipt, tenant and evidence compatibility in `tests/layer2/contract/semantic_enrichment/test_l3_curated_reader.py`
- [X] T026 [E] Record DRAFT maturity, additive/breaking compatibility decisions, root profile and explicit CP01/CP02 blockers in `specs/014-l3-m01-curated-data-store/contracts/README.md`

**Checkpoint C1**: T001–T026 pass. All three M01 schemas are machine-verifiable; M08/M04/M05/M06
producer-consumer tests pass; no candidate is described as published; CP01/CP02 dependencies are explicit.
No M01 domain or persistence implementation starts before C1.

## Phase 2 — Domain

- [X] T027 [D] Define stable non-retryable/retryable M01 error codes and payload-safe domain exceptions in `src/data_platform/layer3/curated_store/domain/errors.py`
- [X] T028 [P] [D] Implement the closed seven-state field/value/classification/evidence invariants with no non-`VALID` value coercion in `src/data_platform/layer3/curated_store/domain/fields.py`
- [X] T029 [P] [D] Implement tenant-scoped artifact, record, document, entity, member, relation and fact identity/version value objects in `src/data_platform/layer3/curated_store/domain/identities.py`
- [X] T030 [D] Implement immutable artifact/page, curated record/document/entity/member/relation and accepted-fact aggregates in `src/data_platform/layer3/curated_store/domain/artifacts.py`
- [X] T031 [P] [D] Implement manifest binding, object membership and monotonic current-scope projection transitions in `src/data_platform/layer3/curated_store/domain/membership.py`
- [X] T032 [P] [D] Implement canonical item/page roots, owner-checksum binding, exact replay and checksum-conflict policies in `src/data_platform/layer3/curated_store/domain/integrity.py`
- [X] T033 [D] Export the framework-free domain surface and prevent Pydantic/SQLAlchemy/Celery imports in `src/data_platform/layer3/curated_store/domain/__init__.py`

**Checkpoint D1**: T027–T033 encode BR01–BR06/BR08 and all forbidden transitions without framework,
database, queue or foreign-module internals.

## Phase 3 — Application and ports

- [X] T034 [A] Define atomic page-write, immutable lookup, membership, current-projection and paged-read repository protocols in `src/data_platform/layer3/curated_store/ports/repositories.py`
- [X] T035 [P] [A] Define the L3-M04-owned reference-validation receipt consumer protocol without copying source catalog DTOs in `src/data_platform/layer3/curated_store/ports/reference_validation.py`
- [X] T036 [P] [A] Define payload-safe correlation/audit append protocols for writes, visibility and sensitive reads in `src/data_platform/layer3/curated_store/ports/audit.py`
- [X] T037 [A] Implement `WriteCuratedPage` validation, reference check, idempotency, atomic objects/membership/page-receipt commit and count/root result in `src/data_platform/layer3/curated_store/application/commands/write_page.py`
- [X] T038 [A] Implement completed-receipt-only activate/revoke with expected projection version and no head inference in `src/data_platform/layer3/curated_store/application/commands/apply_visibility.py`
- [X] T039 [A] Implement tenant, role, purpose, data-scope, classification and historical-pin authorization decisions in `src/data_platform/layer3/curated_store/application/authorization.py`
- [X] T040 [P] [A] Implement `GetEntity`, `ListMembers` and `ListRelations` against ports with stable cursor/provenance behavior in `src/data_platform/layer3/curated_store/application/queries/read_entities.py`
- [X] T041 [P] [A] Implement collection/business-key/source-reference record reads against current or pinned membership in `src/data_platform/layer3/curated_store/application/queries/read_records.py`
- [X] T042 [P] [A] Implement accepted semantic-fact reads by fact key/subject with review/evidence bindings in `src/data_platform/layer3/curated_store/application/queries/read_facts.py`
- [X] T043 [P] [A] Implement document-element reads ordered by document/version/reading order with citation/source bindings in `src/data_platform/layer3/curated_store/application/queries/read_documents.py`
- [X] T044 [A] Export repository, reference-validation and audit protocols only in `src/data_platform/layer3/curated_store/ports/__init__.py`
- [X] T045 [A] Export application commands/queries without infrastructure dependencies in `src/data_platform/layer3/curated_store/application/__init__.py`

**Checkpoint A1**: T034–T045 implement BR04–BR08 through ports and use cases. Adapters are still absent;
application tests will later use deterministic fakes.

## Phase 4 — Infrastructure and adapters

- [X] T046 [I] Add an independent Layer 3 curated Alembic configuration and `layer3_curated.alembic_version_l3_m01` namespace in `alembic-layer3-curated.ini`
- [X] T047 [I] Map artifact/page, manifest/membership/current, record/document/entity/member/relation/fact and reference-binding tables in `src/data_platform/layer3/curated_store/infrastructure/db/models.py`
- [X] T048 [P] [I] Add the module-owned Alembic revision template in `migrations/layer3/curated/script.py.mako`
- [X] T049 [I] Configure only M01 metadata, secret-file database settings and schema/version-table ownership in `migrations/layer3/curated/env.py`
- [X] T050 [I] Create additive core tables, constraints, roles/grants, safe views and minimal measured-query indexes in `migrations/layer3/curated/versions/l3m01_0001_curated_core.py`
- [X] T051 [I] Implement insert-only/bulk page commit, replay lookup, immutable conflict detection and object/membership repositories in `src/data_platform/layer3/curated_store/infrastructure/db/repositories.py`
- [X] T052 [I] Implement safe current/pinned projections and bounded record/entity/fact/document/member/relation queries without cross-schema joins in `src/data_platform/layer3/curated_store/infrastructure/db/projections.py`
- [X] T053 [P] [I] Implement opaque tamper-evident cursor encode/decode bound to tenant, query and visibility in `src/data_platform/layer3/curated_store/infrastructure/db/cursors.py`
- [X] T054 [P] [I] Implement sanitized durable audit adapter without raw values, document bodies, credentials or idempotency keys in `src/data_platform/layer3/curated_store/infrastructure/audit.py`
- [X] T055 [I] Build bounded connection/session, capability probe and repository assembly for `layer3_curated` in `src/data_platform/layer3/curated_store/infrastructure/db/runtime.py`
- [X] T056 [I] Export only infrastructure assembly entry points in `src/data_platform/layer3/curated_store/infrastructure/db/__init__.py`
- [X] T057 [I] Add capability flag, secret-file database reference, pool/page limits and validation without secret logging in `src/data_platform/foundation/infrastructure/configuration/settings.py`
- [X] T058 [I] Register the independent M01 migration chain and compatibility head without coupling it to Layer 2 heads in `src/data_platform/foundation/infrastructure/db/migrations.py`
- [X] T059 [I] Add guarded curated migration/verify command support while preserving existing Layer 2 commands in `scripts/dev.py`

**Checkpoint I1**: T046–T059 produce an independently migratable single-writer schema, safe reader
projection and retry-safe adapters. Fresh/repeat migration, grants and integration evidence remain Phase 6.

## Phase 5 — Public surface and worker composition

- [X] T060 [S] Create the Layer 3 package export boundary without importing Layer 2 internals in `src/data_platform/layer3/__init__.py`
- [X] T061 [S] Compose M01 domain/use cases/adapters and exact public owner-reader translators in `src/data_platform/layer3/curated_store/composition.py`
- [X] T062 [S] Implement bounded `NORMALIZED_RECORDS`/`NORMALIZED_TEXT`/`ENTITY_RESOLUTION`/`SEMANTIC_ARTIFACTS` page routing and M04 count/root callbacks in `src/data_platform/layer3/materialization.py`
- [X] T063 [S] Assemble capability-gated Layer 3 composition while keeping M08 publication independent when M01 is unavailable in `src/data_platform/layer3/composition.py`
- [X] T064 [S] Add the idempotent `layer3.materialization.v1` worker entry point with bounded retry/deadline and no business HTTP API in `src/data_platform/layer3/workers/tasks.py`
- [X] T065 [S] Export only registered Layer 3 worker tasks in `src/data_platform/layer3/workers/__init__.py`
- [X] T066 [S] Wire optional Layer 3 composition and NOT_CONFIGURED health without changing Layer 2 success semantics in `src/data_platform/bootstrap.py`
- [X] T067 [S] Add the ninth bounded solo Layer 3 worker/queue launcher without exposing secrets in `scripts/dev_management.py`
- [X] T068 [S] Document DRAFT ports, capability-off behavior, migration ownership and prohibited legacy/raw paths in `src/data_platform/layer3/curated_store/README.md`

**Checkpoint S1**: T060–T068 expose only Python ports and the materialization worker. No M01 business
HTTP endpoint, raw/object store, direct Layer 2 SQL, graph/vector work or L3-M04 state ownership exists.

## Phase 6 — Required tests and verification

- [X] T069 [P] [T] Prove all seven M04 states, nested values, empty subtypes, classification/evidence and typed-projection equality for BR01/AC01 in `tests/layer3/unit/curated_store/test_field_states.py`
- [X] T070 [P] [T] Prove stable entity identity, immutable versions, multiple memberships, shared-entity retention and relation endpoints for BR02/AC02/AC04 in `tests/layer3/unit/curated_store/test_identity_and_membership.py`
- [X] T071 [P] [T] Prove canonical roots, exact replay, checksum conflict, artifact terminal states and no overwrite for BR04/AC06/AC07 in `tests/layer3/unit/curated_store/test_integrity.py`
- [X] T072 [P] [T] Prove only M06 `ACCEPTED` facts, successor/review basis and non-empty evidence materialize for BR03/AC03 in `tests/layer3/unit/curated_store/test_semantic_facts.py`
- [X] T073 [P] [T] Test `WriteCuratedPage` reference validation, atomic page receipt, counts/roots, retry classification and fail-closed gaps for BR04/BR06/BR08 in `tests/layer3/unit/curated_store/test_write_page.py`
- [X] T074 [P] [T] Test activate/revoke replay, completed receipt, stale CAS, lower head, partial materialization and shared membership for BR05/AC05/AC12 in `tests/layer3/unit/curated_store/test_apply_visibility.py`
- [X] T075 [P] [T] Test trusted tenant/role/purpose/data-scope decisions, PII-safe field projection and historical authorization for BR07/AC09/AC11 in `tests/layer3/unit/curated_store/test_authorization.py`
- [X] T076 [P] [T] Test stable current/pinned pagination and cursor rejection across tenant/query/visibility for NFR01 and AC09 in `tests/layer3/unit/curated_store/test_read_queries.py`
- [ ] T077 [T] Test fresh/repeat upgrade, independent head, forward-only correction, full constraints/indexes and no destructive downgrade in `tests/layer3/integration/curated_store/test_migrations.py`
- [ ] T078 [P] [T] Test bulk page commit/replay, same-version conflict, bounded queries and no per-item N+1 against PostgreSQL in `tests/layer3/integration/curated_store/test_repositories.py`
- [ ] T079 [P] [T] Test current/pinned projections, v1→v2 atomic visibility, revocation and history retention in `tests/layer3/integration/curated_store/test_current_projection.py`
- [ ] T080 [P] [T] Prove migration/writer/Layer 4/foreign-module grants and deny raw PII table SELECT/DML in `tests/layer3/security/curated_store/test_database_roles.py`
- [X] T081 [P] [T] Prove cross-tenant IDs, cursors, memberships and evidence/source references fail closed without existence leakage in `tests/layer3/security/curated_store/test_tenant_and_reference_isolation.py`
- [X] T082 [P] [T] Prove logs/events/errors/audit omit secrets, raw document bodies, raw idempotency keys and unrestricted PII in `tests/layer3/security/curated_store/test_payload_and_secret_redaction.py`
- [X] T083 [P] [T] Enforce domain/framework direction, public-only L2/L3-M04 imports, single schema writer and no cross-schema joins in `tests/layer3/architecture/test_curated_store_boundaries.py`
- [X] T084 [P] [T] Forbid `Layer3ArtifactPortV1/V2`, `Layer3PublicationV3`, local raw sinks and Layer 2 private imports from M01 composition in `tests/layer3/architecture/test_legacy_port_exclusion.py`
- [X] T085 [T] Inject crashes after page commit/before M04 acknowledgement and during visibility projection, then prove resume roots/counts and duplicate=0 in `tests/layer3/integration/curated_store/test_page_recovery.py`
- [X] T086 [T] Run Quang Huy Customer 360, 120-PDF citation, v1 PARTIAL→v2, rejected fact, conflict, permissions and completed-receipt scenarios in `tests/layer3/e2e/checkpoints/test_cp03_curated_store.py`
- [X] T087 [T] Measure 100–500 page bulk behavior, memory, no-N+1 query counts, accepted lookup plans and M01 contribution to PoC timings in `tests/layer3/performance/curated_store/test_cp03_budgets.py`
- [X] T088 [T] Run format, lint, mypy, contract registry, architecture, full pytest/85% branch coverage and record exact commands/results in `integration/layer3/evidence/CP03/gates.md`

**Checkpoint T1**: T069–T088 pass with no skip/xfail/placeholder counted as evidence. External capability
lanes may be `BLOCKED` with real failure evidence, never silently promoted to PASS.

## Phase 7 — Evidence and handoff

- [X] T089 [E] Register actual producer/consumer versions, owners, maturity and compatibility only after contract tests pass in `integration/layer3/contract-registry.md`
- [X] T090 [E] Record CP00–CP03 entry/exit status, exact commit/environment and remaining external acceptance in `integration/layer3/checkpoints.md`
- [X] T091 [P] [E] Create the sanitized CP03 evidence index and fixture/manifest/checksum inventory in `integration/layer3/evidence/CP03/README.md`
- [X] T092 [P] [E] Record per-group expected/verified/failed/omitted counts, roots, replay duplicates and v1/v2 current/history diffs in `integration/layer3/evidence/CP03/counts-and-roots.md`
- [X] T093 [P] [E] Record tenant/role/PII/reference negative matrix and leakage-scan results without payloads or secrets in `integration/layer3/evidence/CP03/security.md`
- [X] T094 [P] [E] Record database/version/hardware/page/worker configuration, query plans, memory and timing median/p95 in `integration/layer3/evidence/CP03/performance.md`
- [X] T095 [E] Replace planned targets with exact implementation/test/evidence links for every BR/AC/NFR in `specs/014-l3-m01-curated-data-store/traceability.md`
- [X] T096 [P] [E] Update Layer 3 module ownership, public boundaries and no-cross-schema data flow as-built in `docs/architecture/system-overview.md`
- [X] T097 [P] [E] Report L3-M01 and L3-CP03 actual DRAFT/BLOCKED/PASS status without inferring completion from this task list in `docs/module-status.md`
- [X] T098 [E] Finalize the M01 as-built ports, migrations, roles, runbooks, rollback and known limitations after evidence review in `src/data_platform/layer3/curated_store/README.md`

**Checkpoint E1 / L3-CP03 decision**: T089–T098 are last. CP03 is PASS only when C1, D1, A1, I1, S1,
T1 and CP00–CP02 evidence satisfy the spec; otherwise record `BLOCKED` or measured failure honestly.

## Dependencies and parallel work

### Blocking dependency chain

1. **C1**: T001 → T002/T003/T004 → T005–T013; T014 → T015 → T016 → T017;
   T018 → T019 → T020; T021 → T022; T023 → T024 → T025; all → T026.
2. **D1**: C1 → T027; T028/T029/T031/T032 may proceed in parallel after T027;
   T028+T029 → T030; T027–T032 → T033.
3. **A1**: D1 → T034/T035/T036; repository/reference/audit ports plus domain block T037–T043;
   T034–T043 → T044/T045.
4. **I1**: A1 → T046/T047/T048; T047 blocks T049 and T047+T049 block T050;
   T034–T045+T047+T050 block T051–T055;
   T046–T055 block T056–T059.
5. **S1**: I1 plus external CP02 → T060/T061; T061 → T062 → T063 → T064/T066/T067;
   T064 → T065; T060–T067 → T068.
6. **T1**: S1 blocks T069–T087. Contract tests T010–T025 remain part of C1. All verification
   tasks block T088.
7. **E1**: T088 blocks T089–T098; T089–T094 block T095/T098. Evidence is always last.

### Safe parallel opportunities

- T003/T004, T006–T008 and T011–T013 touch independent contract files after their shared prerequisite.
- M04 (T018–T020), M05 (T021–T022) and M06 (T023–T025) deltas can proceed in parallel after the
  M08 route semantics are fixed, with separate owner reviews.
- T028/T029/T031/T032 are independent domain files after the error vocabulary is fixed.
- T035/T036 and read use cases T040–T043 are parallel after their required ports/domain exist.
- T048, T053 and T054 touch separate adapter files; they do not bypass the migration/model prerequisites.
- T069–T076 and T080–T084 are independent test files after S1; integration recovery/E2E/performance
  remain ordered behind migrations and composition.
- T091–T094 and T096–T097 are parallel evidence/docs files only after T088.

## Requirement coverage

| Requirement group | Implementation tasks | Test tasks | Evidence tasks |
| --- | --- | --- | --- |
| L3-M01-BR01 / L3-M01-AC01 | T002, T019, T028, T030, T037, T050–T052 | T011, T020, T069 | T092, T095 |
| L3-M01-BR02 / L3-M01-AC02, L3-M01-AC04, L3-M01-AC10 | T021, T029–T031, T040, T043, T050–T052, T061–T062 | T022, T070, T079, T086 | T092, T095 |
| L3-M01-BR03 / L3-M01-AC03 | T023–T024, T030, T042, T050–T052, T061–T062 | T025, T072, T086 | T092, T095 |
| L3-M01-BR04 / L3-M01-AC06, L3-M01-AC07 | T002, T029–T032, T034, T037, T049–T051 | T011, T071, T073, T078, T085 | T092, T095 |
| L3-M01-BR05 / L3-M01-AC05, L3-M01-AC12 | T004, T031, T034, T038, T049–T052 | T013, T074, T079, T086 | T090, T092, T095 |
| L3-M01-BR06 / L3-M01-AC06, L3-M01-AC12 | T032, T034, T037, T051, T062, T064 | T073, T078, T085–T087 | T092, T094–T095 |
| L3-M01-BR07 / L3-M01-AC09, L3-M01-AC11 | T003, T039–T043, T049, T052–T053 | T012, T075–T076, T080–T082 | T093, T095 |
| L3-M01-BR08 / L3-M01-AC08, L3-M01-AC10, L3-M01-AC12 | T018–T025, T030, T035, T037, T050–T052, T061–T062 | T020, T022, T025, T073, T081, T086 | T092–T093, T095 |
| L3-M01-NFR01, L3-M01-NFR02, L3-M01-NFR03, L3-M01-NFR04, L3-M01-NFR05, L3-M01-NFR06, L3-M01-NFR07 / X01–X11 | T009, T032, T037–T039, T046–T067 | T010–T025, T077–T088 | T089–T098 |

## Done when

- [X] Every task has an ID, architecture label, action and exact path.
- [X] Contract C1 passes before domain/application/infrastructure work.
- [X] Domain is framework-free and every adapter implements a declared port.
- [X] No skipped/xfail/placeholder or synthetic-only result is counted as live evidence.
- [X] Every BR/AC/NFR maps to implementation, tests and sanitized evidence.
- [X] DRAFT/candidate contracts are not described as published or runtime-ready prematurely.
- [X] L3-M04 remains owner of registry/reference catalog/receipt/head; M01 owns only curated state.
- [X] No source payload, raw PDF/Mongo record, secret or unrestricted PII is copied into code/evidence.
