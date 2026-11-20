# Tasks: L3-M02 — Vector Index

**Input**: `spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/`, `quickstart.md`, and `traceability.md`
**Rule**: Tasks follow architecture dependencies, never user-story phases. A checked task means executable evidence exists; a DRAFT schema alone is not a published contract.

## Format

`- [ ] T001 [P?] [C|D|A|I|S|T|E] Action with exact file path`

Labels: Contract, Domain, Application/Ports, Infrastructure/Adapters, Surface, Tests, Evidence.

## Phase 1 — Contract checkpoint (CP01/CP02 prerequisites)

- [X] T001 [C] Add strict M07 V2 common identity, checksum, cursor, error, and authorization DTOs in `src/data_platform/layer2/chunking_embedding/public/v2/common.py`
- [X] T002 [C] Add M07 V2 masked chunk text, citation, document metadata, and page DTOs in `src/data_platform/layer2/chunking_embedding/public/v2/chunks.py`
- [X] T003 [C] Add M07 V2 dense descriptor, row, 1024-D payload, normalization, and checksum DTOs in `src/data_platform/layer2/chunking_embedding/public/v2/embeddings.py`
- [X] T004 [C] Add M07 V2 lexical profile, vocabulary, corpus constants, term row, and collection-root DTOs in `src/data_platform/layer2/chunking_embedding/public/v2/lexical.py`
- [X] T005 [C] Define `ChunkEmbeddingMaterializationReaderV2` page/read protocols with fail-closed tenant/version/root binding in `src/data_platform/layer2/chunking_embedding/public/v2/reader.py`
- [X] T006 [C] Export only the supported M07 V2 materialization surface while preserving V1 exports in `src/data_platform/layer2/chunking_embedding/public/v2/__init__.py`
- [X] T007 [C] Document M07 V2 collection-root ordering, compatibility, post-mask-only payload rule, and V1 coexistence in `src/data_platform/layer2/chunking_embedding/README.md`
- [X] T008 [A] Implement authorized M07 V2 materialization queries over existing M07 ports without exposing private repositories in `src/data_platform/layer2/chunking_embedding/application/queries/read_materialization.py`
- [X] T009 [I] Implement the M07 V2 reader facade and exact payload loaders over owned M07 storage in `src/data_platform/layer2/chunking_embedding/infrastructure/materialization_reader.py`
- [X] T010 [S] Compose the runtime-backed M07 V2 reader without changing V1 consumers in `src/data_platform/layer2/chunking_embedding/composition.py`
- [X] T011 [P] [T] Add M07 V2 producer contract tests for chunks, citations, dense rows, lexical rows, pagination, roots, and negative bindings in `tests/layer2/contract/chunking_embedding/test_l3_materialization_reader_v2.py`
- [X] T012 [P] [T] Add M07 V1/V2 compatibility tests proving V1 imports and behavior remain stable in `tests/layer2/contract/chunking_embedding/test_materialization_reader_compatibility.py`
- [X] T013 [C] Add M02 public common DTOs for identities, versions, roots, errors, authorization, filters, and evidence references in `src/data_platform/layer3/vector_index/public/v1/common.py`
- [X] T014 [C] Define strict `VectorWritePortV1` request/result/page DTOs and protocol in `src/data_platform/layer3/vector_index/public/v1/write.py`
- [X] T015 [C] Define strict independent lexical/dense `VectorSearchPortV1` requests, hits, results, and protocol in `src/data_platform/layer3/vector_index/public/v1/search.py`
- [X] T016 [C] Define M04-owned completed-receipt visibility activate/revoke commands and CAS results in `src/data_platform/layer3/vector_index/public/v1/visibility.py`
- [X] T017 [C] Export the complete stable M02 V1 public surface in `src/data_platform/layer3/vector_index/public/v1/__init__.py`
- [X] T018 [C] Publish only versioned M02 public packages from the module root in `src/data_platform/layer3/vector_index/public/__init__.py`
- [X] T019 [P] [T] Add schema-to-Python DTO parity and unknown-field/unknown-major rejection tests in `tests/layer3/contract/vector_index/test_json_schema_parity.py`
- [X] T020 [P] [T] Add write contract replay, conflict, page-root, count, and structured-error tests in `tests/layer3/contract/vector_index/test_vector_write_v1.py`
- [X] T021 [P] [T] Add search contract mode, selector, filter, profile, citation, and no-hybrid tests in `tests/layer3/contract/vector_index/test_vector_search_v1.py`
- [X] T022 [P] [T] Add visibility contract completed-receipt, expected-head, CAS, activate, and revoke tests in `tests/layer3/contract/vector_index/test_vector_visibility_v1.py`
- [X] T023 [C] Register M07 V2 and M02 V1 contracts as DRAFT with producers, consumers, and compatibility status in `integration/layer3/contract-registry.md`
- [X] T024 [E] Record CP01/CP02 ownership boundaries, unresolved M04 authority dependency, and contract review evidence in `specs/015-l3-m02-vector-index/traceability.md`

