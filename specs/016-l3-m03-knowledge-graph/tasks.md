# Tasks: L3-M03 — Knowledge Graph Store

**Input**: `spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/`, `quickstart.md`, and `traceability.md`
**Rule**: Tasks follow architecture dependencies, never user-story phases. A checked task means executable evidence exists; a DRAFT schema, fake adapter, or local-only result is not CP05 evidence.

## Format

`- [ ] T001 [P?] [C|D|A|I|S|T|E] Action with exact file path`

Labels: Contract, Domain, Application/Ports, Infrastructure/Adapters, Surface, Tests, Evidence.

## Phase 1 — Contract checkpoint (CP01/CP02 prerequisites)

- [X] T001 [C] Add `L3-M03` as a backward-compatible M05 V2 materialization consumer in `src/data_platform/layer2/entity_resolution/public/v2/reader.py`
- [X] T002 [C] Define and document the M05 same-sealed-batch endpoint-completeness invariant, preserving V2 only when its identity/root semantics remain unchanged, in `src/data_platform/layer2/entity_resolution/README.md`
- [X] T003 [P] [T] Prove every M05 relation endpoint resolves to an exact typed snapshot in the same sealed batch and retain existing-consumer compatibility in `tests/layer2/contract/entity_resolution/test_l3_graph_reader.py`
- [X] T004 [C] Add `L3-M03` as a backward-compatible M06 V1 consumer and apply the accepted-only validator to M01 and M03 in `src/data_platform/layer2/semantic_enrichment/public/v1/batches.py`
- [X] T005 [P] [T] Prove M06 M03 pages expose only ACCEPTED exact artifact refs/bodies while rejecting ALL, rejected, review-required, protected-payload, tenant, root, and version mismatches in `tests/layer2/contract/semantic_enrichment/test_l3_graph_reader.py`
- [X] T006 [C] Add strict M03 V1 organization, route, manifest, artifact, checksum, cursor, authorization, evidence, error, and capability DTOs in `src/data_platform/layer3/knowledge_graph/public/v1/common.py`
- [X] T007 [P] [C] Define strict bounded `GraphWritePortV1` page, entity, relation, semantic binding, receipt, and result DTOs in `src/data_platform/layer3/knowledge_graph/public/v1/write.py`
- [X] T008 [P] [C] Define M04-owned completed-receipt activate/revoke commands, expected-head/projection CAS, and results in `src/data_platform/layer3/knowledge_graph/public/v1/visibility.py`
- [X] T009 [P] [C] Define strict bounded NEIGHBORS/PATH requests, direction/type enums, current/pinned selectors, projections, cursors, and `GraphReadPortV1` in `src/data_platform/layer3/knowledge_graph/public/v1/read.py`
- [X] T010 [P] [C] Define exact M04 graph materialization task and checkpoint acknowledgment DTOs in `src/data_platform/layer3/knowledge_graph/public/v1/materialization.py`
- [X] T011 [P] [C] Define versioned semantic mapping descriptors with disabled-by-default eligibility, schema/policy roots, endpoint rules, and evidence requirements in `src/data_platform/layer3/knowledge_graph/public/v1/mappings.py`
- [X] T012 [C] Export the complete stable M03 V1 contract without infrastructure types in `src/data_platform/layer3/knowledge_graph/public/v1/__init__.py`
- [X] T013 [C] Publish only versioned M03 public packages from `src/data_platform/layer3/knowledge_graph/public/__init__.py`
- [X] T014 [P] [T] Add JSON-Schema-to-Python parity, exact examples, unknown-field/major, bound, and tenant-negative tests in `tests/layer3/contract/knowledge_graph/test_json_schema_parity.py`
- [X] T015 [P] [T] Add graph write contract replay, conflict, endpoint, count, root, relation-version, semantic-binding, and safe-error tests in `tests/layer3/contract/knowledge_graph/test_graph_write_v1.py`
- [X] T016 [P] [T] Add visibility contract completed-receipt, expected-head/projection CAS, activate, revoke, stale-command, and lag tests in `tests/layer3/contract/knowledge_graph/test_graph_visibility_v1.py`
- [X] T017 [P] [T] Add graph read contract current/pinned, direction, type allowlist, depth 1–3, limit, cursor, timeout, and response-safety tests in `tests/layer3/contract/knowledge_graph/test_graph_read_v1.py`
- [X] T018 [P] [T] Add materialization-task and semantic-mapping contract route/reference/checkpoint, disabled/unknown mapping, and compatibility tests in `tests/layer3/contract/knowledge_graph/test_materialization_and_mapping_v1.py`
- [X] T019 [C] Register M05 V2, M06 V1, M04→M03, and M03 V1 contracts as DRAFT with producers, consumers, compatibility, and activation gates in `integration/layer3/contract-registry.md`
- [X] T020 [E] Record CP01 contract decisions, M05 endpoint-completeness proof outcome, M06 accepted-only proof, and the unresolved M04 authority prerequisite in `specs/016-l3-m03-knowledge-graph/traceability.md`

