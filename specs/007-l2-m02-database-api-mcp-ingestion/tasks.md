---
description: "Dependency-ordered implementation tasks for L2-M02 Database, API & MCP Ingestion"
---

# Tasks: L2-M02 — Database, API & MCP Ingestion

**Input**: `spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/`, `quickstart.md`,
`traceability.md`, and `.specify/memory/constitution.md`.  
**Owner**: Layer 2 / L2-M02 (`data_platform.layer2.database_api_mcp_ingestion`).
**Rule**: Execute by architecture dependency. MongoDB Atlas is the only MVP live provider. M02
never normalizes data, imports cross-module internals, queries Layer 1/M01 tables, writes Layer 3,
or treats protocol/local fixtures as production acceptance.

## Format

`- [ ] T001 [P?] [C|D|A|I|S|T|E] Action with exact file path`

Labels: Contract, Domain, Application/Ports, Infrastructure/Adapters, Surface, Tests, Evidence.
`[P]` means the task can run in parallel only after its listed prerequisites are complete.

## Phase 1 — Contract and owner-convergence checkpoint

- [x] T001 [C] Record the breaking cursor/checksum/current-authorization decision and v1 compatibility disposition for the Layer 1 structured reader in `integration/layer1/adr/ADR-L1-L2-002-mongodb-structured-reader.md` [L2-M02-BR03, L2-M02-BR06–L2-M02-BR11, L2-M02-NFR10]
- [x] T002 [C] Define the owner-versioned keyset cursor, count/byte-bounded request, BSON-safe structured batch, provider observation and safe error contracts in `src/data_platform/layer1/contracts/v1/asset_read.py` without exposing credentials or provider SDK types [L2-M02-BR02–L2-M02-BR11, L2-M02-BR21, L2-M02-BR23]
- [x] T003 [C] Export only the reviewed Layer 1 structured-reader public types and preserve the existing file-reader boundary in `src/data_platform/layer1/contracts/v1/__init__.py` [L2-M02-BR06]
- [x] T004 [C] Add the reviewed Layer 1 structured-reader schema with bound cursor, observation mode, count/byte limits and BSON-safe record shape in `specs/003-l1-m03-validation-discovery/contracts/asset-read-boundary-v2.schema.json` [L2-M02-BR07–L2-M02-BR14, L2-M02-NFR10]
- [x] T005 [P] [C] Add canonical first-page, resumed-page, EOF, revoked-reference and oversized-page producer examples in `specs/003-l1-m03-validation-discovery/contracts/examples/asset-read-boundary-v2.json` [L2-M02-BR03–L2-M02-BR11, L2-M02-BR21, L2-M02-BR23]
- [x] T006 [C] Add an M01 retry-command fixture that carries the last committed M02 checkpoint while preserving semantic effect key and using a higher fence in `specs/006-l2-m01-processing-orchestrator/contracts/examples/processing-step-command-m02-resume-v1.json` [L2-M02-BR18–L2-M02-BR21, L2-M02-NFR04–L2-M02-NFR05]
- [x] T007 [C] Implement strict v1 source-binding, provider-observation, digest and tagged BSON public value models in `src/data_platform/layer2/database_api_mcp_ingestion/public/v1/common.py` [L2-M02-BR02, L2-M02-BR11–L2-M02-BR17]
- [x] T008 [P] [C] Implement `RawEnvelopeV1`, `RawEnvelopeBatchReferenceV1` and immutable artifact-binding validators in `src/data_platform/layer2/database_api_mcp_ingestion/public/v1/envelopes.py` [L2-M02-BR11–L2-M02-BR17, L2-M02-BR24, L2-M02-NFR02–L2-M02-NFR03]
- [x] T009 [P] [C] Implement `IngestionCheckpointV1` with source/manifest/asset/policy/order binding and monotonic-chain validation in `src/data_platform/layer2/database_api_mcp_ingestion/public/v1/checkpoints.py` [L2-M02-BR10, L2-M02-BR18–L2-M02-BR21]
- [x] T010 [P] [C] Implement `SchemaDriftObservationV1` with bounded safe paths/type signatures and no raw values in `src/data_platform/layer2/database_api_mcp_ingestion/public/v1/drift.py` [L2-M02-BR22, L2-M02-NFR02]
- [x] T011 [P] [C] Implement `RawEnvelopeBatchReadRequestV1`, batch receipt and `RawEnvelopeBatchReaderV1` public protocol in `src/data_platform/layer2/database_api_mcp_ingestion/public/v1/reader.py` [L2-M02-BR18, L2-M02-BR24, L2-M02-NFR01]
- [x] T012 [C] Register supported M02 versions, BSON tags, algorithms, observation modes, drift classes, limits, states and stable reason codes in `src/data_platform/layer2/database_api_mcp_ingestion/public/v1/registry.py` [L2-M02-BR07–L2-M02-BR14, L2-M02-BR23, L2-M02-NFR10]
- [x] T013 [C] Export only reviewed M02 v1 contracts without domain, ORM, content-adapter or provider types in `src/data_platform/layer2/database_api_mcp_ingestion/public/v1/__init__.py` [L2-M02-AC14–L2-M02-AC15]
- [x] T014 [C] Re-export the reviewed v1 surface through `src/data_platform/layer2/database_api_mcp_ingestion/public/__init__.py` without cross-module implementation leakage [L2-M02-AC14–L2-M02-AC15]
- [x] T015 [C] Extend reviewed schema/example generation and runtime drift validation for every M02 public model plus the owner-converged Layer 1 reader in `scripts/verify_contracts.py` [L2-M02-NFR10]
- [x] T016 [P] [T] Add Draft 2020-12/Pydantic parity, recursive BSON-tag, unknown-field/major, checksum and prohibited-payload tests in `tests/layer2/contract/database_api_mcp_ingestion/test_public_contracts.py` [L2-M02-BR12–L2-M02-BR17, L2-M02-NFR02–L2-M02-NFR03, L2-M02-AC04–L2-M02-AC05, L2-M02-AC13]
- [x] T017 [P] [T] Add Layer 1 producer/M02 consumer fixtures for keyset pages, bounds, observation, current authorization, stale cursors and lossless BSON in `tests/layer2/contract/database_api_mcp_ingestion/test_layer1_reader_compatibility.py` [L2-M02-BR02–L2-M02-BR14, L2-M02-BR21, L2-M02-AC01–L2-M02-AC05, L2-M02-AC09]
- [x] T018 [P] [T] Add M01 initial/recovery command consumption and M02 reference-only status production tests in `tests/layer2/contract/database_api_mcp_ingestion/test_m01_command_status_compatibility.py` [L2-M02-BR01–L2-M02-BR03, L2-M02-BR18–L2-M02-BR21, L2-M02-BR24, L2-M02-AC07–L2-M02-AC08, L2-M02-AC15]
- [x] T019 [P] [T] Add a deterministic M04 protocol consumer that retrieves committed envelopes only through `RawEnvelopeBatchReaderV1` in `tests/layer2/fixtures/database_api_mcp_ingestion/m04_protocol_consumer.py` [L2-M02-BR24, L2-M02-AC06, L2-M02-AC15]
- [x] T020 [C] Register Layer 1 and M02 DRAFT producer/consumer directions, versioning and blocker maturity without promoting CP-L2-01 in `integration/layer2/contract-registry.md` [L2-M02-NFR10]