**Checkpoint C1**: M07 V2 and M02 V1 contracts are strict, machine-verifiable, runtime-addressable, and compatibility-reviewed. CP01/CP02 remain blocking until their real evidence exists.

## Phase 2 — Domain model and invariants

- [X] T025 [D] Define immutable organization, manifest, artifact, chunk, profile, vocabulary, page, and scope identities in `src/data_platform/layer3/vector_index/domain/identities.py`
- [X] T026 [P] [D] Define chunk text, citation/code-point span, document metadata, classification, and evidence value objects in `src/data_platform/layer3/vector_index/domain/chunks.py`
- [X] T027 [P] [D] Define dense descriptor/row invariants for 1024 finite values, norm tolerance, checksum, profile, and collection roots in `src/data_platform/layer3/vector_index/domain/dense.py`
- [X] T028 [P] [D] Define lexical profile, vocabulary, corpus constants, unique term IDs, weights, and owner-root invariants in `src/data_platform/layer3/vector_index/domain/lexical.py`
- [X] T029 [P] [D] Define artifact/page lifecycle, immutable replay key, deterministic page/root inputs, and conflict states in `src/data_platform/layer3/vector_index/domain/materialization.py`
- [X] T030 [P] [D] Define MATERIALIZED/CURRENT/HISTORICAL/REVOKED membership transitions and stale-head rejection in `src/data_platform/layer3/vector_index/domain/membership.py`
- [X] T031 [P] [D] Define exactly-one visibility selector, tenant authorization, classification, and supported-filter policy in `src/data_platform/layer3/vector_index/domain/search.py`
- [X] T032 [D] Implement `L3-M02-VECTOR-ROOT-1` canonical JSON and SHA-256 page/artifact root functions in `src/data_platform/layer3/vector_index/domain/canonicalization.py`
- [X] T033 [D] Define fail-closed integrity, conflict, authorization, capability, and visibility error taxonomy in `src/data_platform/layer3/vector_index/domain/errors.py`
- [X] T034 [D] Export framework-free domain types without SQLAlchemy, pgvector, worker, or Layer 2 internal imports in `src/data_platform/layer3/vector_index/domain/__init__.py`

**Checkpoint D1**: BR01–BR09 invariants execute as framework-free domain behavior; no infrastructure work precedes this checkpoint.

## Phase 3 — Application use cases and ports