**Checkpoint C1**: M05/M06 producer contracts and M03 V1 contracts are strict and machine-verifiable. If the M05 endpoint invariant cannot be proved without changing required identity/root semantics, stop C1 and publish a compatible M05 V3 before continuing. CP02 remains blocked until real M04 contracts exist.

## Phase 2 — Domain model and invariants

- [X] T021 [D] Define immutable tenant, stable entity, version, relation, manifest, artifact, page, mapping, command, and scope identities in `src/data_platform/layer3/knowledge_graph/domain/identities.py`
- [X] T022 [P] [D] Define the exact entity/relation allowlist, endpoint type matrix, preserved direction, relation version binding, and upstream-relation dedupe rules in `src/data_platform/layer3/knowledge_graph/domain/relations.py`
- [X] T023 [P] [D] Define disabled-by-default semantic mapping descriptors, accepted projection bindings, support coverage, schema/policy roots, and unknown-mapping rejection in `src/data_platform/layer3/knowledge_graph/domain/mappings.py`
- [X] T024 [P] [D] Implement `L3-M03-GRAPH-ROOT-1` canonical JSON, immutable checksum/evidence verification, page roots, and conflict classification in `src/data_platform/layer3/knowledge_graph/domain/integrity.py`
- [X] T025 [P] [D] Define MATERIALIZED/CURRENT/HISTORICAL/REVOKED membership transitions, scope-local tombstones, expected-head/projection CAS, and visibility-lag outcomes in `src/data_platform/layer3/knowledge_graph/domain/membership.py`
- [X] T026 [P] [D] Define fixed NEIGHBORS/PATH query families, direction/type allowlists, current/pinned selection, depth/limit/deadline bounds, ordering keys, and cursor state in `src/data_platform/layer3/knowledge_graph/domain/queries.py`
- [X] T027 [D] Define fail-closed integrity, endpoint, mapping, authorization, capability, retryability, receipt, conflict, and visibility error taxonomy in `src/data_platform/layer3/knowledge_graph/domain/errors.py`
- [X] T028 [D] Export framework-free domain types without Neo4j, worker, or Layer 2 internal imports in `src/data_platform/layer3/knowledge_graph/domain/__init__.py`

**Checkpoint D1**: Stable/version identities, type/direction, mapping, checksum/root, membership/CAS, and bounded-query invariants execute without infrastructure dependencies.

## Phase 3 — Application use cases and ports