**Contract checkpoint**: T001–T020 are reviewed and machine-verifiable. The Layer 1 contract has
one owner-versioned representation; M01 recovery carries a checkpoint; M02 schemas reject raw
content in orchestration messages. This checkpoint blocks all M02 domain/application work. The
Layer 1 adapter implementation and live acceptance remain later gates.

## Phase 2 — Framework-free domain

- [x] T021 [D] Implement immutable tagged BSON value types and the exact MVP allowlist without PyMongo/Pydantic dependencies in `src/data_platform/layer2/database_api_mcp_ingestion/domain/bson_values.py` [L2-M02-BR12–L2-M02-BR15]
- [x] T022 [D] Implement ordered-document retention, recursively key-sorted checksum views and canonical batch serialization in `src/data_platform/layer2/database_api_mcp_ingestion/domain/canonicalization.py` [L2-M02-BR13–L2-M02-BR16]
- [x] T023 [P] [D] Implement domain-separated record, body, semantic-batch, batch, cursor, binding, content and deterministic status identity algorithms in `src/data_platform/layer2/database_api_mcp_ingestion/domain/identifiers.py` [L2-M02-BR10–L2-M02-BR18]
- [x] T024 [P] [D] Implement fail-closed workflow/source/reference/asset/adapter/provider/checkpoint binding values in `src/data_platform/layer2/database_api_mcp_ingestion/domain/bindings.py` [L2-M02-BR01–L2-M02-BR06, L2-M02-BR10, L2-M02-BR20–L2-M02-BR21]
- [x] T025 [P] [D] Implement immutable ingestion/read policy with `_id` keyset ordering, empty filter, full projection and all record/byte/deadline budgets in `src/data_platform/layer2/database_api_mcp_ingestion/domain/policy.py` [L2-M02-BR07–L2-M02-BR09, L2-M02-NFR06–L2-M02-NFR07]
- [x] T026 [D] Implement complete-page, record-index and batch-receipt invariants including partial/oversize/source-mutation rejection in `src/data_platform/layer2/database_api_mcp_ingestion/domain/batches.py` [L2-M02-BR08, L2-M02-BR11, L2-M02-BR14–L2-M02-BR19, L2-M02-BR23]
- [x] T027 [P] [D] Implement immutable checkpoint chains, EOF semantics, stale/cross-binding detection and no-silent-restart rules in `src/data_platform/layer2/database_api_mcp_ingestion/domain/checkpoints.py` [L2-M02-BR10, L2-M02-BR18–L2-M02-BR21]
- [x] T028 [P] [D] Implement bounded field/type signature comparison and all four non-mutating drift observation classes in `src/data_platform/layer2/database_api_mcp_ingestion/domain/drift.py` [L2-M02-BR22, L2-M02-AC11]
- [x] T029 [D] Implement `IngestionSession` state transitions, revision/fencing guards, budgets, terminal outcomes and resume rules in `src/data_platform/layer2/database_api_mcp_ingestion/domain/sessions.py` [L2-M02-BR01, L2-M02-BR18–L2-M02-BR23, L2-M02-NFR04–L2-M02-NFR05]
- [x] T030 [P] [D] Implement safe read observations and append-only ingestion decisions with complete correlation/source/policy lineage in `src/data_platform/layer2/database_api_mcp_ingestion/domain/observations.py` [L2-M02-BR11, L2-M02-BR22, L2-M02-NFR08]
- [x] T031 [P] [D] Define stable retryable, permission, cursor, reference, source, payload, BSON, partial, conflict and budget/deadline domain errors in `src/data_platform/layer2/database_api_mcp_ingestion/domain/errors.py` [L2-M02-BR23, L2-M02-AC12]
- [x] T032 [D] Export only framework-free M02 domain types in `src/data_platform/layer2/database_api_mcp_ingestion/domain/__init__.py` [L2-M02-AC14]

