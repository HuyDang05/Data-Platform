---
description: "Dependency-ordered implementation tasks for L2-M04 Data Cleaning & Normalization"
---

# Tasks: L2-M04 — Data Cleaning & Normalization

**Input**: `spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/`, `quickstart.md`, and `traceability.md`.
**Rule**: Contract → Domain → Application/Ports → Infrastructure/Adapters → Surface → Tests → Evidence.
**Status discipline**: Contracts remain DRAFT until their compatibility gates pass; local evidence does not promote CP-L2-01 or CP-L2-02.

## Format

`- [ ] T001 [P?] [C|D|A|I|S|T|E] Action with exact file path`

Labels: Contract, Domain, Application/Ports, Infrastructure/Adapters, Surface, Tests, Evidence.

## Phase 1 — Contract checkpoint

- [X] T001 [C] Freeze the strict Draft 2020-12 policy/value/output/lineage/observation/checkpoint/reader unions and close any spec mismatch in `specs/009-data-cleaning-normalization/contracts/normalization-contracts-v1.schema.json`
- [X] T002 [P] [C] Freeze the additive M02/M03 owner-resolver request and typed response bindings in `specs/009-data-cleaning-normalization/contracts/upstream-normalization-input-v1.schema.json`
- [X] T003 [C] Expand deterministic raw-record, document/table/cell, closed-state, lineage, observation, checkpoint and reader examples in `specs/009-data-cleaning-normalization/contracts/examples/normalization-boundary-v1.json`
- [X] T004 [P] [C] Add the L2-M04 artifact-reference resolver request/response protocol while preserving the existing raw batch reader in `src/data_platform/layer2/database_api_mcp_ingestion/public/v1/reader.py`
- [X] T005 [P] [C] Add the L2-M04 artifact-reference resolver request/response protocol while preserving the existing extraction batch reader in `src/data_platform/layer2/document_extraction/public/v1/reader.py`
- [X] T006 [C] Define organization-bound identifiers, contract versions, artifact/input/policy bindings and safe reason codes in `src/data_platform/layer2/cleaning_normalization/public/v1/common.py`
- [X] T007 [C] Define immutable `NormalizationPolicyV1`, `MappingPolicyV1`, mapping rules, dependency-data provenance and bounded-work limits in `src/data_platform/layer2/cleaning_normalization/public/v1/policies.py`
- [X] T008 [C] Define the closed field-state union, typed canonical values, raw evidence references and `NormalizedFieldV1` invariants in `src/data_platform/layer2/cleaning_normalization/public/v1/values.py`
- [X] T009 [P] [C] Define body-free `TransformationEventV1` and deterministic `TransformationLineageV1` graph contracts in `src/data_platform/layer2/cleaning_normalization/public/v1/lineage.py`
- [X] T010 [P] [C] Define stable validation/drift/ambiguity/duplicate observation codes and `ValidationObservationV1` in `src/data_platform/layer2/cleaning_normalization/public/v1/observations.py`
- [X] T011 [C] Define `NormalizedRecordV1`, citation-bound `NormalizedArtifactV1`, document elements and completeness semantics in `src/data_platform/layer2/cleaning_normalization/public/v1/outputs.py`
- [X] T012 [C] Define immutable record/document/terminal `NormalizationCheckpointV1` positions and predecessor binding in `src/data_platform/layer2/cleaning_normalization/public/v1/checkpoints.py`
- [X] T013 [C] Define terminal-only `NormalizationBatchReferenceV1`, read request/page and `NormalizationBatchReaderV1` protocol in `src/data_platform/layer2/cleaning_normalization/public/v1/reader.py`
- [X] T014 [C] Register and re-export only supported L2-M04 v1 public contracts without publishing runtime activation in `src/data_platform/layer2/cleaning_normalization/public/v1/__init__.py`
- [X] T015 [C] Register compatibility ranges, closed unions and supported majors for public lookup in `src/data_platform/layer2/cleaning_normalization/public/v1/registry.py`
- [X] T016 [P] [C] Prove M02 resolver producer/M04-consumer parity plus tenant/artifact/checksum rejection in `tests/layer2/contract/database_api_mcp_ingestion/test_m04_input_resolver.py`
- [X] T017 [P] [C] Prove M03 resolver producer/M04-consumer parity plus document/sealed-root/checksum rejection in `tests/layer2/contract/document_extraction/test_m04_input_resolver.py`
- [X] T018 [C] Validate the JSON schemas/examples, unknown-major handling, closed states, prohibited bodies and deterministic mutations in `tests/layer2/contract/cleaning_normalization/test_json_schemas.py`
- [X] T019 [C] Prove Python public DTO parity, strict unknown-field rejection and output/lineage/checkpoint invariants in `tests/layer2/contract/cleaning_normalization/test_public_contracts.py`
- [X] T020 [C] Prove `ProcessingStepCommandV1(NORMALIZE_DATA)` and reference-only `ProcessingStepStatusV1` compatibility in `tests/layer2/contract/cleaning_normalization/test_m01_command_status_compatibility.py`