- [X] T029 [A] Define M04 route, reference receipt, checkpoint, completed receipt, head token, visibility authority, and acknowledgment ports in `src/data_platform/layer3/knowledge_graph/ports/metadata_authority.py`
- [X] T030 [P] [A] Define public-only M05 V2 and M06 V1 materialization reader ports with exact page/root and accepted-only bindings in `src/data_platform/layer3/knowledge_graph/ports/materialization_readers.py`
- [X] T031 [P] [A] Define atomic graph migration, page write/readback, artifact verification, membership CAS, and bounded read repository ports in `src/data_platform/layer3/knowledge_graph/ports/graph.py`
- [X] T032 [P] [A] Define structured redacted audit/evidence sink, clock, retry budget, and transaction metadata ports in `src/data_platform/layer3/knowledge_graph/ports/audit.py`
- [X] T033 [A] Implement bounded page verification/materialization with exact route, complete endpoint map, direction/type checks, M05/M06 dedupe, deterministic replay, and conflict outcomes in `src/data_platform/layer3/knowledge_graph/application/materialize_page.py`
- [X] T034 [A] Implement artifact reconciliation for expected pages/counts, owner roots, M03 roots, missing receipts, and immutable failures in `src/data_platform/layer3/knowledge_graph/application/reconcile_artifact.py`
- [X] T035 [A] Implement M04-commanded atomic activate/revoke CAS, successor history, scope-local tombstone, command replay, and lag-safe projection updates in `src/data_platform/layer3/knowledge_graph/application/apply_visibility.py`
- [X] T036 [P] [A] Implement tenant, scope, classification, current/pinned, receipt, and evidence authorization without existence disclosure in `src/data_platform/layer3/knowledge_graph/application/authorization.py`
- [X] T037 [A] Implement deterministic bounded neighbor reads with exact snapshot eligibility, true stored direction, safe projections, and signed cursor progression in `src/data_platform/layer3/knowledge_graph/application/read_neighbors.py`
- [X] T038 [A] Implement deterministic depth-1–3 path reads with every-node/edge snapshot and tenant predicates, true stored direction, deadline, and signed cursor progression in `src/data_platform/layer3/knowledge_graph/application/read_path.py`
- [X] T039 [A] Export application commands, queries, services, and port-facing results for composition in `src/data_platform/layer3/knowledge_graph/application/__init__.py`

**Checkpoint A1**: Application behavior depends only on public contracts, domain, and ports; it never chooses latest manifests, acknowledges M04 before graph verification, or builds caller-supplied Cypher.

## Phase 4 — Infrastructure and adapters

- [X] T040 [I] Add the pinned `neo4j==6.4.1` Python driver and resolved lockfile entries in `pyproject.toml` and `uv.lock`
- [X] T041 [I] Add secret-reference-only Neo4j URI/database/timeouts/retry/enablement settings without logging credentials in `src/data_platform/foundation/infrastructure/configuration/settings.py`
- [X] T042 [I] Implement one shared process driver, per-operation sessions, database selection, timeout/metadata, bounded retry classification, and safe shutdown in `src/data_platform/layer3/knowledge_graph/infrastructure/neo4j/driver.py`
- [X] T043 [P] [I] Implement CP00 server/driver/connectivity/privilege/quota/constraint/index/transaction capability probing and integrity-preserving fallback selection in `src/data_platform/layer3/knowledge_graph/infrastructure/neo4j/capabilities.py`
- [X] T044 [I] Define the M03-owned forward-only graph migration ledger, ordered versions, checksums, and capability requirements in `migrations/layer3/graph/manifest.json`
- [X] T045 [I] Add idempotent base ledger, node uniqueness, lookup index, and current-scope constraint migration commands in `migrations/layer3/graph/versions/l3m03_0001_graph_core.py`
- [X] T046 [I] Add idempotent entity/version/relation/membership/page/artifact/visibility constraint and fallback migration commands in `migrations/layer3/graph/versions/l3m03_0002_graph_content.py`
- [X] T047 [I] Implement ordered migration apply/readback with safe re-run and forward-compensation status in `src/data_platform/layer3/knowledge_graph/infrastructure/neo4j/migrations.py`
- [X] T048 [I] Implement only fixed parameterized write/readback/visibility/NEIGHBORS/PATH templates, compiling depth from 1–3 and ordering before limit/cursor in `src/data_platform/layer3/knowledge_graph/infrastructure/neo4j/queries.py`
- [ ] T049 [I] Implement constraint-backed endpoint MATCH then deterministic MERGE, immutable verification, atomic page receipt/root, membership CAS, and bounded read repositories in `src/data_platform/layer3/knowledge_graph/infrastructure/neo4j/repositories.py`
- [X] T050 [P] [I] Implement the public M05 V2 adapter with exact tenant/batch/page/root binding and a complete typed endpoint snapshot index in `src/data_platform/layer3/knowledge_graph/infrastructure/adapters/m05_entities.py`
- [X] T051 [P] [I] Implement the public M06 V1 accepted-only adapter with exact body revalidation, no `read_payloads`, mapping guard, and upstream-relation dedupe in `src/data_platform/layer3/knowledge_graph/infrastructure/adapters/m06_semantics.py`
- [X] T052 [P] [I] Implement the M04 authority adapter boundary that fails closed on absent/incomplete/stale route, receipt, checkpoint, head, and visibility bindings in `src/data_platform/layer3/knowledge_graph/infrastructure/adapters/m04_metadata.py`
- [X] T053 [P] [I] Implement structured redacted events for capability, migration, page mutation, replay/conflict, visibility, read, retry, and failure outcomes in `src/data_platform/layer3/knowledge_graph/infrastructure/audit.py`
- [X] T054 [I] Export infrastructure factories without exposing Neo4j driver/session/query/repository objects through public packages in `src/data_platform/layer3/knowledge_graph/infrastructure/__init__.py`