**Domain checkpoint**: T021–T032 encode all BSON, identity, binding, drift, checkpoint and state
invariants without Pydantic, FastAPI, SQLAlchemy, Celery, PyMongo or cross-module internals. This
checkpoint blocks T033.

## Phase 3 — Application and ports

- [x] T033 [A] Define the Layer 1 structured-page request/result port using only versioned public contract values in `src/data_platform/layer2/database_api_mcp_ingestion/ports/asset_reader.py` [L2-M02-BR02–L2-M02-BR11, L2-M02-BR21]
- [x] T034 [P] [A] Define tenant-scoped command/session/batch/index/checkpoint/observation/drift/outbox repositories and atomic unit-of-work protocols in `src/data_platform/layer2/database_api_mcp_ingestion/ports/persistence.py` [L2-M02-BR18–L2-M02-BR23, L2-M02-NFR01, L2-M02-NFR04–L2-M02-NFR05]
- [x] T035 [P] [A] Define immutable stage/open/delete-orphan content ports with content-addressed identities and no Layer 3 dependency in `src/data_platform/layer2/database_api_mcp_ingestion/ports/raw_content.py` [L2-M02-BR18–L2-M02-BR19, L2-M02-BR24, L2-M02-AC15]
- [x] T036 [P] [A] Define strict command/status transport and durable outbox publication protocols without broker/provider types in `src/data_platform/layer2/database_api_mcp_ingestion/ports/messaging.py` [L2-M02-BR18–L2-M02-BR19, L2-M02-BR24, L2-M02-NFR02]
- [x] T037 [P] [A] Define versioned ingestion-policy resolution, clock, ID generation and provider-observation protocols in `src/data_platform/layer2/database_api_mcp_ingestion/ports/runtime.py` [L2-M02-BR07–L2-M02-BR11, L2-M02-NFR06–L2-M02-NFR08]
- [x] T038 [P] [A] Define redacted decision/evidence/audit sink protocols that accept safe metadata only in `src/data_platform/layer2/database_api_mcp_ingestion/ports/audit.py` [L2-M02-BR22–L2-M02-BR23, L2-M02-NFR02, L2-M02-NFR08]
- [x] T039 [A] Export the complete M02 port surface without adapter, ORM, broker, PyMongo or Layer 3 implementations in `src/data_platform/layer2/database_api_mcp_ingestion/ports/__init__.py` [L2-M02-AC14–L2-M02-AC15]
- [x] T040 [A] Define internal identity/reference-only application commands, results and page models in `src/data_platform/layer2/database_api_mcp_ingestion/application/models.py` [L2-M02-BR01, L2-M02-BR18–L2-M02-BR24, L2-M02-NFR02]
- [x] T041 [P] [A] Implement uniform tenant authorization and non-disclosing foreign-identity behavior in `src/data_platform/layer2/database_api_mcp_ingestion/application/authorization.py` [L2-M02-NFR01]
- [x] T042 [A] Implement transactional M01 command consumption, digest/semantic dedupe, binding validation and session create/resume in `src/data_platform/layer2/database_api_mcp_ingestion/application/commands/consume_step.py` [L2-M02-BR01–L2-M02-BR06, L2-M02-BR10, L2-M02-BR18, L2-M02-AC02, L2-M02-AC07]
- [x] T043 [A] Implement one-page ingestion orchestration against ports: authorize/read, validate page, encode BSON, derive identities, detect drift, stage content and request atomic commit in `src/data_platform/layer2/database_api_mcp_ingestion/application/commands/ingest_next_batch.py` [L2-M02-BR03–L2-M02-BR23, L2-M02-AC01–L2-M02-AC12]
- [x] T044 [A] Implement staged-content/SQL receipt/checkpoint/outbox commit orchestration with fencing and prior-receipt reuse in `src/data_platform/layer2/database_api_mcp_ingestion/application/commands/commit_batch.py` [L2-M02-BR18–L2-M02-BR19, L2-M02-BR24, L2-M02-NFR04–L2-M02-NFR05]
- [x] T045 [A] Implement recovery from last committed checkpoint, orphan stage reconciliation and M01 deadline/budget/reference guards in `src/data_platform/layer2/database_api_mcp_ingestion/application/commands/recover_ingestion.py` [L2-M02-BR18–L2-M02-BR23, L2-M02-AC03, L2-M02-AC07–L2-M02-AC10]
- [x] T046 [P] [A] Implement safe error-to-`ProcessingStepStatusV1` mapping with reference-only checkpoint/artifact/evidence fields in `src/data_platform/layer2/database_api_mcp_ingestion/application/status.py` [L2-M02-BR21–L2-M02-BR24, L2-M02-AC12–L2-M02-AC13, L2-M02-AC15]
- [x] T047 [A] Implement authorized committed-batch retrieval through the M02 reader port without exposing ORM/content locations in `src/data_platform/layer2/database_api_mcp_ingestion/application/queries/read_raw_batch.py` [L2-M02-BR24, L2-M02-NFR01–L2-M02-NFR03, L2-M02-AC06, L2-M02-AC15]
- [x] T048 [A] Export M02 use cases and application models without importing infrastructure adapters in `src/data_platform/layer2/database_api_mcp_ingestion/application/__init__.py` [L2-M02-AC14–L2-M02-AC15]