- [X] T035 [A] Define repositories for immutable artifacts, pages, chunks, citations, profiles, vectors, lexical rows, and memberships in `src/data_platform/layer3/vector_index/ports/repositories.py`
- [X] T036 [P] [A] Define exact dense/lexical search executor and capability-selection ports in `src/data_platform/layer3/vector_index/ports/search.py`
- [X] T037 [P] [A] Define M07 V2 materialization reader adapter port without importing M07 internals in `src/data_platform/layer3/vector_index/ports/materialization_reader.py`
- [X] T038 [P] [A] Define M04 route, reference, durable checkpoint, completed receipt, head token, and visibility authority ports in `src/data_platform/layer3/vector_index/ports/metadata_authority.py`
- [X] T039 [P] [A] Define audit/evidence sink and clock/transaction boundaries in `src/data_platform/layer3/vector_index/ports/audit.py`
- [X] T040 [A] Implement bounded page verification and materialization orchestration with deterministic replay/conflict results in `src/data_platform/layer3/vector_index/application/materialize_page.py`
- [X] T041 [A] Implement artifact completion reconciliation for expected counts, page roots, owner collection roots, and missing pages in `src/data_platform/layer3/vector_index/application/reconcile_artifact.py`
- [X] T042 [A] Implement M04-commanded atomic activate/revoke CAS without issuing receipts or selecting latest manifests in `src/data_platform/layer3/vector_index/application/apply_visibility.py`
- [X] T043 [A] Implement authorized dense search with exact oracle, capability-gated HNSW, eligible-filter semantics, and exact fallback in `src/data_platform/layer3/vector_index/application/search_dense.py`
- [X] T044 [A] Implement authorized lexical search using preserved M07 term weights/corpus profile without tokenization or IDF/BM25 recomputation in `src/data_platform/layer3/vector_index/application/search_lexical.py`
- [X] T045 [A] Implement search response projection with rank, score, current/history state, classification, citation, and evidence refs in `src/data_platform/layer3/vector_index/application/project_hits.py`
- [X] T046 [A] Export application commands, queries, and ports for composition in `src/data_platform/layer3/vector_index/application/__init__.py`

**Checkpoint A1**: Application logic depends only on domain/public contracts/ports and covers materialize, reconcile, visibility, exact search, guarded acceleration, and recovery behavior.

## Phase 4 — Infrastructure and adapters