**Checkpoint I1**: M03 owns its graph migrations and state; page mutation plus receipt is atomic, replay is deterministic, queries are fixed and bounded, and capability gaps fail closed or select a documented integrity-preserving fallback.

## Phase 5 — Worker and composition surface

- [X] T055 [S] Build M03 composition from public M05/M06/M04 adapters, application services, graph repositories, migrations, capability state, and shared driver lifecycle in `src/data_platform/layer3/knowledge_graph/composition.py`
- [X] T056 [S] Implement bounded graph materialization worker input/page loop, deadline/retry, commit receipt readback, reconciliation, and post-commit M04 acknowledgment in `src/data_platform/layer3/knowledge_graph/workers/tasks.py`
- [X] T057 [S] Register versioned M03 worker tasks and safe capability-disabled outcomes without adding a business HTTP endpoint in `src/data_platform/layer3/knowledge_graph/workers/registration.py`
- [X] T058 [S] Export the owned M03 composition and versioned public surface in `src/data_platform/layer3/knowledge_graph/__init__.py`
- [X] T059 [S] Route only exact M04-resolved knowledge-graph work to M03 while preserving existing M01/M02 dispatch in `src/data_platform/layer3/materialization.py`
- [X] T060 [S] Compose M03 as `WAITING_FOR_L3_M04`, `NOT_CONFIGURED`, `GRAPH_UNAVAILABLE`, or ready without coupling M08 availability in `src/data_platform/layer3/composition.py`
- [X] T061 [S] Register M03 worker names and payload versions alongside existing Layer 3 tasks in `src/data_platform/layer3/workers/tasks.py`
- [X] T062 [S] Add and compose a redacted M03 enablement, M04 dependency, migration, capability, connectivity, and readiness probe in `src/data_platform/foundation/infrastructure/health/probes.py`, `src/data_platform/foundation/contracts/health.py`, and `src/data_platform/bootstrap.py`
- [X] T063 [S] Document module ownership, contracts, configuration, migrations, capability states, worker/recovery flow, read semantics, safe content, and explicit non-ownership in `src/data_platform/layer3/knowledge_graph/README.md`

**Checkpoint S1**: M03 is worker-addressable and read-port-addressable, but has no business HTTP endpoint, no M04 authority, no M08 dependency, and no direct Layer 2 private-storage access.

## Phase 6 — Verification