**Application checkpoint**: T033–T048 depend only on domain, M02/M01/Layer 1 public contracts and
ports. There is no Layer 1/M01 table/repository port, MongoDB SDK dependency or Layer 3 writer.
This checkpoint blocks T049.

## Phase 4 — Infrastructure and adapters

- [x] T049 [I] Replace Layer 1 MongoDB offset reads with simple-collation `_id` keyset reads, raw-BSON byte accounting, provider observation and complete-page failure semantics in `src/data_platform/layer1/connector_adapters/infrastructure/asset_readers.py` [L2-M02-BR04, L2-M02-BR07–L2-M02-BR14, L2-M02-BR23, L2-M02-AC01, L2-M02-AC04–L2-M02-AC05, L2-M02-AC09, L2-M02-AC12]
- [x] T050 [I] Implement current reference/capability/published-scope authorization on every structured read inside the Layer 1 owner boundary in `src/data_platform/layer1/connector_adapters/infrastructure/current_asset_authorization.py` [L2-M02-BR02–L2-M02-BR06, L2-M02-BR21, L2-M02-AC01–L2-M02-AC03]
- [x] T051 [I] Update M01 retry/recovery dispatch to attach the latest committed M02 checkpoint while preserving effect key and incrementing fence in `src/data_platform/layer2/processing_workflow/application/commands/dispatch_ready_steps.py` [L2-M02-BR18–L2-M02-BR21, L2-M02-AC07–L2-M02-AC10]
- [x] T052 [I] Implement PyMongo-to-framework-free tagged BSON conversion, duplicate-key detection and exact bit/byte extraction in `src/data_platform/layer2/database_api_mcp_ingestion/infrastructure/bson_codec.py` [L2-M02-BR12–L2-M02-BR15, L2-M02-AC04–L2-M02-AC05]
- [x] T053 [I] Implement the M02 adapter over the owner-converged Layer 1 public structured-reader port with no internal imports in `src/data_platform/layer2/database_api_mcp_ingestion/infrastructure/layer1_reader.py` [L2-M02-BR02–L2-M02-BR11, L2-M02-BR21, L2-M02-AC01–L2-M02-AC03, L2-M02-AC09]
- [x] T054 [I] Define SQLAlchemy metadata for every tenant-bound `layer2_processing.m02_*` entity without raw-document/secret columns in `src/data_platform/layer2/database_api_mcp_ingestion/infrastructure/db/models.py` [L2-M02-BR18–L2-M02-BR24, L2-M02-NFR01–L2-M02-NFR05]
- [x] T055 [I] Implement tenant-first repositories, semantic uniqueness, immutable receipt/checkpoint enforcement, session CAS/fencing and append-only observations in `src/data_platform/layer2/database_api_mcp_ingestion/infrastructure/db/repositories.py` [L2-M02-BR18–L2-M02-BR23, L2-M02-NFR01, L2-M02-NFR04–L2-M02-NFR05]
- [x] T056 [I] Implement SQL unit-of-work boundaries that atomically commit receipt/index/observations/checkpoint/session/outbox visibility in `src/data_platform/layer2/database_api_mcp_ingestion/infrastructure/db/unit_of_work.py` [L2-M02-BR18–L2-M02-BR19, L2-M02-BR24, L2-M02-NFR04–L2-M02-NFR05]
- [x] T057 [P] [I] Implement bounded tenant-scoped committed-batch and checkpoint projections that return public values, never ORM rows in `src/data_platform/layer2/database_api_mcp_ingestion/infrastructure/db/projections.py` [L2-M02-BR24, L2-M02-NFR01–L2-M02-NFR02]
- [x] T058 [I] Export M02-owned database metadata/adapters for module-local composition only in `src/data_platform/layer2/database_api_mcp_ingestion/infrastructure/db/__init__.py` [L2-M02-AC14–L2-M02-AC15]
- [x] T059 [I] Create forward revision `l2m02_0001_nosql_ingestion` after `l2m01_0001` with only tenant-first `m02_*` objects, immutable constraints and worker indexes in `migrations/layer2/versions/l2m02_0001_nosql_ingestion.py` [L2-M02-BR18–L2-M02-BR24, L2-M02-NFR01, L2-M02-NFR04–L2-M02-NFR05]
- [x] T060 [I] Register M02-owned metadata with the independent Layer 2 Alembic environment while preserving one deterministic head/version table in `migrations/layer2/env.py` [L2-M02-AC14–L2-M02-AC15]
- [x] T061 [I] Implement the development-only content-addressed local M02 store with atomic stage/open, checksum verification and no Layer 3 claims in `src/data_platform/layer2/database_api_mcp_ingestion/infrastructure/content/local.py` [L2-M02-BR18–L2-M02-BR19, L2-M02-BR24, L2-M02-NFR04–L2-M02-NFR05]
- [x] T062 [I] Export content adapters behind the M02 raw-content port and reject local adapter use in production profiles in `src/data_platform/layer2/database_api_mcp_ingestion/infrastructure/content/__init__.py` [L2-M02-BR24, L2-M02-AC15]
- [x] T063 [P] [I] Implement strict M01 command/status JSON serialization with unknown-major and prohibited raw/secret field rejection in `src/data_platform/layer2/database_api_mcp_ingestion/infrastructure/messaging/serialization.py` [L2-M02-BR01, L2-M02-BR24, L2-M02-NFR02–L2-M02-NFR03]
- [x] T064 [I] Implement command consumer and reference-only status outbox adapters over the existing at-least-once transport in `src/data_platform/layer2/database_api_mcp_ingestion/infrastructure/messaging/adapters.py` [L2-M02-BR18–L2-M02-BR19, L2-M02-BR24, L2-M02-NFR04]
- [x] T065 [I] Implement bounded outbox claiming, publish retry, acknowledgement and abandonment without raw-content serialization in `src/data_platform/layer2/database_api_mcp_ingestion/infrastructure/messaging/dispatcher.py` [L2-M02-BR18–L2-M02-BR19, L2-M02-BR23–L2-M02-BR24]
- [x] T066 [I] Export messaging adapters without broker clients or payload-bearing types in `src/data_platform/layer2/database_api_mcp_ingestion/infrastructure/messaging/__init__.py` [L2-M02-NFR02, L2-M02-AC15]
- [x] T067 [P] [I] Implement immutable version/checksum policy lookup with planned record/byte/time/drift defaults in `src/data_platform/layer2/database_api_mcp_ingestion/infrastructure/policy_catalog.py` [L2-M02-BR07–L2-M02-BR09, L2-M02-BR22–L2-M02-BR23, L2-M02-NFR06–L2-M02-NFR07]
- [x] T068 [P] [I] Implement bounded session recovery and invisible-orphan cleanup scanners through M02 ports in `src/data_platform/layer2/database_api_mcp_ingestion/infrastructure/recovery.py` [L2-M02-BR18–L2-M02-BR23, L2-M02-NFR04–L2-M02-NFR05]
- [x] T069 [I] Export only M02 infrastructure entrypoints required by module-local composition in `src/data_platform/layer2/database_api_mcp_ingestion/infrastructure/__init__.py` [L2-M02-AC14–L2-M02-AC15]