**Checkpoint C1**: T001–T020 pass machine verification. M02/M03 owner resolvers and M04 DRAFT v1 contracts are reviewable before any domain implementation begins.

## Phase 2 — Domain

- [X] T021 [P] [D] Define stable fail-closed domain errors without raw values, host paths or runtime internals in `src/data_platform/layer2/cleaning_normalization/domain/errors.py`
- [X] T022 [P] [D] Implement `L2-M04-CANONICAL-JSON-V1`, domain-separated SHA-256 identities and deterministic omission/order rules in `src/data_platform/layer2/cleaning_normalization/domain/canonicalization.py`
- [X] T023 [D] Implement exact command/upstream/source/manifest/asset/document/policy binding validation and semantic effect identity in `src/data_platform/layer2/cleaning_normalization/domain/bindings.py`
- [X] T024 [D] Implement closed state/value aggregates, raw/derived evidence rules and no-fabricated-value invariants in `src/data_platform/layer2/cleaning_normalization/domain/values.py`
- [X] T025 [D] Implement deterministic text, identifier, temporal, numeric, currency and unit normalization rule interfaces and outcomes in `src/data_platform/layer2/cleaning_normalization/domain/normalizers.py`
- [X] T026 [D] Implement exact source-to-canonical mapping, enum handling, derived contributors and drift/review outcomes in `src/data_platform/layer2/cleaning_normalization/domain/mapping.py`
- [X] T027 [D] Implement ordered transformation events, acyclic lineage graphs and field/output/observation roots in `src/data_platform/layer2/cleaning_normalization/domain/lineage.py`
- [X] T028 [P] [D] Implement source/asset-scoped deterministic duplicate candidate grouping with annotate-only behavior in `src/data_platform/layer2/cleaning_normalization/domain/duplicates.py`
- [X] T029 [D] Implement record/document/terminal checkpoint chains that cannot advance beyond durable unit receipts in `src/data_platform/layer2/cleaning_normalization/domain/checkpoints.py`
- [X] T030 [D] Implement normalization session states, fence/revision transitions, same-policy reuse and new-policy successor replay in `src/data_platform/layer2/cleaning_normalization/domain/sessions.py`
- [X] T031 [D] Export the framework-free L2-M04 domain surface and keep infrastructure/upstream internals out in `src/data_platform/layer2/cleaning_normalization/domain/__init__.py`

**Checkpoint D1**: T021–T031 establish framework-free deterministic invariants; no application, database, broker, SDK or LLM dependency is present.

## Phase 3 — Application and ports