- [ ] T047 [I] Add pinned pgvector Python integration dependency and lockfile resolution in `pyproject.toml` — NOT DONE: adding a dependency needs user approval; `Vector1024` (`infrastructure/db/models.py`) renders `vector(1024)` without the `pgvector` package
- [X] T048 [I] Register the independent `layer3_vector.alembic_version_l3_m02` migration target in `src/data_platform/foundation/infrastructure/db/migrations.py` — opt-in `Layer3VectorMigrationRunner`/head reader; not in `OrderedMigrationRunner` until CP00
- [X] T049 [I] Add M02 Alembic environment configured only for the `layer3_vector` namespace in `migrations/layer3_vector/env.py` — as built: `migrations/layer3/vector/env.py` + `alembic-layer3-vector.ini` (mirrors M01 `migrations/layer3/curated`)
- [X] T050 [I] Add base migration for schema, roles, version table, artifact/page/membership/current anchors, and minimal grants in `migrations/layer3_vector/versions/l3m02_0001_vector_core.py` — as built: `migrations/layer3/vector/versions/`
- [X] T051 [I] Add forward migration for chunks, citations, profiles, vocabulary, corpus constants, dense vectors, and lexical term rows in `migrations/layer3_vector/versions/l3m02_0002_vector_content.py` — as built: `migrations/layer3/vector/versions/`
- [X] T052 [I] Add forward migration for vector(1024) cosine constraints, exact indexes, and capability-gated HNSW in `migrations/layer3_vector/versions/l3m02_0003_dense_search.py` — as built: `migrations/layer3/vector/versions/`
- [X] T053 [I] Add optional capability-gated sparsevec projection migration while retaining term-row authority in `migrations/layer3_vector/versions/l3m02_0004_sparse_projection.py` — as built: `migrations/layer3/vector/versions/`
- [X] T054 [I] Implement SQLAlchemy models and database constraints for all M02-owned state in `src/data_platform/layer3/vector_index/infrastructure/db/models.py`
- [X] T055 [P] [I] Implement transaction-scoped runtime/session and role selection for migrator, writer, and reader in `src/data_platform/layer3/vector_index/infrastructure/db/runtime.py`
- [X] T056 [I] Implement immutable artifact/page/chunk/profile/vector/lexical repositories with replay and conflict semantics in `src/data_platform/layer3/vector_index/infrastructure/db/repositories.py`
- [X] T057 [I] Implement atomic membership/current-projection CAS and historical pin queries in `src/data_platform/layer3/vector_index/infrastructure/db/membership.py`
- [X] T058 [I] Implement filter-aware exact cosine queries with tenant, visibility, profile, asset/document/type/classification predicates in `src/data_platform/layer3/vector_index/infrastructure/db/dense_exact.py`
- [X] T059 [I] Implement HNSW strict-iterative/bounded candidate queries plus eligible-top-k exact fallback in `src/data_platform/layer3/vector_index/infrastructure/db/dense_hnsw.py`
- [X] T060 [I] Implement exact lexical dot-product ranking over preserved M07 term weights and deterministic tie-breaking in `src/data_platform/layer3/vector_index/infrastructure/db/lexical_search.py`
- [X] T061 [I] Implement PostgreSQL/pgvector extension, version, privilege, vector(1024), cosine, HNSW, sparsevec, nnz, and iterative-scan probe in `src/data_platform/layer3/vector_index/infrastructure/db/capabilities.py`
- [X] T062 [I] Implement the public M07 V2-to-M02 adapter with exact tenant/artifact/version/checksum/root validation in `src/data_platform/layer3/vector_index/infrastructure/adapters/m07_materialization.py`
- [X] T063 [I] Implement M04 authority adapter interfaces that reject absent/incomplete receipt, stale head, and unverified reference bindings in `src/data_platform/layer3/vector_index/infrastructure/adapters/m04_metadata.py`
- [X] T064 [P] [I] Implement structured redacted audit events for materialization, conflict, search path, fallback, and visibility changes in `src/data_platform/layer3/vector_index/infrastructure/audit.py`
- [X] T065 [I] Export infrastructure factories without leaking repositories or ORM models through public packages in `src/data_platform/layer3/vector_index/infrastructure/__init__.py`

**Checkpoint I1**: Fresh/repeated forward migrations, least-privilege roles, exact paths, and capability-gated optional acceleration are implementable without cross-schema writes.

## Phase 5 — Worker and composition surface

- [X] T066 [S] Build the M02 composition root from public M07/M04 adapters, application services, repositories, and capability state in `src/data_platform/layer3/vector_index/composition.py`
- [X] T067 [S] Implement bounded materialization worker input, page loop, deadline/retry, durable M04 checkpoint acknowledgment, and structured outcome in `src/data_platform/layer3/vector_index/workers/tasks.py`
- [X] T068 [S] Register the M02 worker task without introducing a business HTTP endpoint in `src/data_platform/layer3/vector_index/workers/registration.py`
- [X] T069 [S] Export the owned module composition and public surface in `src/data_platform/layer3/vector_index/__init__.py`
- [X] T070 [S] Route exact M04-resolved vector materialization work to M02 while preserving existing M01 dispatch in `src/data_platform/layer3/materialization.py`
- [X] T071 [S] Register M02 worker names and payload versions alongside existing Layer 3 tasks in `src/data_platform/layer3/workers/tasks.py`
- [X] T072 [S] Document module boundaries, configuration, capability states, migrations, worker, search contracts, and explicit non-ownership in `src/data_platform/layer3/vector_index/README.md`

**Checkpoint S1**: M02 is composable and worker-addressable; there is no business HTTP API, no M02-owned receipt/head authority, and no direct Layer 2 SQL access.

## Phase 6 — Verification