**Infrastructure checkpoint**: T049–T069 are complete only after owner-converged Layer 1/M01
adapters, M02 persistence/content/messaging adapters and the migration pass their relevant tests.
The local content adapter remains development-only and cannot support a production claim.

## Phase 5 — Worker and composition surfaces

- [x] T070 [S] Implement module-local command, next-batch, recovery, outbox and orphan-cleanup worker entrypoints using application use cases only in `src/data_platform/layer2/database_api_mcp_ingestion/workers/tasks.py` [L2-M02-BR18–L2-M02-BR24, L2-M02-NFR04–L2-M02-NFR07]
- [x] T071 [S] Define explicit M02 queue/consumer registration that is inert unless owner-contract and M02 runtime capabilities are enabled in `src/data_platform/layer2/database_api_mcp_ingestion/workers/registration.py` [L2-M02-AC14–L2-M02-AC15]
- [x] T072 [S] Export worker registration without side-effectful global mounting in `src/data_platform/layer2/database_api_mcp_ingestion/workers/__init__.py` [L2-M02-AC14–L2-M02-AC15]
- [x] T073 [S] Build the M02 module composition root from ports/adapters with explicit contract, checkpoint and local-versus-production content gates in `src/data_platform/layer2/database_api_mcp_ingestion/composition.py` [L2-M02-NFR09, L2-M02-AC14–L2-M02-AC15]
- [x] T074 [S] Extend Layer 2 composition with an opt-in M02 field while keeping `business_runtime_mounted=False` and global bootstrap closed in `src/data_platform/layer2/composition.py` [L2-M02-AC14–L2-M02-AC15]
- [x] T075 [S] Export the reviewed M02 surface without adapter side effects in `src/data_platform/layer2/database_api_mcp_ingestion/__init__.py` [L2-M02-AC14–L2-M02-AC15]
- [x] T076 [S] Document implemented/deferred surfaces, Atlas-only MVP, local-content limitation and closed global gate in `src/data_platform/layer2/database_api_mcp_ingestion/README.md` [L2-M02-NFR09–L2-M02-NFR10]

**Surface checkpoint**: module-local composition may be constructed for tests, but no task adds
M02 workers/consumers/migrations to global bootstrap before explicit CP-L2-01 approval.

## Phase 6 — Verification