- [X] T064 [P] [T] Add domain unit tests for tenant-scoped stable/version identities, immutable type/version bindings, and cross-tenant separation in `tests/layer3/unit/knowledge_graph/test_identities.py`
- [X] T065 [P] [T] Add all six relation allowlist/direction, endpoint matrix, relation-version, missing endpoint, reverse-view, and dedupe tests in `tests/layer3/unit/knowledge_graph/test_relations.py`
- [X] T066 [P] [T] Add canonical root, evidence/checksum immutability, one-byte conflict, page replay, and owner-root preservation tests in `tests/layer3/unit/knowledge_graph/test_integrity.py`
- [X] T067 [P] [T] Add semantic accepted-only, successor, support coverage, upstream-relation, disabled/unknown mapping, and zero-object tests in `tests/layer3/unit/knowledge_graph/test_mappings.py`
- [X] T068 [P] [T] Add membership activation, successor history, late-v1 CAS, revoke, other-scope preservation, command replay, and visibility-lag tests in `tests/layer3/unit/knowledge_graph/test_membership.py`
- [X] T069 [P] [T] Add NEIGHBORS/PATH type/direction/depth/limit/deadline/order/cursor/current/pinned policy tests in `tests/layer3/unit/knowledge_graph/test_queries.py`
- [X] T070 [P] [T] Add application page materialization, endpoint completeness, M05/M06 dedupe, page recovery, conflict, and reconciliation tests with in-memory ports in `tests/layer3/unit/knowledge_graph/test_materialization.py`
- [X] T071 [P] [T] Add application authorization/read projection tests for tenant, scope, receipt, evidence, current/pinned, safe fields, and no existence disclosure in `tests/layer3/unit/knowledge_graph/test_reads.py`
- [X] T072 [P] [T] Add architecture tests for framework-free domain, infrastructure-only Neo4j imports, public-only M05/M06/M04 boundaries, no M08 dependency, and no M01/M02/M04 storage access in `tests/layer3/architecture/test_knowledge_graph_boundaries.py`
- [X] T073 [T] Extend static architecture rules for the M03 dependency direction and forbidden imports in `scripts/check_architecture.py`
- [X] T074 [P] [T] Add CP00 real-target connectivity, version, privilege, quota, constraint/index, relationship-fallback, transaction metadata/timeout, and secret-redaction probe tests in `tests/layer3/integration/knowledge_graph/test_neo4j_capabilities.py`
- [X] T075 [P] [T] Add fresh/repeated forward migration, independent ledger, capability fallback, checksum mismatch, and non-destructive compensation tests in `tests/layer3/integration/knowledge_graph/test_migrations.py`
- [ ] T076 [P] [T] Add real Neo4j atomic page, deterministic MERGE, immutable conflict, endpoint/no-dangling-edge, mid-page rollback, and receipt/root readback tests in `tests/layer3/integration/knowledge_graph/test_repositories.py`
- [X] T077 [P] [T] Add crash-after-commit/before-M04-ack, unknown outcome, replay, bounded resume, and equal final count/root worker tests in `tests/layer3/integration/knowledge_graph/test_materialization_worker.py`
- [ ] T078 [P] [T] Add current/historical projection CAS, late-v1, revoke, scope-local tombstone, visibility-lag, and restart tests in `tests/layer3/integration/knowledge_graph/test_visibility_projection.py`
- [ ] T079 [P] [T] Add real Neo4j same-snapshot neighbor/path, stored-direction, deterministic order/cursor, depth bounds, and timeout tests in `tests/layer3/integration/knowledge_graph/test_graph_reads.py`
- [X] T080 [P] [T] Add cross-tenant path denial plus anchor/every-node/both-endpoint tenant and snapshot predicate tests in `tests/layer3/security/knowledge_graph/test_isolation.py`
- [X] T081 [P] [T] Add arbitrary Cypher/label/type/property rejection, revoked/unreceipted visibility denial, and cursor tamper tests in `tests/layer3/security/knowledge_graph/test_query_safety.py`
- [X] T082 [P] [T] Add PII/protected payload/secret/URI/internal Neo4j ID and raw driver-error response/log/audit leak tests in `tests/layer3/security/knowledge_graph/test_redaction.py`
- [ ] T083 [T] Add CP05 end-to-end Customer–Order–TicketComplaint and PDF DocumentMention→Customer materialization, lineage, direction, count, and root scenarios in `tests/layer3/e2e/checkpoints/test_cp05_knowledge_graph.py`
- [ ] T084 [T] Extend CP05 end-to-end coverage with M06 accepted successor/rejected absence/upstream dedupe, unknown mapping, crash/replay/conflict, v2-before-v1, local tombstone, and visibility-lag scenarios in `tests/layer3/e2e/checkpoints/test_cp05_knowledge_graph.py`
- [ ] T085 [P] [T] Add real-target cold/warm NEIGHBORS and PATH depth-1/2/3 p50/p95, repetition, fixture, count, timeout, and environment benchmark suite in `tests/layer3/performance/knowledge_graph/test_cp05_graph_latency.py`
- [X] T086 [T] Run every contract, format, lint, type, architecture, unit, integration, security, e2e, performance, and full-repository gate from `specs/016-l3-m03-knowledge-graph/quickstart.md` and record results in `integration/layer3/evidence/CP05/gates.md`