- [X] T073 [P] [T] Add domain unit tests for identities, immutability, and deterministic root canonicalization in `tests/layer3/unit/vector_index/test_identities_and_roots.py`
- [X] T074 [P] [T] Add dense integrity tests for dimension, finite values, norm, one-byte corruption, checksums, profiles, and collection roots in `tests/layer3/unit/vector_index/test_dense_integrity.py`
- [X] T075 [P] [T] Add lexical fidelity tests for term IDs/weights, vocabulary/corpus constants, roots, and prohibition of recomputation in `tests/layer3/unit/vector_index/test_lexical_fidelity.py`
- [X] T076 [P] [T] Add masked text, citation Unicode/code-point span, classification, and evidence binding tests in `tests/layer3/unit/vector_index/test_chunk_citation_fidelity.py`
- [X] T077 [P] [T] Add page replay, idempotency, conflicting checksum, bounded recovery, and no-partial-current tests in `tests/layer3/unit/vector_index/test_materialization.py`
- [X] T078 [P] [T] Add membership activation, successor history, revoke, stale head, completed receipt, and CAS tests in `tests/layer3/unit/vector_index/test_membership.py`
- [X] T079 [P] [T] Add tenant/auth/visibility/profile/filter and explicit historical pin policy tests in `tests/layer3/unit/vector_index/test_search_policy.py`
- [X] T080 [P] [T] Add dense application tests for exact oracle, HNSW gate, incomplete eligible top-k, parity failure, and fallback in `tests/layer3/unit/vector_index/test_search_dense.py`
- [X] T081 [P] [T] Add lexical application tests for independent ranking, deterministic ties, and absence of hybrid/RRF behavior in `tests/layer3/unit/vector_index/test_search_lexical.py`
- [X] T082 [P] [T] Add architecture tests for dependency direction, framework-free domain, public-only M07/M04 imports, and no Layer 2 SQL in `tests/layer3/architecture/test_vector_index_boundaries.py`
- [X] T083 [P] [T] Add fresh/repeated migration, independent version table, forward correction, and history-preservation tests in `tests/layer3/integration/vector_index/test_migrations.py` — real-target fresh/repeated upgrade lane BLOCKED (no disposable PostgreSQL)
- [X] T084 [P] [T] Add PostgreSQL repository integration tests for page atomicity, immutable conflicts, roots, and restart recovery in `tests/layer3/integration/vector_index/test_repositories.py`
- [X] T085 [P] [T] Add exact dense and lexical SQL ranking/filter integration tests against deterministic fixtures in `tests/layer3/integration/vector_index/test_exact_search.py` — SQLite twin PASS; pgvector parity lane BLOCKED
- [X] T086 [P] [T] Add HNSW plan, strict iterative scan, bounded candidates, eligible-filter, and exact-fallback integration tests in `tests/layer3/integration/vector_index/test_hnsw_search.py` — refusal without pgvector PASS; recall/iterative lane BLOCKED
- [X] T087 [P] [T] Add current/historical atomic projection and concurrent stale-CAS integration tests in `tests/layer3/integration/vector_index/test_visibility_projection.py`
- [X] T088 [P] [T] Add runtime-backed M07 V2 adapter and M02 worker crash-after-commit/before-ack recovery tests in `tests/layer3/integration/vector_index/test_materialization_worker.py`
- [X] T089 [P] [T] Add CP00 real-target PostgreSQL/pgvector type, cosine, HNSW, sparsevec/nnz, iterative-scan, and privilege probe tests in `tests/layer3/integration/vector_index/test_pgvector_capabilities.py` — capability matrix PASS; real-target probe BLOCKED
- [X] T090 [P] [T] Add cross-tenant, wrong-reference, unauthorized history, role, classification, and existence non-disclosure tests in `tests/layer3/security/vector_index/test_isolation.py`
- [X] T091 [P] [T] Add base-vector, payload-ref, PII, pre-mask text, secret, SQL detail, and audit redaction tests in `tests/layer3/security/vector_index/test_redaction.py`
- [X] T092 [P] [T] Add migrator/writer/reader grant matrix, cross-schema write denial, and Layer 4 DML denial tests in `tests/layer3/security/vector_index/test_database_roles.py` — grant-statement audit PASS; live grant matrix BLOCKED
- [X] T093 [T] Add CP04 end-to-end 391-chunk materialization, count/root/citation reconciliation, and omission handling in `tests/layer3/e2e/checkpoints/test_cp04_vector_index.py` — synthetic 391-chunk corpus (local candidate, not CP04 evidence)
- [X] T094 [T] Extend CP04 end-to-end coverage with v1 PARTIAL→v2 add/remove, historical pin, crash replay, conflict, and security/filter scenarios in `tests/layer3/e2e/checkpoints/test_cp04_vector_index.py`
- [X] T095 [T] Add locked 26-query lexical exact, dense exact, HNSW Recall@10≥0.99, and consumer-only RRF baseline regression suite in `tests/layer3/performance/vector_index/test_cp04_retrieval_quality.py` — local A/B/C parity with M07 PASS; locked baseline + HNSW Recall@10 BLOCKED
- [X] T096 [T] Add cold/warm top-10 latency p50/p95≤300ms, repetitions, plans/buffers, and environment metadata suite in `tests/layer3/performance/vector_index/test_cp04_latency.py` — local harness only; ≤300 ms on PostgreSQL BLOCKED
- [X] T097 [T] Run contract, format, lint, type, architecture, unit, integration, security, e2e, performance, and full repository gates listed in `specs/015-l3-m02-vector-index/quickstart.md` — results in `integration/layer3/evidence/CP04/gates.md`