- [x] T077 [P] [T] Add golden vectors for every supported BSON type, exact bits/bytes, recursive key ordering, arrays and rejected Code/deprecated/malformed/duplicate-key values in `tests/layer2/unit/database_api_mcp_ingestion/test_bson_values.py` [L2-M02-BR12–L2-M02-BR16, L2-M02-AC04–L2-M02-AC05]
- [x] T078 [P] [T] Add record/body/batch/content/status/checkpoint identity vectors, binding variations and collision/source-mutation tests in `tests/layer2/unit/database_api_mcp_ingestion/test_identifiers.py` [L2-M02-BR10–L2-M02-BR19, L2-M02-AC05–L2-M02-AC09]
- [x] T079 [P] [T] Add complete command/source/reference/asset/adapter/provider/checkpoint validation matrix in `tests/layer2/unit/database_api_mcp_ingestion/test_bindings.py` [L2-M02-BR01–L2-M02-BR06, L2-M02-BR10, L2-M02-BR20–L2-M02-BR21, L2-M02-AC01–L2-M02-AC03, L2-M02-AC09–L2-M02-AC10]
- [x] T080 [P] [T] Add batch count/raw/canonical byte, partial-page, mutation, full-projection and empty-filter policy tests in `tests/layer2/unit/database_api_mcp_ingestion/test_batches.py` [L2-M02-BR07–L2-M02-BR09, L2-M02-BR14–L2-M02-BR17, L2-M02-BR23, L2-M02-AC04–L2-M02-AC05, L2-M02-AC12]
- [x] T081 [P] [T] Add field-added/removed/type-changed/mixed-shape, bounded overflow and unchanged-raw drift tests in `tests/layer2/unit/database_api_mcp_ingestion/test_drift.py` [L2-M02-BR22, L2-M02-AC11]
- [x] T082 [P] [T] Add exhaustive legal/illegal/terminal session transitions, revision/fencing, deadline/budget and checkpoint-chain tests in `tests/layer2/unit/database_api_mcp_ingestion/test_sessions.py` [L2-M02-BR18–L2-M02-BR23]
- [x] T083 [P] [T] Add 100-delivery command/semantic dedupe, same-ID/different-digest and wrong-tenant application tests in `tests/layer2/unit/database_api_mcp_ingestion/test_consume_step.py` [L2-M02-BR01–L2-M02-BR06, L2-M02-BR18, L2-M02-NFR01, L2-M02-AC02, L2-M02-AC07]
- [x] T084 [P] [T] Add successful page, EOF, retryable/non-retryable/revoked/stale/oversize/BSON/partial and prior-receipt application tests in `tests/layer2/unit/database_api_mcp_ingestion/test_ingest_next_batch.py` [L2-M02-BR03–L2-M02-BR24, L2-M02-AC01–L2-M02-AC12]
- [x] T085 [T] Add fresh/repeated upgrade, exact `l2m02_0001` head, prior-head upgrade, object ownership, unknown-head rejection and forward-rollback preservation tests in `tests/layer2/integration/database_api_mcp_ingestion/test_migrations.py` [L2-M02-NFR05]
- [x] T086 [P] [T] Add PostgreSQL tenant uniqueness, semantic conflicts, session CAS/fencing, immutable receipt/checkpoint, atomic outbox and raw-column exclusion tests in `tests/layer2/integration/database_api_mcp_ingestion/test_persistence.py` [L2-M02-BR18–L2-M02-BR24, L2-M02-NFR01–L2-M02-NFR05, L2-M02-AC07–L2-M02-AC08, L2-M02-AC13]
- [x] T087 [P] [T] Add content stage/reuse/checksum, committed-only visibility, missing/corrupt content and bounded orphan-cleanup tests in `tests/layer2/integration/database_api_mcp_ingestion/test_content_visibility.py` [L2-M02-BR18–L2-M02-BR19, L2-M02-BR24, L2-M02-NFR04–L2-M02-NFR05]
- [x] T088 [P] [T] Add Layer 1 keyset traversal, single `_id` type, exact scope, current authorization, observation and count/byte-bound adapter tests in `tests/layer1/contract/test_l1_l2_contract_bridge.py` [L2-M02-BR02–L2-M02-BR14, L2-M02-BR21, L2-M02-AC01–L2-M02-AC05, L2-M02-AC09, L2-M02-AC12]
- [x] T089 [P] [T] Add M01 recovery command checkpoint/fence/effect-key continuity tests in `tests/layer2/integration/processing_workflow/test_m02_checkpoint_recovery.py` [L2-M02-BR18–L2-M02-BR21, L2-M02-AC07–L2-M02-AC10]
- [x] T090 [P] [T] Add status outbox redelivery, lost acknowledgement, bounded retry, prohibited content and deterministic status identity tests in `tests/layer2/integration/database_api_mcp_ingestion/test_messaging.py` [L2-M02-BR18–L2-M02-BR19, L2-M02-BR23–L2-M02-BR24, L2-M02-NFR02–L2-M02-NFR04]
- [x] T091 [P] [T] Add module-local capability, dependency injection, local/production content-profile and no-global-bootstrap-mount tests in `tests/layer2/integration/database_api_mcp_ingestion/test_composition.py` [L2-M02-NFR09, L2-M02-AC14–L2-M02-AC15]
- [x] T092 [T] Expand the gold MongoDB corpus with all supported BSON types, declared `_id` type, checksums, drift cases, oversize descriptors and no sensitive data in `integration/layer2/fixtures/gold-v1/mongodb-documents-v2.json` [L2-M02-BR12–L2-M02-BR17, L2-M02-BR22, L2-M02-AC04–L2-M02-AC05, L2-M02-AC11]
- [x] T093 [T] Add CP-L2-01 local M01→M02→reference-only M04 protocol scenarios for customers/orders/tickets, exact collection, provenance, drift and 100 redeliveries in `tests/layer2/e2e/checkpoints/test_cp_l2_01_m02_local.py` [L2-M02-AC01–L2-M02-AC07, L2-M02-AC10–L2-M02-AC11, L2-M02-AC15]
- [x] T094 [T] Add crash injection before stage, after stage/before SQL, during SQL, after SQL/before publish and after publish/before ack with zero duplicate effects in `tests/layer2/e2e/checkpoints/test_cp_l2_01_m02_recovery.py` [L2-M02-BR18–L2-M02-BR19, L2-M02-NFR04–L2-M02-NFR05, L2-M02-AC07–L2-M02-AC08]
- [x] T095 [T] Add explicitly gated live Atlas exact-collection, multi-page keyset, controlled mutation, between-page revoke, permission, timeout and restart-resume acceptance in `tests/layer2/integration/database_api_mcp_ingestion/test_atlas_acceptance.py` [L2-M02-BR03–L2-M02-BR11, L2-M02-BR20–L2-M02-BR23, L2-M02-NFR07, L2-M02-NFR09, L2-M02-AC01, L2-M02-AC03, L2-M02-AC09–L2-M02-AC12]
- [x] T096 [P] [T] Add cross-organization command/read/checkpoint/status denial and non-disclosing error tests in `tests/layer2/security/database_api_mcp_ingestion/test_organization_isolation.py` [L2-M02-NFR01, L2-M02-AC02]
- [x] T097 [P] [T] Add raw-document, credential and Atlas-URI canaries across SQL metadata, broker/status, logs, metrics, audit, errors and public projections in `tests/layer2/security/database_api_mcp_ingestion/test_payload_and_secret_exclusion.py` [L2-M02-BR05, L2-M02-BR24, L2-M02-NFR02–L2-M02-NFR03, L2-M02-AC13, L2-M02-AC15]
- [x] T098 [P] [T] Add 500/1,000-record, 8/16 MiB raw, 24 MiB envelope, 32 MiB batch, 30-second p99 and bounded-memory/worker-claim tests in `tests/layer2/performance/database_api_mcp_ingestion/test_bounded_workload.py` [L2-M02-BR08, L2-M02-NFR06–L2-M02-NFR07]
- [x] T099 [P] [T] Extend architecture assertions for framework-free M02 domain/application, infrastructure-only PyMongo, public-only cross-module imports, no Layer 3 port/SQL and closed global bootstrap in `tests/architecture/test_boundaries.py` [L2-M02-BR06, L2-M02-BR24, L2-M02-AC14–L2-M02-AC15]
- [x] T100 [T] Run every command in `specs/007-l2-m02-database-api-mcp-ingestion/quickstart.md`, repository coverage, Ruff, mypy, contract/architecture checks and `git diff --check`, recording failures, warnings, skips and xfails without weakening gates [L2-M02-NFR07, L2-M02-NFR09–L2-M02-NFR10]