**Checkpoint T1**: Fake/in-memory tests may validate logic but cannot prove Neo4j constraints, driver retry behavior, path predicates, migrations, isolation, or latency. Skipped/xfail/placeholder/local-only lanes keep CP05 BLOCKED.

## Phase 7 — Evidence and handoff

- [X] T087 [E] Record sanitized CP00 server/driver versions, database, privileges, constraints/indexes, fallback choice, transaction behavior, quota fit, commands, and results in `integration/layer3/evidence/CP05/capabilities.md`
- [X] T088 [P] [E] Record M05 endpoint-completeness and M06 accepted-only producer/consumer compatibility, M03 schema parity, negative cases, and activation status in `integration/layer3/evidence/CP05/contracts.md`
- [X] T089 [P] [E] Record actual M04 route/reference/checkpoint/completed-receipt/head/visibility authority contract and CP02 status in `integration/layer3/evidence/CP05/metadata-authority.md`
- [X] T090 [P] [E] Record expected/actual stable/version/relation/membership/page counts, M05/M06 owner roots, M03 page/artifact roots, replay duplicates, and omissions in `integration/layer3/evidence/CP05/counts-and-roots.md`
- [X] T091 [P] [E] Record both required paths, stored directions, snapshot/manifest bindings, lineage/evidence pointers, deterministic ordering, and negative path cases in `integration/layer3/evidence/CP05/paths.md`
- [X] T092 [P] [E] Record tenant/snapshot/revoke/unreceipted/injection/cursor/leak scenarios, commands, exact results, and redaction assessment in `integration/layer3/evidence/CP05/security.md`
- [X] T093 [P] [E] Record cold/warm depth-1/2/3 repetitions, p50/p95, counts, query family, timeouts, server/driver/tier/network metadata, and ≤500 ms assessment in `integration/layer3/evidence/CP05/performance.md`
- [X] T094 [E] Summarize exact immutable commit, worktree, environment, fixtures, commands, prerequisite statuses, PASS/BLOCKED result, and limitations in `integration/layer3/evidence/CP05/README.md`
- [X] T095 [E] Promote only evidence-backed contract statuses and retain DRAFT/BLOCKED entries where prerequisites or real lanes remain incomplete in `integration/layer3/contract-registry.md`
- [X] T096 [E] Update CP05 without promoting it before CP00–CP03 and every required real-target gate pass on the same immutable commit/environment in `integration/layer3/checkpoints.md`
- [X] T097 [E] Link every BR/AC/NFR to as-built code, tests, and evidence and close only proven rows in `specs/016-l3-m03-knowledge-graph/traceability.md`
- [X] T098 [E] Replace planned statements with verified as-built contracts, migration representation/fallback, capability states, recovery, visibility, and read behavior in `src/data_platform/layer3/knowledge_graph/README.md`

**Checkpoint E1**: CP05 is claimable only when CP00–CP03 are evidenced, the M04 authority is real, all required Neo4j lanes pass on the exact immutable commit/environment, and the evidence directory contains measured results rather than placeholders.

## Dependencies

- C1: `T001–T005` establish and prove upstream M05/M06 contracts; `T006–T020` establish M03/M04-facing contracts and registry status. Every later phase depends on C1.
- D1: `T021–T027` depend on C1 and may proceed in parallel only where marked; `T028` waits for all domain types.
- A1: `T029–T032` define ports first. `T033` depends on `T021–T032`; `T034` depends on `T033`; `T035` depends on `T025`, `T029`, `T031`, and `T032`; `T036–T038` depend on domain query/membership rules and graph/authority ports; `T039` waits for all application services.
- I1: `T040–T043` establish driver/configuration/capability facts. Migrations `T044→T045→T046→T047` are sequential. `T048–T049` depend on the selected CP00 representation and graph ports; `T050–T053` depend on their public contracts/ports; `T054` waits for all infrastructure factories.
- S1: `T055` depends on A1 and I1. `T056–T062` depend on `T055` and the relevant platform integration points; `T063` documents the composed surface.
- T1: Unit/architecture tests `T064–T073` may start after their corresponding artifacts. Real Neo4j tests `T074–T079` require an approved disposable target and I1/S1. Security tests `T080–T082` require fixed queries and composed reads. `T083–T085` require CP00–CP03 plus all lower-level gates. `T086` runs last in verification.
- E1: `T087–T093` consume actual command/test outputs; `T094–T098` depend on those records and are the final handoff tasks. Evidence tasks must never manufacture PASS from an unavailable prerequisite.