- [X] T032 [P] [A] Implement the M02 owner query that resolves a generic immutable artifact to an exact committed `RawEnvelopeBatchReferenceV1` and wire it without exposing storage internals in `src/data_platform/layer2/database_api_mcp_ingestion/application/queries/resolve_raw_batch_reference.py` and `src/data_platform/layer2/database_api_mcp_ingestion/composition.py`
- [X] T033 [P] [A] Implement the M03 owner query that resolves a generic immutable artifact to an exact sealed `DocumentExtractionBatchReferenceV1` and wire it without exposing storage internals in `src/data_platform/layer2/document_extraction/application/queries/resolve_extraction_batch_reference.py` and `src/data_platform/layer2/document_extraction/composition.py`
- [X] T034 [P] [A] Define typed M02/M03 resolver and committed-page reader ports using only owner-public contracts in `src/data_platform/layer2/cleaning_normalization/ports/upstream.py`
- [X] T035 [P] [A] Define immutable policy assignment/catalog lookup and compatibility ports in `src/data_platform/layer2/cleaning_normalization/ports/policies.py`
- [X] T036 [P] [A] Define command receipt, session, unit, field-index, lineage, observation, duplicate, checkpoint, output and batch persistence ports in `src/data_platform/layer2/cleaning_normalization/ports/persistence.py`
- [X] T037 [P] [A] Define content staging, checksum verification, sealed manifest and reference-safe cleanup ports in `src/data_platform/layer2/cleaning_normalization/ports/content.py`
- [X] T038 [P] [A] Define body-free M01 status/outbox, safe audit, clock, deadline, fence, bounded-work and transaction coordination ports in `src/data_platform/layer2/cleaning_normalization/ports/messaging.py`, `src/data_platform/layer2/cleaning_normalization/ports/audit.py`, and `src/data_platform/layer2/cleaning_normalization/ports/runtime.py`
- [X] T039 [A] Export the complete application-port boundary without concrete adapter imports in `src/data_platform/layer2/cleaning_normalization/ports/__init__.py`
- [X] T040 [P] [A] Implement organization/fence/deadline authorization with non-disclosing failures in `src/data_platform/layer2/cleaning_normalization/application/authorization.py`
- [X] T041 [P] [A] Define application commands, results, unit work items and reference-only receipts in `src/data_platform/layer2/cleaning_normalization/application/models.py`
- [X] T042 [P] [A] Implement safe M01 status projection with references/counts/states/reason codes only in `src/data_platform/layer2/cleaning_normalization/application/status.py`
- [X] T043 [A] Implement command validation, durable inbox dedupe, session creation and terminal redelivery reuse in `src/data_platform/layer2/cleaning_normalization/application/commands/consume_step.py`
- [X] T044 [A] Resolve owner-public typed input plus immutable normalization/mapping policy bindings before work starts in `src/data_platform/layer2/cleaning_normalization/application/commands/resolve_input.py`
- [X] T045 [A] Read and normalize the next bounded record/document unit, preserving citations and atomically advancing unit lineage/checkpoint intent in `src/data_platform/layer2/cleaning_normalization/application/commands/normalize_next_unit.py`
- [X] T046 [A] Seal complete roots, terminal checkpoint, immutable batch reference and status outbox while forbidding partial visibility in `src/data_platform/layer2/cleaning_normalization/application/commands/seal_batch.py`
- [X] T047 [A] Recover staged/unit/seal work after crash, timeout, stale fence or lost acknowledgement without duplicate effects in `src/data_platform/layer2/cleaning_normalization/application/commands/recover_normalization.py`
- [X] T048 [A] Serve organization/root/cursor-bound pages only from sealed terminal batches in `src/data_platform/layer2/cleaning_normalization/application/queries/read_normalized_page.py`
- [X] T049 [A] Export application commands and queries without leaking concrete infrastructure in `src/data_platform/layer2/cleaning_normalization/application/__init__.py`

**Checkpoint A1**: T032–T049 run entirely against fakes and public protocols; use cases enforce idempotency, bounds, citation lineage and complete-only visibility.