**Verification checkpoint**: T077–T100 pass without counting skip/xfail as evidence. Repository
coverage remains at least 85%; M02 domain/application branch coverage is at least 90%. A skipped or
failed live Atlas test keeps CP-L2-01 non-PASS.

## Phase 7 — Traceability and evidence

- [x] T101 [E] Replace planned targets with implemented paths, task/test identifiers and actual status for every BR/NFR/AC in `specs/007-l2-m02-database-api-mcp-ingestion/traceability.md` [L2-M02-BR01–L2-M02-BR24, L2-M02-NFR01–L2-M02-NFR10, L2-M02-AC01–L2-M02-AC15]
- [x] T102 [E] Record the Layer 1 reader compatibility decision, producer tests, current-authorization behavior and remaining live limitations in `integration/layer1/evidence/l1-l2-mongodb-structured-reader-2026-10-26.md` [L2-M02-BR03–L2-M02-BR14, L2-M02-BR21]
- [x] T103 [E] Record the M01 checkpoint-redelivery compatibility result without changing M01 completion claims in `integration/layer2/evidence/cp-l2-01-m01-m02-checkpoint-2026-10-26.md` [L2-M02-BR18–L2-M02-BR21]
- [x] T104 [E] Record exact commit, branch/tree, environment, migration heads, contract/gold fixture checksums, Atlas safe scope, commands/results, coverage, warnings/skips/xfails and remaining acceptance in `integration/layer2/evidence/cp-l2-01-m02-nosql-ingestion-2026-10-26.md` [L2-M02-NFR07–L2-M02-NFR10]
- [x] T105 [E] Update Layer 1 and Layer 2 contract maturity only to the level proven by producer/consumer/live evidence in `integration/layer1/contract-registry.md` and `integration/layer2/contract-registry.md` [L2-M02-NFR10]
- [x] T106 [E] Add M02 requirement/test/evidence links and preserve the distinction between M02 ingestion and M04 normalization correctness in `integration/layer2/traceability.md` [L2-M02-BR24, L2-M02-AC15]
- [x] T107 [E] Update the M01→M02→M04 dependency and public-reader/content ownership edges in `integration/layer2/dependency-graph.md` [L2-M02-BR06, L2-M02-BR24, L2-M02-AC14–L2-M02-AC15]
- [x] T108 [E] Update CP-L2-01 strictly from T102–T104 evidence and keep later checkpoints pending in `integration/layer2/checkpoints.md` [L2-M02-NFR09–L2-M02-NFR10]
- [x] T109 [E] Reconcile implemented/deferred items, live Atlas prerequisites and activation/rollback commands without global runtime wiring in `specs/007-l2-m02-database-api-mcp-ingestion/quickstart.md` [L2-M02-NFR09]