**Checkpoint T1**: No skipped/xfail/placeholder or synthetic-only result counts as CP04 evidence; real PostgreSQL/pgvector unavailability is reported as blocked.

## Phase 7 — Evidence and handoff

- [X] T098 [E] Record sanitized CP00 PostgreSQL/pgvector versions, privileges, capabilities, fallbacks, commands, and results in `integration/layer3/evidence/CP04/capabilities.md` — records BLOCKED (no target)
- [X] T099 [P] [E] Record CP01 M07 V2 producer/consumer compatibility, root vectors, negative cases, and M08 route status in `integration/layer3/evidence/CP04/contracts.md`
- [X] T100 [P] [E] Record CP02 M04 registry/reference/checkpoint/receipt/head authority dependencies and actual status in `integration/layer3/evidence/CP04/metadata-authority.md`
- [X] T101 [P] [E] Record migration, repeated-run, grants, isolation, recovery, and security gate outputs in `integration/layer3/evidence/CP04/gates.md`
- [X] T102 [P] [E] Record 391 expected/actual chunk/vector/citation/page counts, owner roots, M02 roots, omissions, and replay duplicates in `integration/layer3/evidence/CP04/counts-and-roots.md`
- [X] T103 [P] [E] Record 26-query IDs/ranks/scores, R@1/R@5, Recall@10, parity diffs, fallback decisions, and locked-baseline comparison in `integration/layer3/evidence/CP04/retrieval-quality.md`
- [X] T104 [P] [E] Record cold/warm p50/p95, repetitions, plans/buffers, HNSW settings, hardware/network, and ≤300ms assessment in `integration/layer3/evidence/CP04/performance.md`
- [X] T105 [E] Summarize exact commit, environment, fixtures, commands, PASS/BLOCKED status, and remaining external acceptance in `integration/layer3/evidence/CP04/README.md`
- [X] T106 [E] Update CP04 gate status without promoting blocked prerequisites or draft contracts in `integration/layer3/checkpoints.md`
- [X] T107 [E] Update BR/AC/NFR-to-code/test/evidence links and close only proven rows in `specs/015-l3-m02-vector-index/traceability.md`
- [X] T108 [E] Replace planned statements with verified as-built module, schema, modes, and fallback behavior in `src/data_platform/layer3/vector_index/README.md`

**Checkpoint E1**: CP04 is claimable only when CP00–CP03 are evidenced, every required gate passes on the exact commit/environment, and all remaining limitations are explicit.