## Phase 4 — Infrastructure and adapters

- [X] T050 [I] Pin `idna==3.20`, `phonenumbers==9.0.41` and `tzdata==2026.5` as policy-provenance dependencies in `pyproject.toml`
- [X] T051 [P] [I] Implement Unicode→whitespace→case normalization with per-stage events and explicit modes in `src/data_platform/layer2/cleaning_normalization/infrastructure/normalizers/text.py`
- [X] T052 [P] [I] Implement email IDNA, evidence-bound phone E.164 and source-specific customer-code adapters in `src/data_platform/layer2/cleaning_normalization/infrastructure/normalizers/identifiers.py`
- [X] T053 [P] [I] Implement explicit-format/locale temporal parsing with pinned zone data and fail-closed DST ambiguity handling in `src/data_platform/layer2/cleaning_normalization/infrastructure/normalizers/temporal.py`
- [X] T054 [P] [I] Implement exact decimal, currency-code and affine unit conversion adapters without host-locale or live-service inference in `src/data_platform/layer2/cleaning_normalization/infrastructure/normalizers/numeric.py`
- [X] T055 [I] Adapt M02/M03 owner resolvers and existing strict readers without internal imports or content-location construction in `src/data_platform/layer2/cleaning_normalization/infrastructure/upstream_readers.py`
- [X] T056 [P] [I] Implement append-only organization/source/input-scoped policy assignment and exact checksum resolution in `src/data_platform/layer2/cleaning_normalization/infrastructure/policy_catalog.py`
- [X] T057 [I] Map all tenant-first `m04_*` metadata tables, constraints and indexes without raw/normalized bodies in `src/data_platform/layer2/cleaning_normalization/infrastructure/db/models.py`
- [X] T058 [I] Create forward migration `l2m04_0001` after `l2m03_0001` for only L2-M04-owned tables in `migrations/layer2/versions/l2m04_0001_cleaning_normalization.py`
- [X] T059 [I] Implement append-only repositories, semantic dedupe lookups, terminal-only read projections and tenant filtering in `src/data_platform/layer2/cleaning_normalization/infrastructure/db/repositories.py`
- [X] T060 [I] Implement atomic unit/output/checkpoint/outbox transactions with fence/revision compare-and-swap in `src/data_platform/layer2/cleaning_normalization/infrastructure/db/unit_of_work.py`
- [X] T061 [P] [I] Implement body-free persistence/read projection mapping for application DTOs in `src/data_platform/layer2/cleaning_normalization/infrastructure/db/projections.py`
- [X] T062 [P] [I] Implement checksum-addressed local staging/sealing/cleanup for development and reject its production composition in `src/data_platform/layer2/cleaning_normalization/infrastructure/content/local.py`
- [X] T063 [I] Implement checkpoint/session recovery scanning with bounded claims, leases and stale-fence rejection in `src/data_platform/layer2/cleaning_normalization/infrastructure/recovery.py`
- [X] T064 [P] [I] Implement body-free versioned command/status serialization in `src/data_platform/layer2/cleaning_normalization/infrastructure/messaging/serialization.py`
- [X] T065 [I] Implement retry-bounded status outbox dispatch and acknowledgement handling in `src/data_platform/layer2/cleaning_normalization/infrastructure/messaging/dispatcher.py`
- [X] T066 [I] Implement transport adapters for M01 commands/status while retaining reference-only payloads in `src/data_platform/layer2/cleaning_normalization/infrastructure/messaging/adapters.py`
- [X] T067 [I] Export infrastructure adapters without broadening the public module boundary in `src/data_platform/layer2/cleaning_normalization/infrastructure/__init__.py`

**Checkpoint I1**: T050–T067 provide durable resume and local deterministic adapters; production storage/transport remains explicitly unproven until relevant environment evidence exists.

## Phase 5 — Worker and composition surface