**Evidence checkpoint**: evidence is last. CP-L2-01 may become PASS only when owner-contract,
PostgreSQL, real transport, live Atlas exact-scope/revocation, recovery and security evidence all
pass. Local content/M04 protocol fixtures never prove production storage or M04 completion.

## Dependencies

- **Contract gate**: T001 → T002–T006; T002–T006 → T007–T015; T007–T015 → T016–T020.
- **Domain gate**: T001–T020 → T021–T025; T021–T025 → T026–T032.
- **Application/ports gate**: T021–T032 → T033–T041; T033–T041 → T042–T048.
- **Infrastructure gate**: T002–T006/T033–T048 → T049–T053; T034–T048 → T054–T069; T054 → T055–T060; T035 → T061–T062; T036 → T063–T066.
- **Surface gate**: T049–T069 → T070–T076; no surface task authorizes global bootstrap wiring.
- **Test gate**: T007–T076 → T077–T084; T059–T060 → T085; T054–T069 → T086–T090; T070–T076 → T091; T077–T091 → T092–T099; T077–T099 → T100.
- **Evidence gate**: T100 → T101–T107; T102–T107 → T108; T108 → T109. Evidence never overrides a failed/skipped live gate.

## Parallel opportunities

- After T001, Layer 1 contract/schema/example tasks T002–T005 and M01 checkpoint fixture T006 touch
  different owner artifacts; they may proceed in parallel subject to owner review.
- After owner contracts, M02 public contract tasks T007–T011 may proceed in parallel before
  registry/export/drift checks T012–T020.
- Domain tasks T023–T025 and T027–T031 touch separate invariant files after their stated value
  dependencies are stable.
- Ports T034–T038 and application authorization T041 may proceed in parallel after domain gate.
- Infrastructure database projections, content adapter, serializer, policy catalog and recovery
  scanner may proceed in parallel after their ports/models are stable.
- Unit suites T077–T084, security suites T096–T097, performance T098 and architecture T099 touch
  separate files after implementation gates.
- Evidence T101–T107 may be drafted in parallel after T100; checkpoint status T108 waits for their
  reconciled result.

## Requirement coverage audit

| Requirement set | Implementation tasks | Verification/evidence tasks |
| --- | --- | --- |
| L2-M02-BR01–BR06 | T001–T007, T024, T033, T040–T043, T049–T053 | T016–T018, T079, T083–T084, T088, T093, T095–T097, T099, T101–T108 |
| L2-M02-BR07–BR11 | T002–T005, T007, T012, T022–T027, T033, T037, T043, T049, T053, T067 | T017, T077–T080, T084, T088, T092–T095, T098, T101–T108 |
| L2-M02-BR12–BR17 | T007–T008, T012, T021–T023, T026, T043, T052 | T016–T017, T077–T080, T084, T088, T092–T093, T097–T098, T101–T108 |
| L2-M02-BR18–BR24 | T006, T008–T011, T023–T031, T034–T048, T051, T054–T068, T070 | T018–T019, T078–T091, T093–T100, T101–T109 |
| L2-M02-NFR01–NFR05 | T007–T011, T024, T029–T030, T034–T046, T054–T066 | T016–T019, T078–T090, T093–T097, T099–T109 |
| L2-M02-NFR06–NFR10 | T002–T005, T012, T015, T025, T033, T037, T043, T049, T053, T067–T076 | T016–T020, T077–T100, T101–T109 |
| L2-M02-AC01–AC05 | T002–T008, T021–T026, T033, T042–T053 | T016–T018, T077–T084, T088, T092–T095, T101–T108 |
| L2-M02-AC06–AC10 | T009, T011, T023–T029, T034–T047, T051, T054–T068 | T018–T019, T078–T095, T101–T109 |
| L2-M02-AC11–AC15 | T010–T014, T028–T032, T038–T048, T052–T076 | T016–T020, T077–T100, T101–T109 |

## Done when

- [x] Every task has a unique ID, architecture label, concrete action and exact repository path.
- [x] Owner-contract convergence precedes M02 consumers; domain precedes use cases; ports precede
      adapters; migration verification precedes database-backed integration; evidence is last.
- [x] Every `L2-M02-BRxx`, `L2-M02-NFRxx` and `L2-M02-ACxx` maps to implementation, verification
      and evidence tasks.
- [x] No skipped/xfail test, DRAFT contract, protocol fixture, local content adapter or synthetic
      provider is represented as live Atlas, production storage or downstream completion.
- [x] No task adds non-MongoDB providers, restores legacy Layer 2, normalizes data, imports internals,
      queries cross-module tables, writes Layer 3 or globally activates M02 before approval.

## MongoDB legacy identity-binding repair (2026-11-14)

- [X] T110 [C] Add the stable `L2-M02-ID-TYPE-MISMATCH` reason while retaining generic binding compatibility.
- [X] T111 [I] Treat only unobserved legacy `objectId` defaults as `auto`, accept supported typed BSON identities without data rewrites, and keep observed manifests strict in the Layer 1 reader adapter.
- [X] T112 [T] Prove legacy replay succeeds for seeded string IDs while newly observed ObjectId manifests quarantine real type drift.