## Parallel opportunities

- After upstream contract shapes stabilize, M03 DTO groups `T006–T011` and independent contract tests `T014–T018` can be split by file; exports wait for all required DTOs.
- Domain tasks `T022–T026` can run in parallel after identities are stable; ports `T030–T032` can run in parallel after their corresponding contracts.
- Driver capability work `T043`, adapter tasks `T050–T053`, and fixed-query design `T048` can proceed in parallel once C1/A1 are complete, but migrations remain sequential and repository implementation waits for the CP00 representation choice.
- Unit/architecture tests `T064–T073`, independent security test files `T080–T082`, and evidence reports `T088–T093` are parallelizable by file. Real shared-target integration/performance suites must isolate fixtures and must not treat concurrent load as the declared latency measurement unless the benchmark specifies it.

## Requirement coverage

- BR01/AC01/AC04: `T002–T003`, `T021–T022`, `T033`, `T049–T050`, `T064–T066`, `T076`, `T083`.
- BR02/AC02/AC06: `T008`, `T024–T025`, `T033–T035`, `T049`, `T068`, `T070`, `T077–T078`, `T084`.
- BR03/AC03/AC08: `T004–T005`, `T011`, `T023`, `T033`, `T051`, `T067`, `T084`, `T088`.
- BR04/AC11: `T010`, `T029`, `T033`, `T052`, `T055–T062`, `T074`, `T077`, `T089`.
- BR05/AC04/AC05: `T009`, `T022`, `T026`, `T033`, `T048–T050`, `T065`, `T076`, `T079`, `T083`.
- BR06/AC10: `T006–T007`, `T024`, `T033–T034`, `T049`, `T066`, `T070`, `T076`, `T084`.
- BR07/AC07: `T011`, `T022–T023`, `T033`, `T051`, `T065`, `T067`, `T084`, `T090`.
- BR08/AC06/AC14: `T008`, `T025`, `T035`, `T049`, `T068`, `T078`, `T084`, `T089–T090`.
- BR09/AC02/AC09: `T007`, `T024`, `T031–T034`, `T049`, `T056`, `T070`, `T076–T077`, `T084`, `T090`.
- BR10/AC12/NFR02: `T009`, `T026`, `T031`, `T036–T038`, `T048–T049`, `T069`, `T071`, `T079`, `T083`, `T085`, `T091`, `T093`.
- BR11/AC13/NFR04: `T006–T009`, `T036–T038`, `T048–T053`, `T071`, `T080–T082`, `T092`.
- BR12/AC11/NFR07: `T040–T043`, `T052`, `T055–T063`, `T072`, `T074`, `T087`, `T094–T096`.
- NFR01/NFR03/NFR05/NFR06: `T024–T026`, `T029–T035`, `T042`, `T048–T056`, `T066`, `T068–T070`, `T074–T086`, `T087–T098`.

## Done when

- [ ] Every task has a unique sequential ID, architecture label, concrete action, and exact path.
- [ ] Contract checkpoint precedes domain/application/infrastructure implementation; M05 endpoint completeness has executable producer proof, and any breaking change has an explicit new version.
- [ ] Domain remains framework-free; only public contracts cross module boundaries; M03 owns only its Neo4j projection, migrations, receipts, memberships, and current projection.
- [ ] M04 remains the sole route/reference/checkpoint/receipt/head authority; M03 does not choose latest, acknowledge before graph verification, or make M08 depend on graph health.
- [ ] Queries are fixed, parameterized, tenant/snapshot-safe, depth/limit/deadline bounded, deterministic, and never expose raw content or Neo4j internal IDs.
- [ ] No skipped/xfail/placeholder/fake/local-only result is counted as CP05 evidence, and an unavailable real target is reported as BLOCKED.
- [ ] Every BR/AC/NFR maps to code, tests, and evidence; DRAFT contracts and blocked prerequisites are never described as published or passed.