- [X] T068 [S] Implement bounded claim/resolve/normalize/seal/recover Celery task entrypoints with safe diagnostics in `src/data_platform/layer2/cleaning_normalization/workers/tasks.py`
- [X] T069 [S] Register module-local queues/tasks without enabling the global runtime by default in `src/data_platform/layer2/cleaning_normalization/workers/registration.py`
- [X] T070 [S] Export only the module worker registration surface in `src/data_platform/layer2/cleaning_normalization/workers/__init__.py`
- [X] T071 [S] Wire ports/adapters/use cases, reject local content in production and keep activation capability-gated in `src/data_platform/layer2/cleaning_normalization/composition.py`
- [X] T072 [S] Document ownership, runtime gate, DRAFT contracts, safe operations and non-goals in `src/data_platform/layer2/cleaning_normalization/README.md`

**Checkpoint S1**: T068–T072 expose only bounded worker/public-reader surfaces and do not silently activate M04 globally.

## Phase 6 — Tests and verification

- [X] T073 [P] [T] Cover canonical serialization, domain-separated identities, semantic ordering and mutation checksums in `tests/layer2/unit/cleaning_normalization/test_canonicalization.py`
- [X] T074 [P] [T] Exhaust all seven states, empty subtypes, derived contributors and no-fabricated-value negatives in `tests/layer2/unit/cleaning_normalization/test_values.py`
- [X] T075 [P] [T] Cover Unicode/whitespace/case, IDNA/email, phone evidence and customer-code golden vectors in `tests/layer2/unit/cleaning_normalization/test_text_and_identifiers.py`
- [X] T076 [P] [T] Cover temporal types, locale/DST ambiguity, exact decimals, currency and affine unit golden vectors in `tests/layer2/unit/cleaning_normalization/test_temporal_and_numeric.py`
- [X] T077 [P] [T] Cover exact mapping, unmapped enum/field, derived rules, drift observations and policy-version history in `tests/layer2/unit/cleaning_normalization/test_mapping_and_drift.py`
- [X] T078 [P] [T] Cover event ordering, DAG cycles, observation roots, document citations, hierarchy, table/cell position and extracted-vs-normalized distinction in `tests/layer2/unit/cleaning_normalization/test_lineage_and_documents.py`
- [X] T079 [P] [T] Cover annotate-only within-source duplicate groups and reject cross-source merge/survivorship behavior in `tests/layer2/unit/cleaning_normalization/test_duplicates.py`
- [X] T080 [T] Cover session transitions, checkpoint monotonicity, same-policy reuse, new-policy successor and 100-delivery semantic dedupe in `tests/layer2/unit/cleaning_normalization/test_sessions_and_checkpoints.py`
- [X] T081 [T] Cover command authorization, typed resolution, bounded unit processing, sealing, recovery and complete-only reads with fake ports in `tests/layer2/unit/cleaning_normalization/test_application.py`
- [X] T082 [P] [T] Verify empty/prior-head/repeated migration upgrades, one Layer 2 head and `m04_*` ownership in `tests/layer2/integration/cleaning_normalization/test_migrations.py`
- [X] T083 [P] [T] Verify tenant-first persistence, atomic unit/checkpoint/outbox commit, append-only replay and terminal projections in `tests/layer2/integration/cleaning_normalization/test_persistence.py`
- [X] T084 [P] [T] Verify staging checksum, orphan cleanup, pre-terminal invisibility, terminal visibility and production-local rejection in `tests/layer2/integration/cleaning_normalization/test_content_visibility.py`
- [X] T085 [P] [T] Verify M02/M03 adapter binding/cursor/checksum failures and policy assignment immutability in `tests/layer2/integration/cleaning_normalization/test_upstream_and_policy_adapters.py`
- [X] T086 [P] [T] Verify command/status serialization, retry/outbox acknowledgement and absence of bodies in transport payloads in `tests/layer2/integration/cleaning_normalization/test_messaging.py`
- [X] T087 [T] Fault-inject before/after staging, unit commit, checkpoint, seal and acknowledgement to prove exact resume in `tests/layer2/integration/cleaning_normalization/test_recovery.py`
- [X] T088 [T] Verify capability-gated composition, module-local worker registration and safe production configuration in `tests/layer2/integration/cleaning_normalization/test_composition.py`
- [X] T089 [P] [T] Prove organization/source/asset/policy/cursor isolation and non-disclosing foreign-identity failures in `tests/layer2/security/cleaning_normalization/test_organization_isolation.py`
- [X] T090 [P] [T] Seed raw/normalized/document/email/phone/secret canaries and prove exclusion from SQL, logs, audit, metrics, status and exceptions in `tests/layer2/security/cleaning_normalization/test_payload_and_secret_exclusion.py`
- [X] T091 [P] [T] Exercise count/byte/depth/text/event/observation/duplicate/deadline/expansion limits at limit−1/limit/limit+1 and the 99% deadline criterion in `tests/layer2/performance/cleaning_normalization/test_bounded_workload.py`
- [X] T092 [P] [T] Enforce framework-free domain, public-only upstream imports, no LLM/entity-resolution/Layer-3 writes and closed global activation in `tests/architecture/test_boundaries.py`
- [X] T093 [T] Prove deterministic local M02 raw-envelope and M03 extracted-document normalization through one sealed downstream reader in `tests/layer2/e2e/checkpoints/test_cp_l2_02_m04_boundary.py`
- [X] T094 [T] Prove crash/redelivery/lost-ack recovery, 100 deliveries and new-policy replay without over-promoting CP-L2-01/02 in `tests/layer2/e2e/checkpoints/test_cp_l2_02_m04_recovery.py`
- [X] T095 [T] Execute and reconcile every command and expected outcome in `specs/009-data-cleaning-normalization/quickstart.md`