## Dependencies

- C1: `T001–T012` establish and prove the upstream M07 V2 producer before M02 consumes it; `T013–T024` establish M02 and authority-boundary contracts. All later phases depend on C1.
- D1: `T025–T034` depend on C1 and may proceed in parallel only where marked; `T032` consumes the identity/value objects and precedes materialization use cases.
- A1: `T035–T039` define ports first; `T040` depends on `T025–T039`; `T041` depends on `T040`; `T042` depends on `T030`, `T035`, and `T038`; `T043–T045` depend on `T026–T039`.
- I1: `T047–T053` establish dependencies and owned schema; `T054–T065` depend on the relevant migrations and application ports. `T059` depends on `T058` so exact fallback exists before HNSW.
- S1: `T066` depends on A1 and I1; `T067–T071` depend on `T066`; `T072` documents the composed surface.
- T1: Contract/domain tests may start after their corresponding artifact; database/security/e2e/performance tests require I1/S1 and a real target. `T093–T096` depend on CP00–CP03 prerequisites plus all earlier implementation and lower-level tests. `T097` runs last in verification.
- E1: `T098–T104` consume actual gate outputs; `T105–T108` depend on those records and are the final tasks.

## Parallel opportunities

- After contract shapes stabilize, M07 DTO groups `T001–T004` and M02 DTO groups `T013–T016` can be implemented in parallel; their exports/tests wait for all required DTOs.
- Domain value-object tasks `T026–T031` can run in parallel after `T025`; ports `T036–T039` can run in parallel after their domain dependencies.
- Migrations are sequential, but runtime `T055`, audit `T064`, and adapter scaffolds can proceed in parallel once their ports/contracts exist.
- Unit/architecture tests `T073–T082` and independent evidence records `T099–T104` can be parallelized by file; shared-database integration/performance suites must isolate schemas/fixtures and must not claim parallel timing as latency evidence.

## Requirement coverage

- BR01/AC01/AC07: `T003`, `T027`, `T040`, `T051–T052`, `T074`, `T084`, `T093`.
- BR02/AC02: `T004`, `T028`, `T044`, `T060`, `T075`, `T081`, `T095`.
- BR03/AC03/AC05: `T016`, `T030`, `T042`, `T057`, `T078`, `T087`, `T094`.
- BR04/AC04: `T002`, `T026`, `T040`, `T051`, `T076`, `T093`.
- BR05/AC06: `T014`, `T029`, `T032`, `T040–T041`, `T056`, `T077`, `T084`, `T088`, `T094`.
- BR06/AC06: `T038`, `T040–T042`, `T057`, `T067`, `T077`, `T088`, `T094`.
- BR07/AC08/AC11: `T015`, `T031`, `T043–T045`, `T058–T060`, `T079–T081`, `T090–T092`.
- BR08/AC09/NFR latency: `T043`, `T058–T061`, `T080`, `T086`, `T089`, `T095–T096`, `T098`, `T103–T104`.
- BR09/AC10: `T015`, `T043–T044`, `T080–T081`, `T095`; hybrid/RRF stays consumer-only.
- Architecture/security/evidence NFRs: `T023–T024`, `T034`, `T048–T053`, `T061–T072`, `T082`, `T089–T108`.

## Done when

- [ ] Every task has a unique sequential ID, architecture label, concrete action, and exact path.
- [ ] Contract checkpoint precedes domain/application/infrastructure implementation and all breaking changes have an explicit version decision.
- [ ] Domain remains framework-free; only public contracts cross module boundaries; M02 owns only `layer3_vector` state and migrations.
- [ ] Exact cosine/lexical paths remain the correctness authority; optional HNSW/sparsevec paths are capability- and evidence-gated.
- [ ] No skipped/xfail/placeholder/synthetic-only test is counted as evidence.
- [ ] All acceptance requirements map to code, tests, and evidence; DRAFT contracts are never described as published.