**Checkpoint T1**: T073–T095 pass without counting skip/xfail. Contract, unit, migration, recovery, security, performance, architecture and local end-to-end evidence is available for review.

## Phase 7 — Evidence and traceability

- [X] T096 [E] Record exact commit/tree, environment, fixtures, policy/input checksums, commands, results, coverage, skips and remaining live blockers in `integration/layer2/evidence/l2-m04-data-cleaning-normalization-2026-10-28.md`
- [X] T097 [E] Update L2-M04 contract ownership/version/maturity and producer-consumer compatibility without describing DRAFT as published in `integration/layer2/contract-registry.md`
- [X] T098 [E] Update CP-L2-01 contribution and CP-L2-02 status conservatively from approved evidence only in `integration/layer2/checkpoints.md`
- [X] T099 [E] Map every BR/NFR/AC to completed code, tests and evidence and record any residual production/provider acceptance in `specs/009-data-cleaning-normalization/traceability.md`
- [X] T100 [E] Reconcile the cross-module Layer 2 dependency/evidence map and keep fixture-only claims distinct from live acceptance in `integration/layer2/traceability.md`

**Checkpoint E1**: T096–T100 are last. No checkpoint status changes without exact approved evidence, and no local fixture is represented as production acceptance.

## Dependencies

- T001–T003 define the design oracle. T004–T015 consume it; T016–T020 verify it. C1 blocks T021.
- T021–T022 are domain foundations; T023–T030 depend on their error/canonicalization semantics; T031 closes D1.
- T032/T033 implement independent owner-side resolver queries after C1 and D1; T034–T038 may proceed in parallel because they touch separate M04 port files; T039 closes the port boundary.
- T040–T042 may proceed in parallel after T039. T043 → T044 → T045 → T046 is the main command path; T047 depends on T043–T046; T048 depends on T046; T049 closes A1.
- T050–T054 may proceed in parallel after A1. T055–T056 depend on upstream/policy ports. T057 → T058 → T059 → T060 is the persistence chain; T061 depends on T057; T062 depends on the content port; T063 depends on T059–T060; T064 → T065 → T066 is the messaging chain; T067 closes I1.
- T068 depends on A1 and I1; T069 depends on T068; T070 depends on T069; T071 depends on T067 and T070; T072 closes S1.
- T073–T079 are parallel thematic unit suites after D1 and their concrete adapters. T080–T081 depend on A1. T082 depends on T058; T083 depends on T057–T060; T084 depends on T062; T085 depends on T055–T056; T086 depends on T064–T066; T087 depends on persistence/content/recovery; T088 depends on S1; T089–T092 depend on the corresponding implemented boundaries.
- T093 depends on T073–T092. T094 depends on T087 and T093. T095 depends on every required verification task. T096–T100 depend on T095 and run strictly last.

## Parallel opportunities

- After T003, the M02 and M03 owner resolver work T004/T005 is parallel; their producer-consumer tests T016/T017 are parallel after each resolver.
- After C1, T021/T022 can start in parallel; once common value/canonical semantics settle, duplicate logic T028 is independent of the mapping/lineage chain.
- After D1, owner resolver queries T032/T033, M04 port work T034–T038 and application support files T040–T042 are independent file-level work.
- After A1, adapter normalizers T051–T054, policy catalog T056, DB projections T061, local content T062 and serialization T064 touch different files and can proceed concurrently.
- After S1, thematic unit suites T073–T079, migration/persistence/content/adapter/messaging suites T082–T086 and security/performance/architecture suites T089–T092 can run concurrently when their named implementation dependencies are complete.

## Requirement coverage

| Requirement set | Implementation tasks | Verification/evidence tasks |
| --- | --- | --- |
| BR01–BR09, AC01, AC04–AC06, AC18–AC19 | T004–T015, T022–T024, T029–T048, T055–T066 | T016–T020, T073, T080–T088, T093–T100 |
| BR10–BR16, AC07–AC09 | T007–T008, T024–T026, T050–T052 | T075, T081, T093, T095–T100 |
| BR17–BR23, AC10–AC12 | T007–T008, T024–T026, T050, T053–T054 | T076, T081, T091, T093, T095–T100 |
| BR24–BR27, AC03 | T008, T024–T026 | T018–T019, T074, T081, T093, T095–T100 |
| BR28–BR33, AC02, AC13 | T008–T011, T022, T024–T027, T045–T046 | T018–T019, T073–T078, T081, T093, T095–T100 |
| BR34–BR37, AC15–AC16 | T005, T008, T011, T024–T027, T045, T055 | T017–T019, T078, T085, T093, T095–T100 |
| BR38–BR46, AC14, AC17, AC20 | T010, T023, T026–T030, T042–T048, T056–T071 | T077–T081, T086–T094, T095–T100 |
| NFR01–NFR04 | T006–T015, T022–T024, T032–T048, T057–T071 | T016–T020, T073, T089–T090, T092–T100 |
| NFR05–NFR08 | T007, T029–T030, T035–T037, T043–T047, T057–T071 | T080–T091, T093–T100 |
| NFR09–NFR12 | T006–T015, T021, T027, T038, T042, T057–T071 | T016–T020, T078, T086, T089–T100 |

## Done when

- [X] Every task has a unique sequential ID, one architecture label, an action and at least one exact path.
- [X] Contract checkpoint C1 passes before domain/application implementation is accepted.
- [X] Ports precede adapters; migration precedes dependent integration tests; evidence runs last.
- [X] Every BR, NFR and AC maps to implementation, verification and evidence tasks.
- [X] No skipped/xfail test, DRAFT contract, local fixture or synthetic adapter is counted as published/live acceptance.
- [X] CP-L2-01 and CP-L2-02 retain their honest status unless exact approved evidence independently satisfies every gate.
