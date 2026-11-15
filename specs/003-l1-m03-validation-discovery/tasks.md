---
description: "Dependency-ordered L1-M03 implementation tasks"
---

# Tasks: L1-M03 — Connection Validation & Source Discovery

**Input**: `spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/`, `quickstart.md`, and `traceability.md`.
**Owning module**: `L1-M03` (`data_platform.layer1.validation_discovery`).
**Scope**: Full M03 contracts, domain, application, owned PostgreSQL state, management/worker surfaces, coordinated M01 publication participation, M02-owned PostgreSQL conformance dependency, verification, and L1-CP03 evidence.
**Rule**: Tasks follow architecture dependencies, never user-story, provider-feature, or historical feature-number phases.

## Format

`- [ ] T001 [P?] [C|D|A|I|S|T|E] Action with exact file path`

Labels: Contract, Domain, Application/Ports, Infrastructure/Adapters, Surface, Tests, Evidence.

## Phase 1 — Contract checkpoint

- [X] T001 [C] Record proposed M03 ownership, producer/consumer, version, DRAFT maturity, C05 convergence, v1→v2 migration, and atomic-publication participant decisions in `integration/layer1/contract-registry.md` without changing CP03 status.
- [X] T002 [P] [C] Finalize validation/discovery result schemas and add canonical success/failure/partial examples in `specs/003-l1-m03-validation-discovery/contracts/validation-result-v1.schema.json`, `specs/003-l1-m03-validation-discovery/contracts/discovery-result-v1.schema.json`, and `specs/003-l1-m03-validation-discovery/contracts/examples/run-results-v1.json` (BR01–05, AC01–04/09/12).
- [X] T003 [P] [C] Finalize the M03-owned L1-C05 page identity, byte/item bounds, coverage, ordering, cursor-binding, replay, and forbidden-payload contract with producer examples in `specs/003-l1-m03-validation-discovery/contracts/technical-discovery-page-v1.schema.json` and `specs/003-l1-m03-validation-discovery/contracts/examples/technical-discovery-page-v1.json` (BR05/08, AC03/05/09/12).
- [X] T004 [P] [C] Finalize versioned observed-health fields, revision semantics, warnings, and canonical examples in `specs/003-l1-m03-validation-discovery/contracts/observed-health-v1.schema.json` and `specs/003-l1-m03-validation-discovery/contracts/examples/observed-health-v1.json` (BR02–03, AC02–03/12).
- [X] T005 [P] [C] Finalize inline/external structure, six-source allowlisted attributes, provenance, fingerprint, status, and canonical examples in `specs/003-l1-m03-validation-discovery/contracts/source-manifest-v1.schema.json` and `specs/003-l1-m03-validation-discovery/contracts/examples/source-manifest-v1.json` (BR06–09/14, AC05–08/14).
- [X] T006 [P] [C] Finalize full read-reference lifecycle, exact bindings, safe public connection, capability subset, TTL fields, terminal states, and examples in `specs/003-l1-m03-validation-discovery/contracts/connector-read-reference-v1.schema.json` and `specs/003-l1-m03-validation-discovery/contracts/examples/connector-read-reference-v1.json` (BR10–12, AC07/11–12).
- [X] T007 [P] [C] Finalize M03 publication fact gates plus v2 revoke-outcome completeness and migration fixtures in `specs/003-l1-m03-validation-discovery/contracts/m03-publication-fact-v1.schema.json`, `specs/003-l1-m03-validation-discovery/contracts/reference-revoke-outcome-v2.schema.json`, and `specs/003-l1-m03-validation-discovery/contracts/examples/publication-coordination-v1.json` (BR10/12, AC07–11/13).
- [X] T008 [P] [C] Finalize all six event payload/type pairings, aggregate ordering, dedupe fields, safe summaries, and examples in `specs/003-l1-m03-validation-discovery/contracts/event-envelope-v1.schema.json` and `specs/003-l1-m03-validation-discovery/contracts/examples/event-envelope-v1.json` (BR13, AC06–08/10–13).
- [X] T009 [P] [C] Finalize the Layer 1 Problem Details v2 catalog, HTTP/retry/mutation semantics, v1 migration fixtures, and examples in `specs/003-l1-m03-validation-discovery/contracts/problem-details-v2.schema.json` and `specs/003-l1-m03-validation-discovery/contracts/examples/problem-details-v2.json` (BR01–14, §19, AC01–14).
- [X] T010 [P] [C] Finalize all 14 management/Layer 2 operations, statuses, headers, request/response schemas, pagination, audience notes, and local references in `specs/003-l1-m03-validation-discovery/contracts/openapi-management-v1.yaml` (BR01–12, AC01/04/08/11–12).
- [X] T011 [C] Implement strict frozen contract primitives, adapter pins, sanitized scope, canonical structure attributes, schema-version guards, and forbidden-extra-field behavior in `src/data_platform/layer1/validation_discovery/contracts/v1/common.py`.
- [X] T012 [P] [C] Implement `ValidationResultV1`, ordered `ValidationStepResultV1`, `DiscoveryResultV1`, and coverage models in `src/data_platform/layer1/validation_discovery/contracts/v1/runs.py` (BR01–05, AC01–04/09/12).
- [X] T013 [P] [C] Implement M03-owned `TechnicalDiscoveryPageV1` with strict page/cursor/item bindings and allowlisted metadata in `src/data_platform/layer1/validation_discovery/contracts/v1/discovery.py` (BR05/08, AC03/05/09/12).
- [X] T014 [P] [C] Implement `ObservedHealthV1` and closed observed-status semantics in `src/data_platform/layer1/validation_discovery/contracts/v1/health.py` (BR02–03, AC02–03/12).
- [X] T015 [P] [C] Implement immutable `SourceManifestV1`, inline/external structure union, provenance, fingerprint, and lifecycle models in `src/data_platform/layer1/validation_discovery/contracts/v1/manifests.py` (BR06–09/14, AC05–08/14).
- [X] T016 [P] [C] Implement `ConnectorReadReferenceV1` and sanitized resolve-view models in `src/data_platform/layer1/validation_discovery/contracts/v1/references.py` (BR10–12, AC07/11–12).
- [X] T017 [P] [C] Implement `M03PublicationFactV1` and `ReferenceRevokeOutcomeV2` in `src/data_platform/layer1/validation_discovery/contracts/v1/publication.py` (BR10/12, AC07–11/13).
- [X] T018 [P] [C] Implement the six strict M03 event envelope/payload variants with aggregate version and dedupe identity in `src/data_platform/layer1/validation_discovery/contracts/v1/events.py` (BR13, AC06–08/10–13).
- [X] T019 [P] [C] Implement `ProblemDetailsV2`, the reviewed M03 error catalog, and safe failure metadata in `src/data_platform/layer1/validation_discovery/contracts/v2/problems.py` (BR01–14, §19, AC01–14).
- [X] T020 [C] Export only reviewed public contract types and versions from `src/data_platform/layer1/validation_discovery/contracts/__init__.py`, `src/data_platform/layer1/validation_discovery/contracts/v1/__init__.py`, and `src/data_platform/layer1/validation_discovery/contracts/v2/__init__.py`.
- [X] T021 [C] Replace the duplicate M02 discovery DTO with an explicit re-export/producer mapping to the M03-owned L1-C05 contract in `src/data_platform/layer1/connector_adapters/contracts/v1/discovery.py` and `src/data_platform/layer1/connector_adapters/contracts/v1/__init__.py` without importing M03 internals.
- [X] T022 [P] [T] Validate all M03 Draft 2020-12 schemas/examples, local references, formats, version literals, size bounds, conditional states, and forbidden extra/sensitive fields in `tests/layer1/contract/validation_discovery/test_json_schemas.py`.
- [X] T023 [P] [T] Validate strict runtime-model/schema parity, round trips, enum/state rejection, inline/external manifest variants, and v1/v2 migration fixtures in `tests/layer1/contract/validation_discovery/test_contract_models.py`.
- [X] T024 [P] [T] Validate the 14 OpenAPI operations, parameters, headers, media types, status codes, external references, and secret-free responses in `tests/layer1/contract/validation_discovery/test_management_openapi.py`.
- [X] T025 [P] [T] Add M01/M02/Layer 2 producer-consumer compatibility fixtures for C05, publication facts, revoke outcome v1→v2, read references, health, and event dedupe in `tests/layer1/contract/validation_discovery/test_consumer_compatibility.py`.
- [X] T026 [C] Record contract review results, compatibility/migration decisions, example inventory, and unresolved approvals in `specs/003-l1-m03-validation-discovery/contracts/README.md`; keep unapproved contracts DRAFT.

**Contract checkpoint**: T001–T026 are blocking. Machine verification and M01/M02/Layer 2 consumer review must succeed before T027 begins. A DRAFT schema is non-executable and non-published.

## Phase 2 — Domain

- [X] T027 [D] Create the M03 module/domain boundaries and explicit public marker in `src/data_platform/layer1/validation_discovery/__init__.py` and `src/data_platform/layer1/validation_discovery/domain/__init__.py`.
- [X] T028 [D] Implement framework-free UUID/config/adapter/policy snapshot values, closed states, budgets, deadlines, retryability, and domain failures in `src/data_platform/layer1/validation_discovery/domain/errors.py` and `src/data_platform/layer1/validation_discovery/domain/values.py`.
- [X] T029 [D] Implement validation/discovery aggregate state machines, immutable queue snapshots, attempts, worker lease claims, terminal compare-and-set semantics, and active-run uniqueness decisions in `src/data_platform/layer1/validation_discovery/domain/runs.py` (BR01/04–05, AC01/04/09).
- [X] T030 [P] [D] Implement the seven-step validation order, short-circuit, bounded retry/deadline policy, normalized failure mapping, and health transition rules in `src/data_platform/layer1/validation_discovery/domain/validation.py` (BR02, AC02–03).
- [X] T031 [P] [D] Implement the evidence allowlist, native-error fingerprint, sanitization-before-size, 32 KiB truncation, and prohibited-content rejection in `src/data_platform/layer1/validation_discovery/domain/evidence.py` (BR03, AC02/12).
- [X] T032 [D] Implement discovery page identity/fingerprint acceptance, identical replay, corruption rejection, coverage merge, checkpoint, budget, partial, cursor-expiry, and exact-snapshot resume rules in `src/data_platform/layer1/validation_discovery/domain/discovery.py` (BR04–05, AC04/09).
- [X] T033 [D] Implement `sha256-canonical-json-v1` primitives for NFC, LF, canonical numbers, UTF-8 key order, UTC time, meaningful nulls, stable identity ordering, duplicate detection, and volatile-field exclusion in `src/data_platform/layer1/validation_discovery/domain/canonicalization.py` (BR06–07, AC05/14).
- [X] T034 [P] [D] Implement PostgreSQL relation/column/constraint/index canonical field and stable-identity rules in `src/data_platform/layer1/validation_discovery/domain/source_rules/postgresql.py` (BR08, AC03/05/07–08).
- [X] T035 [P] [D] Implement MongoDB collection/view/options/declared-validator/index rules without document inference in `src/data_platform/layer1/validation_discovery/domain/source_rules/mongodb.py` (BR08, AC05/12).
- [X] T036 [P] [D] Implement S3-compatible and Google Drive object/file identity, version/checksum fallback, MIME, size, and modified-time rules without content reads in `src/data_platform/layer1/validation_discovery/domain/source_rules/object_storage.py` (BR08, AC05/09/12).
- [X] T037 [P] [D] Implement REST/OpenAPI normalized server/path/method/operation/schema/security rules without business invocation in `src/data_platform/layer1/validation_discovery/domain/source_rules/rest_openapi.py` (BR08, AC05/12).
- [X] T038 [P] [D] Implement MCP revision/capability/resource/template/tool/prompt descriptor rules that exclude `resources/read`, `tools/call`, and execution results in `src/data_platform/layer1/validation_discovery/domain/source_rules/mcp.py` (BR08, AC05/12).
- [X] T039 [D] Export the exact six-source canonical rule registry and reject unsupported/ambiguous item kinds in `src/data_platform/layer1/validation_discovery/domain/source_rules/__init__.py` (BR08, AC05/12).
- [X] T040 [D] Implement safe structural diff and precedence for `INITIAL`, `NO_CHANGE`, `CONFIG_ONLY`, `NON_BREAKING`, `BREAKING`, informational-only changes, and remove+add rename handling in `src/data_platform/layer1/validation_discovery/domain/classification.py` (BR09, AC06–08).
- [X] T041 [P] [D] Implement immutable candidate/manifest values, one-current/version invariants, inline/external artefact rules, provenance, and supersession-only lifecycle mutation in `src/data_platform/layer1/validation_discovery/domain/manifests.py` (BR06/10/14, AC06–08/14).
- [X] T042 [P] [D] Implement read-reference issue/resolve/renew/revoke/expire invariants, 24-hour TTL, exact bindings, capability subset, and no-reactivation rule in `src/data_platform/layer1/validation_discovery/domain/references.py` (BR10–12, AC07/11–12).
- [X] T043 [D] Implement publication gate aggregation, breaking acknowledgement, 900-second candidate age, NO_CHANGE bypass, deterministic cutover decisions, and canonical receipt values in `src/data_platform/layer1/validation_discovery/domain/publication.py` (BR10, AC06–10).
- [X] T044 [P] [D] Implement inbox/outbox aggregate-version dedupe and exactly-once-effect rules over at-least-once delivery in `src/data_platform/layer1/validation_discovery/domain/delivery.py` (BR12–13, AC10–13).
- [X] T045 [P] [D] Implement lifetime/90-day/24-hour retention classes, eligibility, batch cleanup, provenance preservation, and recomputation inputs in `src/data_platform/layer1/validation_discovery/domain/retention.py` (BR14, AC14).

**Domain checkpoint**: T027–T045 contain no FastAPI, Pydantic, SQLAlchemy, Celery, Redis, Psycopg, provider SDK, M01/M02 internal, ORM, or repository import.

## Phase 3 — Application and ports

- [X] T046 [A] Implement application command/query models, request metadata, immutable upstream snapshots, safe projections, and canonical result receipts in `src/data_platform/layer1/validation_discovery/application/models.py`.
- [X] T047 [P] [A] Implement organization/role/action/audience authorization and non-disclosing foreign-resource denial in `src/data_platform/layer1/validation_discovery/application/authorization.py` (BR01/04/10–12, AC04/08/11–12).
- [X] T048 [P] [A] Define M03-owned run, page/checkpoint, candidate/manifest, reference, receipt, inbox, audit, outbox, and transaction unit-of-work ports in `src/data_platform/layer1/validation_discovery/application/ports/persistence.py`.
- [X] T049 [P] [A] Define public M01 source/config snapshot, lifecycle, health projection, and publication-participant ports with versioned DTOs only in `src/data_platform/layer1/validation_discovery/application/ports/source_registry.py`.
- [X] T050 [P] [A] Define M02 exact-descriptor, technical-validation, technical-discovery-page, normalized-error, and PostgreSQL conformance ports without native client types in `src/data_platform/layer1/validation_discovery/application/ports/connectors.py`.
- [X] T051 [P] [A] Define secret-reference resolution, pre/post-DNS egress, TLS verification, safe alerting, and operation-scope cleanup ports in `src/data_platform/layer1/validation_discovery/application/ports/security.py` (BR02–03, AC02/12).
- [X] T052 [P] [A] Define immutable artefact put/get/checksum/delete-candidate operations and streaming interfaces in `src/data_platform/layer1/validation_discovery/application/ports/artefacts.py` (BR06/14, AC14).
- [X] T053 [P] [A] Define clock, UUIDv7, queue wake-up, event publisher, metrics/trace, and bounded execution ports in `src/data_platform/layer1/validation_discovery/application/ports/runtime.py`.
- [X] T054 [A] Define the M03-owned atomic publication transaction/coordinator port and participant outcomes without exposing sessions, repositories, or ORM entities in `src/data_platform/layer1/validation_discovery/application/ports/publication.py` (BR10, AC10).
- [X] T055 [A] Define the M01-owned `SourcePublicationParticipant` protocol and exact M03 fact/result contract in `src/data_platform/layer1/source_registry/application/ports/publication.py` (BR10, AC07–10).
- [X] T056 [A] Implement validation request creation with authorization, exact M01/M02 snapshot gates, active-run exclusion, idempotency, durable queueing, and wake-up intent in `src/data_platform/layer1/validation_discovery/application/commands/request_validation.py` (BR01, AC01).
- [X] T057 [A] Implement worker-owned validation execution, seven ordered steps, secret/TLS/egress sequencing, bounded retry, sanitized evidence, health projection, terminal event, and cleanup in `src/data_platform/layer1/validation_discovery/application/commands/execute_validation.py` (BR02–03/13, AC01–03/12–13).
- [X] T058 [P] [A] Implement validation cancellation/expiry with first-terminal-wins and no duplicate effect in `src/data_platform/layer1/validation_discovery/application/commands/cancel_validation.py` (BR01/13, AC01).
- [X] T059 [A] Implement discovery request creation with exact successful validation ≤900 seconds, snapshot/adapter/lifecycle checks, active-run exclusion, idempotency, and no-mutation rejection in `src/data_platform/layer1/validation_discovery/application/commands/request_discovery.py` (BR04, AC04).
- [X] T060 [A] Implement discovery worker execution with M02-only normalized pages, transactional page acceptance/checkpointing, bounded streaming, partial outcomes, candidate handoff, and terminal event in `src/data_platform/layer1/validation_discovery/application/commands/execute_discovery.py` (BR05/08/13, AC01/03/05/09/12–13).
- [X] T061 [P] [A] Implement explicit PARTIAL resume plus discovery cancel/expiry while preserving the original config/adapter/policy/budget snapshot in `src/data_platform/layer1/validation_discovery/application/commands/resume_discovery.py` and `src/data_platform/layer1/validation_discovery/application/commands/cancel_discovery.py` (BR05, AC01/09).
- [X] T062 [A] Implement streaming candidate assembly, duplicate-identity validation, canonical bytes/hash, current-manifest comparison, safe diff, provenance, inline/external selection, and READY/REJECTED/EXPIRED outcome in `src/data_platform/layer1/validation_discovery/application/commands/build_candidate.py` (BR06–09/14, AC05–09/14).
- [X] T063 [A] Implement publication orchestration with immediate revalidation, NO_CHANGE behavior, public M01/M03 participants, one commit, deterministic receipt, and rollback/replay semantics in `src/data_platform/layer1/validation_discovery/application/commands/publish_candidate.py` (BR10/13, AC06–10/13).
- [X] T064 [A] Implement the M01-owned source/config publication participant that locks and writes only M01 lifecycle/audit/outbox state inside the supplied transaction in `src/data_platform/layer1/source_registry/application/commands/participate_publish.py` (BR10, AC07–10).
- [X] T065 [P] [A] Implement reference resolve with organization, workload identity, `layer2-ingestion` audience, source/config/manifest/adapter/capability/expiry gates and secret-reference-only output in `src/data_platform/layer1/validation_discovery/application/commands/resolve_reference.py` (BR11–12, AC11–12).
- [X] T066 [P] [A] Implement atomic reference renew/direct revoke/expiry with new IDs, one active result, committed-revoke precedence, audit, and events in `src/data_platform/layer1/validation_discovery/application/commands/manage_reference.py` (BR11–13, AC11–13).
- [X] T067 [A] Implement idempotent `ReferenceRevokeRequestedV1` acceptance/application and truthful `ReferenceRevokeOutcomeV2` production for exact/null config scopes in `src/data_platform/layer1/validation_discovery/application/commands/consume_revoke_intent.py` (BR12–13, AC11/13).
- [X] T068 [P] [A] Implement canonical request hashing, 24-hour command receipts, equal replay, changed-request conflict, and safe result restoration in `src/data_platform/layer1/validation_discovery/application/idempotency.py` (BR01/10, AC01/10).
- [X] T069 [P] [A] Implement organization-scoped validation/discovery detail/history/steps/coverage queries and allowed-action/blocked-publication projections in `src/data_platform/layer1/validation_discovery/application/queries/runs.py` (BR02/05/10, AC01–04/08–09/12).
- [X] T070 [P] [A] Implement current/history manifest, safe diff, observed health, reference status, and provenance projections with stable cursor pagination in `src/data_platform/layer1/validation_discovery/application/queries/artefacts.py` (BR06/11/14, AC06–08/11–12/14).
- [X] T071 [P] [A] Implement audited bounded evidence/receipt cleanup and published-fingerprint recomputation against retained provenance in `src/data_platform/layer1/validation_discovery/application/commands/retention.py` (BR14, AC14).
- [X] T072 [P] [A] Implement canonical six-event construction, aggregate-version allocation, outbox append, and event-specific emission rules including NO_CHANGE exclusions in `src/data_platform/layer1/validation_discovery/application/events.py` (BR13, AC06–08/10–13).
- [X] T073 [A] Upgrade M01 external projection consumption to `ObservedHealthV1` and `ReferenceRevokeOutcomeV2` while retaining v1 migration readability in `src/data_platform/layer1/source_registry/application/commands/project_external_facts.py` (BR02/12, AC11–13).
- [X] T074 [A] Export only reviewed M03 commands, queries, ports, and models from `src/data_platform/layer1/validation_discovery/application/__init__.py`, `src/data_platform/layer1/validation_discovery/application/commands/__init__.py`, `src/data_platform/layer1/validation_discovery/application/queries/__init__.py`, and `src/data_platform/layer1/validation_discovery/application/ports/__init__.py`.

**Application checkpoint**: T046–T074 compile only against reviewed public contracts and ports. M03 owns orchestration; M01 owns its participant and tables; M02 owns provider behavior; no module receives another module’s repository or ORM model.

## Phase 4 — Infrastructure and adapters

- [X] T075 [I] Define the thirteen M03-owned `layer1_integration.m03_*` tables, checks, partial unique indexes, immutable fields, lease columns, and naming metadata in `src/data_platform/layer1/validation_discovery/infrastructure/db/models.py`.
- [X] T076 [I] Implement explicit domain/row mapping, typed JSONB, UTC normalization, immutable reconstruction, and no ORM leakage in `src/data_platform/layer1/validation_discovery/infrastructure/db/mappers.py`.
- [X] T077 [I] Implement conditional run claims/lease recovery, first-terminal-wins transitions, active-run uniqueness, ordered steps, and health persistence in `src/data_platform/layer1/validation_discovery/infrastructure/db/run_repository.py` (BR01–04, AC01–04).
- [X] T078 [P] [I] Implement transactional page receipt/checkpoint/coverage/candidate persistence with identical replay and changed-content conflict in `src/data_platform/layer1/validation_discovery/infrastructure/db/discovery_repository.py` (BR05–09, AC05–09).
- [X] T079 [P] [I] Implement manifest version allocation/current supersession, immutable content/provenance, reference issue/terminal transitions, and stable history queries in `src/data_platform/layer1/validation_discovery/infrastructure/db/artefact_repository.py` (BR06/10–12/14, AC06–08/11/14).
- [X] T080 [P] [I] Implement scoped command receipt and inbox dedupe persistence with request/payload hashes, expiry, aggregate ordering, and canonical outcome replay in `src/data_platform/layer1/validation_discovery/infrastructure/db/receipts.py` (BR01/10/12–13, AC01/10/13).
- [X] T081 [P] [I] Implement append-only sanitized audit persistence and reject update/delete operations in `src/data_platform/layer1/validation_discovery/infrastructure/db/audit_repository.py` (BR03/10–14, AC10–14).
- [X] T082 [P] [I] Implement transactional outbox append, canonical aggregate/version/type uniqueness, `FOR UPDATE SKIP LOCKED` claims, dispatch leases, retry release, and sent marking in `src/data_platform/layer1/validation_discovery/infrastructure/db/outbox_repository.py` (BR13, AC10/13).
- [X] T083 [I] Implement the M03 SQLAlchemy unit of work so each owned command commits or rolls back runs/pages/candidates/manifests/references/receipts/inbox/audit/outbox together in `src/data_platform/layer1/validation_discovery/infrastructure/db/unit_of_work.py`.
- [X] T084 [I] Implement the composition-owned atomic publication transaction adapter that invokes public M01/M03 participants over one PostgreSQL transaction without cross-owned writes in `src/data_platform/layer1/validation_discovery/infrastructure/db/publication_transaction.py` (BR10, AC10).
- [X] T085 [I] Add externally supplied session participation to the M01 unit of work and implement its participant adapter without exposing M01 repositories in `src/data_platform/layer1/source_registry/infrastructure/db/unit_of_work.py` and `src/data_platform/layer1/source_registry/infrastructure/db/publication_participant.py` (BR10, AC07–10).
- [X] T086 [P] [I] Implement streaming inline/immutable artefact storage, write-once checksum verification, non-secret `artifact://` references, candidate cleanup, and test adapter in `src/data_platform/layer1/validation_discovery/infrastructure/artefacts/store.py` (BR06/14, AC14).
- [X] T087 [P] [I] Implement adapters from M01 public source/config/projection façades and M02 descriptor/validation/discovery façades without internal imports in `src/data_platform/layer1/validation_discovery/infrastructure/gateways.py`.
- [X] T088 [I] Implement the M02-owned PostgreSQL metadata-only validation/discovery adapter with Psycopg, read-only/least-privilege statements, bounded pages, native-error normalization, TLS verification, and no business-row query in `src/data_platform/layer1/connector_adapters/infrastructure/postgresql/validation_discovery.py` (BR02/05/08, AC02–03/07/12, CP03).
- [X] T089 [I] Wire the PostgreSQL adapter to exact descriptor/factory bindings and operation-scoped cleanup in `src/data_platform/layer1/connector_adapters/infrastructure/postgresql/composition.py` without adding it to global composition.
- [X] T090 [P] [I] Implement injectable UUIDv7, safe clock, bounded queue wake-up, and alert/metrics adapters in `src/data_platform/layer1/validation_discovery/infrastructure/runtime.py`.
- [X] T091 [P] [I] Implement sanitize-before-sink logging/tracing and bounded low-cardinality M03 metrics without display-name/native-value labels in `src/data_platform/layer1/validation_discovery/infrastructure/observability.py` (BR03, NFR observability).
- [X] T092 [I] Create `l1m03_0001` after `l1m01_0001` with only M03 tables/constraints/indexes and an M03-only downgrade in `migrations/layer1/versions/l1m03_0001_validation_discovery.py`.
- [X] T093 [I] Extend Layer 1 Alembic metadata/head handling for the M03 revision without weakening M01 or foundation checks in `migrations/layer1/env.py` and `src/data_platform/foundation/infrastructure/db/migrations.py`.
- [X] T094 [I] Extend migration/health reporting for `l1m03_0001` and the unchanged shared schema/version table in `src/data_platform/foundation/contracts/health.py`.
- [X] T095 [I] Implement post-commit outbox dispatch plus run wake-up publication with bounded retry/release and no provider work inside the database transaction in `src/data_platform/layer1/validation_discovery/infrastructure/outbox_dispatcher.py`.
- [X] T096 [I] Export only concrete M03 adapters needed by module composition from `src/data_platform/layer1/validation_discovery/infrastructure/__init__.py` and `src/data_platform/layer1/validation_discovery/infrastructure/db/__init__.py`.

**Infrastructure checkpoint**: T075–T096 pass migration and ownership review. M03 writes only `m03_*`; M01 participant writes only `m01_*`; PostgreSQL provider work stays M02-owned; the shared transaction coordinator writes no table directly.

## Phase 5 — API, workers, and module-local composition

- [X] T097 [P] [S] Implement strict Pydantic management/Layer 2 request, result, page, receipt, diff, allowed-action, and blocked-gate schemas in `src/data_platform/layer1/validation_discovery/api/schemas.py`.
- [X] T098 [P] [S] Map authenticated organization, principal, roles, workload identity, audience, request ID, correlation ID, and idempotency key into application context in `src/data_platform/layer1/validation_discovery/api/dependencies.py`.
- [X] T099 [P] [S] Map domain/application failures to `ProblemDetailsV2` with retryability, failed gates, safe incident context, and no native/secret payload in `src/data_platform/layer1/validation_discovery/api/errors.py`.
- [X] T100 [P] [S] Implement request/get/cancel validation routes and ordered step projection behavior in `src/data_platform/layer1/validation_discovery/api/validation_routes.py` (BR01–03, AC01–03/12).
- [X] T101 [P] [S] Implement request/get/cancel/resume discovery routes with progress, coverage, checkpoint, and partial behavior in `src/data_platform/layer1/validation_discovery/api/discovery_routes.py` (BR04–05, AC04/09/12).
- [X] T102 [P] [S] Implement publish, current/history manifest, safe diff, observed-health, and allowed-action routes in `src/data_platform/layer1/validation_discovery/api/manifest_routes.py` (BR06–10/14, AC05–10/14).
- [X] T103 [P] [S] Implement Layer 2 audience-only reference status/resolve/renew/revoke routes with 410 terminal errors and secret-reference-only output in `src/data_platform/layer1/validation_discovery/api/reference_routes.py` (BR11–12, AC11–12).
- [X] T104 [S] Assemble/export the versioned M03 router matching the DRAFT OpenAPI without mounting it in the foundation app in `src/data_platform/layer1/validation_discovery/api/router.py` and `src/data_platform/layer1/validation_discovery/api/__init__.py`.
- [X] T105 [P] [S] Implement validation and discovery Celery task shells that claim durable leases, invoke application commands, and treat redelivery as expected in `src/data_platform/layer1/validation_discovery/workers/run_tasks.py` (BR01–05/13, AC01–04/09/13).
- [X] T106 [P] [S] Implement revoke-intent inbox, reference-expiry, retention-cleanup, and outbox-dispatch task shells with bounded batches in `src/data_platform/layer1/validation_discovery/workers/maintenance_tasks.py` (BR11–14, AC11/13–14).
- [X] T107 [S] Export only reviewed worker entry points from `src/data_platform/layer1/validation_discovery/workers/__init__.py`.
- [X] T108 [S] Build module-local API/worker/CP03 composition from reviewed M01/M02/security/artefact/runtime adapters and public publication participants in `src/data_platform/layer1/validation_discovery/composition.py`; keep `src/data_platform/layer1/composition.py` and global bootstrap disabled.
- [X] T109 [S] Extend architecture checking for `validation_discovery` and M02 PostgreSQL infrastructure while enforcing dependency direction, public-contract-only imports, table ownership, and unchanged global activation in `scripts/check_architecture.py`.

**Surface checkpoint**: T097–T109 expose module-local surfaces only. `LAYER1_IMPLEMENTED` remains `False`; no foundation/global mount is authorized before CP03 approval.

## Phase 6 — Tests

- [X] T110 [P] [T] Cover validation/discovery state transitions, immutable snapshots, active-run exclusion, lease recovery, first-terminal-wins, and terminal non-regression in `tests/layer1/unit/validation_discovery/test_runs.py` (BR01/04–05, AC01/04/09).
- [X] T111 [P] [T] Cover all seven validation steps, failure short-circuit, health mappings, retryable/non-retryable codes, deadline boundaries, and credential-after-TLS ordering in `tests/layer1/unit/validation_discovery/test_validation.py` (BR02, AC02–03).
- [X] T112 [P] [T] Cover evidence allowlist, native exception fingerprinting, sanitize-before-size, exactly 32 KiB boundary, truthful truncation, and prohibited data rejection in `tests/layer1/unit/validation_discovery/test_evidence.py` (BR03, AC02/12).
- [X] T113 [P] [T] Cover page replay/corruption, page/count/byte bounds, checkpoint/coverage merge, partial reasons, cursor expiry, budget exhaustion, and exact-snapshot resume in `tests/layer1/unit/validation_discovery/test_discovery.py` (BR04–05, AC04/09).
- [X] T114 [P] [T] Property-test NFC/LF/numbers/UTC/null/key/identity ordering across 100 permutations, duplicate identities, volatile exclusions, and stable SHA-256 with persisted failing seeds in `tests/layer1/unit/validation_discovery/test_canonicalization.py` (BR06–07, AC05/14).
- [X] T115 [P] [T] Parameterize six-source canonical fields plus forbidden PostgreSQL row, Mongo document inference, object/file content, REST business invocation, and MCP execution in `tests/layer1/unit/validation_discovery/test_source_rules.py` (BR08, AC03/05/07/09/12).
- [X] T116 [P] [T] Cover `INITIAL`, `NO_CHANGE`, `CONFIG_ONLY`, `NON_BREAKING`, `BREAKING`, informational-only precedence, incompatible types/requiredness, removals, and rename-as-remove-add in `tests/layer1/unit/validation_discovery/test_classification.py` (BR09, AC06–08).
- [X] T117 [P] [T] Cover manifest immutability/version/current rules, inline/external 10 MiB boundary, provenance, reference TTL/states/renew/revoke/expire, and exact bindings in `tests/layer1/unit/validation_discovery/test_artefacts.py` (BR06/10–12/14, AC06–08/11–12/14).
- [X] T118 [P] [T] Cover every publication gate, age boundaries, breaking acknowledgement, NO_CHANGE bypass, deterministic write set, receipt, event selection, and rollback decision in `tests/layer1/unit/validation_discovery/test_publication.py` (BR10/13, AC06–10/13).
- [X] T119 [P] [T] Cover request validation/discovery authorization, upstream snapshot failures, idempotency replay/conflict, health projection, partial resume, query scoping, and allowed actions with in-memory ports in `tests/layer1/unit/validation_discovery/test_application.py` (BR01–05, AC01–04/09/12).
- [X] T120 [P] [T] Cover resolve/renew/revoke/expiry, audience/tenant denial, null-config revoke, duplicate intents, renew/revoke race, outbox rules, and retention/recompute application flows in `tests/layer1/unit/validation_discovery/test_reference_delivery_retention.py` (BR11–14, AC11–14).
- [X] T121 [P] [T] Prove the M01 participant consumes exact M03 facts, writes only M01 state, remains compatible with v1 history, and projects health/revoke v2 without lifecycle drift in `tests/layer1/unit/source_registry/test_m03_coordination.py` (BR02/10/12, AC07–11/13).
- [X] T122 [P] [T] Prove framework-free domain, API→application→domain direction, public-contract-only M01/M02 access, no cross-module ORM/repository/FK imports, M02 provider ownership, and disabled global composition in `tests/layer1/architecture/test_validation_discovery_boundaries.py`.
- [ ] T123 [P] [T] Verify all thirteen mappings, partial unique/check constraints, immutable rows, stable queries, receipts/inbox/audit/outbox leases, and module-owned writes against PostgreSQL in `tests/layer1/integration/validation_discovery/test_persistence.py`.
- [ ] T124 [P] [T] Verify foundation + M01 + `l1m03_0001` upgrade from empty/M01 head, repeatability, heads/version table, M03-only downgrade isolation, and schema preservation in `tests/layer1/integration/validation_discovery/test_migrations.py`.
- [ ] T125 [P] [T] Race worker claims, cancel/complete, active-run creation, page acceptance, manifest version allocation, reference renewal/revoke, and outbox claims in `tests/layer1/integration/validation_discovery/test_concurrency.py` (AC01/09–11/13).
- [ ] T126 [P] [T] Inject worker death, expired lease/cursor, rate limit, duplicate/changed pages, and resume crashes to prove deterministic recovery without silent restart or duplicate effects in `tests/layer1/integration/validation_discovery/test_paging_and_recovery.py` (AC01/09/13).
- [ ] T127 [P] [T] Inject failure at every mandatory M01/M03 publication effect plus lost response/dispatcher sent-mark crash to prove one commit, total rollback, one receipt/outbox row, and exactly-once consumer effect in `tests/layer1/integration/validation_discovery/test_atomicity_and_delivery.py` (AC10/13).
- [ ] T128 [P] [T] Exercise all 14 routes, roles/audiences, statuses, headers, pagination, allowed actions, 410 states, safe problems, payload limits, and unknown-field rejection through the module-local app in `tests/layer1/integration/validation_discovery/test_management_api.py`.
- [ ] T129 [P] [T] Verify the M02 PostgreSQL adapter uses metadata-only least-privilege statements, stable bounded pages, TLS, normalized errors, cleanup, and no business-table query in `tests/layer1/integration/connector_adapters/test_postgresql_validation_discovery.py` (AC02–03/07/12, CP03).
- [ ] T130 [P] [T] PENDING_EXTERNAL — deterministic worker/redelivery coverage passes in `tests/layer1/integration/validation_discovery/test_workers.py`; real Redis/Celery redelivery, durable lease and outage rehearsal remains CP-L1-F evidence (AC01/09/11/13–14).
- [ ] T131 [P] [T] PENDING_EXTERNAL — the 12-test security marker and sanitization suite pass; deployment TLS/egress plus cross-sink canary evidence still requires the reference environment (AC02–03/12).
- [ ] T132 [P] [T] OUT_OF_CURRENT_SCOPE for six-provider performance sign-off — the current completion scope measures MongoDB and Google Drive only. Deterministic payload/budget tests pass; thesis-scale live p95/resource evidence is retained under CP-L1-F.
- [ ] T133 [P] [T] PENDING_EXTERNAL — retention/checksum round-trip tests pass, but a real recoverable PostgreSQL backup/restore rehearsal and retained audit evidence are missing (BR14, AC14).
- [ ] T134 [T] SUPERSEDED — the PostgreSQL golden path is CP03-v1 historical evidence. CP03-v2 now requires independent live MongoDB Atlas and Google Drive UI-to-recovery journeys tracked by L5-M02 T093/T094 and CP-L1-A through CP-L1-F.

**Test checkpoint**: T110–T134 must pass with no skip, xfail, placeholder, fake PostgreSQL checkpoint, or hidden provider retry. Unit/application branch coverage for M03 is at least 90%; repository-wide coverage remains at least the configured threshold.

## Phase 7 — Verification and evidence

- [ ] T135 [T] Run formatting, lint, strict typing, contract, unit, architecture, M01/M02 regression, and coverage gates from `specs/003-l1-m03-validation-discovery/quickstart.md`; record exact immutable commands/results in `integration/layer1/evidence/l1-m03-domain-application-gates.md`.
- [X] T136 [P] [T] Run schema/example/OpenAPI/model/producer-consumer compatibility and migration-diff checks; record versions, hashes, and outcomes in `integration/layer1/evidence/l1-m03-contract-gates.md`.
- [ ] T137 [T] Run fresh/M01-head migrations, PostgreSQL persistence/concurrency/fault/recovery/worker/restore suites, and record database identity plus row/effect counts in `integration/layer1/evidence/l1-m03-postgresql-integration.md`.
- [ ] T138 [T] Run secret-canary, tenant/audience, TLS/egress, prohibited-operation, latency/resource/payload/cardinality suites in the documented reference environment and record results in `integration/layer1/evidence/l1-m03-security-performance.md`.
- [ ] T139 [T] Run the CP03 PostgreSQL journey only after T135–T138 are green and record inputs, correlation trace, state/event samples, no-business-read proof, secret scan, compatibility state, and stop/go result in `integration/layer1/evidence/l1-cp03-postgresql-layer1.md`.
- [X] T140 [E] Replace planned mappings with exact task/code/test/evidence links for every BR01–BR14, AC01–AC14, NFR, contract, and checkpoint assertion in `specs/003-l1-m03-validation-discovery/traceability.md`.
- [X] T141 [E] Add L1-M03 requirement→contract→task→test→evidence mappings and current M01/M02 dependency maturity to `integration/layer1/traceability.md`.
- [X] T142 [E] Reconcile M03 contract ownership/maturity and v1/v2 migration outcomes in `integration/layer1/contract-registry.md`, preserving DRAFT for anything not actually reviewed.
- [X] T143 [E] Index all five M03/CP03 evidence documents with commit, environment, timestamps, and limitations in `integration/layer1/evidence/README.md`.
- [X] T144 [E] Update `integration/layer1/checkpoints.md` with the demonstrated CP03 result only after explicit approval; otherwise retain DRAFT/NOT PASS and enumerate the failed, deferred, or unapproved gates.

**Evidence checkpoint**: T135–T144 are last. Evidence records observed results only. A skipped/xfail test, deterministic fake, schema existence, manually asserted demo, or unapproved contract cannot support CP03 PASS or global activation.

## Dependencies

- T001–T026 form the blocking contract checkpoint. T002–T010 follow T001 and may proceed in parallel; T011 precedes T012–T019; T020 follows T012–T019; T021 follows T013/T020; T022–T025 follow the matching schemas/models; T026 follows T022–T025 and review.
- T027 starts only after the contract checkpoint. T028 precedes T029–T045; T029 precedes T030–T032; T033 precedes T034–T040; T039 follows T034–T038; T041–T045 consume T29–T40 as applicable.
- T046–T055 follow the domain checkpoint and matching contracts. T048–T055 precede every command/query that consumes those ports.
- T056–T058 follow T029–T031 and T046–T053. T059–T061 follow T032 and the validation use cases. T062 follows T033–T041 plus discovery execution. T063 follows T043–T044, T054–T055, T062, and T068/T072. T064 follows T055. T065–T067 follow T042/T044 and matching ports. T073 follows T014/T017 and M01 consumer review. T074 is last in Phase 3.
- T075 precedes T076–T085; T076 precedes repositories. T077–T082 precede T083; T083 plus T085 precede T084. T086–T091 follow their ports. T092 follows T075 and precedes T093–T094. T095 follows T082/T090. T096 is last in Phase 4.
- T088–T089 are coordinated M02-owned dependencies and must pass M02 owner review before CP03; M03 must not absorb their provider logic.
- T097–T103 follow the application checkpoint; T104 follows all routes. T105–T107 follow T083/T095 and application commands. T108 follows infrastructure and surfaces; T109 follows the final package layout.
- T110–T122 follow the corresponding source tasks and module-local composition. T123–T133 follow migrations/infrastructure/surfaces as applicable. T134 follows T122–T133 and all earlier checkpoints.
- T135 follows all implementation and test tasks. T136 may run in parallel with T135; T137 follows T124–T130/T133; T138 follows T129–T132; T139 follows T135–T138. T140–T144 follow T139 and are the final sequential evidence updates.

## Parallel opportunities

- T002–T010 can run in parallel after T001 because they touch separate contract groups.
- T012–T019 can run in parallel after T011; T022–T025 can run in parallel after their matching runtime models.
- T030–T031 can run in parallel after T028/T029; T034–T038 can run in parallel after T033; T041/T042/T044/T045 can run in parallel once their direct domain prerequisites exist.
- T047–T053 can run in parallel after T046; T056/T058, T059, T065/T066, T068–T072 can run in parallel when their exact ports/domain prerequisites are complete.
- T077–T082, T086/T087/T090/T091, and the coordinated T088 can run in parallel after models/ports; T092 can run in parallel with non-database adapters after T075.
- T097–T103 and T105–T106 can run in parallel after their prerequisites because they touch separate route/worker files.
- T110–T133 are parallelizable by file after their corresponding implementation and infrastructure dependency; T134 is deliberately serial and last in the test phase.
- T135/T136 may run in parallel. Database evidence T137, security/performance evidence T138, CP03 evidence T139, and registry/checkpoint updates T140–T144 are deliberately ordered.

## Requirement coverage

| Requirement group | Implementation tasks | Test tasks | Evidence tasks |
| --- | --- | --- | --- |
| BR01, AC01 | T002/T012, T028–T029, T048–T053, T056–T058, T068, T075/T077/T080/T083, T100/T105 | T022–T025, T110/T119/T123/T125–T128/T130/T134 | T135–T141/T144 |
| BR02, BR03; AC02, AC03, AC12 | T002/T004/T012/T014/T019, T030–T031, T047/T050–T053/T057/T072, T077/T087–T091, T097–T100/T105 | T022–T025, T111–T112/T115/T119/T128–T132/T134 | T135–T141/T144 |
| BR04, AC04 | T002/T012, T029/T032, T049–T050/T053/T059, T077, T101/T105 | T110/T113/T119/T123/T125/T128/T134 | T135/T137/T139–T141/T144 |
| BR05; AC01, AC09 | T002–T003/T012–T013, T029/T032, T048/T050/T053/T060–T061, T078/T083/T087–T089, T101/T105 | T022–T025, T110/T113/T119/T123/T125–T130/T132/T134 | T135–T141/T144 |
| BR06, BR07, BR08; AC05, AC14 | T003/T005/T013/T015, T033–T039/T041, T052/T060/T062, T078–T079/T086–T089, T102 | T022–T025, T114–T117/T123/T126/T129/T132–T134 | T135–T141/T144 |
| BR09; AC06, AC07, AC08 | T005/T015, T040–T041/T043, T062–T063/T072, T079/T084, T102 | T022–T025, T114/T116–T118/T127–T128/T134 | T135–T141/T144 |
| BR10; AC06, AC07, AC08, AC09, AC10, AC13 | T006–T008/T016–T018, T041–T044, T049/T054–T055/T062–T064/T068/T072, T079–T085/T095, T102 | T022–T025, T117–T121/T123/T125/T127–T128/T134 | T135–T144 |
| BR11; AC11, AC12 | T006/T016, T042, T047/T049–T053/T065–T066, T079/T086–T091, T103/T106 | T022–T025, T117/T120/T123/T125/T128/T131/T134 | T135–T141/T144 |
| BR12; AC11, AC12, AC13 | T006–T007/T016–T017, T042/T044, T049/T065–T067/T073, T079–T085/T095, T103/T106 | T022–T025, T120–T121/T123/T125/T127–T131/T134 | T135–T144 |
| BR13; AC06, AC07, AC08, AC09, AC10, AC11, AC12, AC13 | T008/T018, T044, T053/T057/T060/T063/T066–T067/T072, T080–T082/T095, T105–T106 | T022–T025, T118/T120/T123/T125/T127/T130/T134 | T135–T144 |
| BR14, AC14 | T005/T015, T033/T041/T045, T052/T062/T070–T071, T079/T081/T086, T102/T106 | T022–T025, T114/T117/T120/T123/T132–T134 | T135–T141/T143–T144 |
| Security/privacy NFR | T009/T019, T031, T047/T051, T057/T065, T086–T091, T098–T103 | T112/T115/T122/T128–T131/T134 | T135/T138–T141/T144 |
| Performance/resource NFR | T003/T005, T029–T033, T052–T053/T060/T062, T077–T079/T086/T088/T090–T091 | T113–T115/T123/T126/T129–T133/T134 | T137–T141/T144 |
| Reliability/delivery NFR | T029/T032/T043–T045, T048/T054/T056–T072, T075–T085/T092–T095, T105–T108 | T110/T113/T118–T130/T133–T134 | T135–T144 |
| L1-CP03 | T001–T109 | T110–T134 | T135–T144 |

## Done when

- [ ] Every task has a unique ID, architecture label, actionable description, and exact file path.
- [ ] Contract checkpoint is reviewed and machine-verifiable before domain/application implementation.
- [ ] Domain is framework-free; ports precede adapters; migrations precede dependent integration tests.
- [ ] M03 writes only `m03_*`; coordinated M01/M02 changes remain owned and reviewed by those modules.
- [ ] Atomic publication, page replay, reference lifecycle, retention, and at-least-once/exactly-once-effect behavior have real PostgreSQL evidence.
- [ ] Every BR01–BR14, AC01–AC14, NFR, and CP03 assertion maps to implementation, tests, and evidence.
- [ ] No skipped/xfail test, fake PostgreSQL checkpoint, schema existence, or manual demo is counted as completion evidence.
- [ ] DRAFT contracts are not described as published; CP03 and global activation change only after explicit approval.

## 2026-10-16 Convergence — Wave A durable validation/discovery

- [ ] T145 [C] Extend canonical M03 behavior/contracts for explicit Wave A run requests, progress, correlation, cancellation, retry/resume, Mongo observed models and bounded file eligibility evidence in `specs/003-l1-m03-validation-discovery/spec.md`, `data-model.md` and `contracts/`.
- [ ] T146 [A] Adapt M02 Wave A results into M03 validation/discovery runs while preserving the conservative `NEEDS_REVIEW` default and M03 ownership in `src/data_platform/layer1/validation_discovery/application/`.
- [ ] T147 [I] Compose durable execution, result persistence and restart-safe polling for Wave A in `src/data_platform/layer1/validation_discovery/composition.py`, `infrastructure/` and `workers/`.
- [ ] T148 [T] Prove MongoDB model observation, file tree/eligibility, credential failure, provider timeout, cancel/retry and restart recovery in `tests/layer1/unit/validation_discovery/`, `tests/layer1/integration/validation_discovery/` and `tests/layer1/e2e/checkpoints/`.
- [ ] T149 [E] Record M03 Wave A traces, negative structured-file evidence and CP03-v2 limitations in `specs/003-l1-m03-validation-discovery/traceability.md` and `integration/layer1/evidence/l1-m03-wave-a-runs.md`.

**Wave A dependency**: T145 → T146 → T147 → T148 → T149. M03 owns run and eligibility state; provider operations remain M02-owned.

## Phase 10: Convergence — Review, publication and Layer 2 handoff

- [ ] T150 [C] Define strict asset/model review, approval, publication receipt, manifest history, audit projection and Layer 2 handoff contracts in `specs/003-l1-m03-validation-discovery/contracts/` per O01–O08 (missing).
- [ ] T151 [D] Add fact-origin, HITL decision, candidate approval/rejection/request-changes and publication-gate invariants in `src/data_platform/layer1/validation_discovery/domain/` per O02/O04–O06 (partial).
- [ ] T152 [A] Add M03-owned asset, run, candidate, manifest, audit and handoff query/command services with actor/reason/timestamp evidence in `src/data_platform/layer1/validation_discovery/application/` per O01–O08 (missing).
- [ ] T153 [I] Persist review decisions, approval state, idempotent receipts, immutable manifest history, safe audit and handoff outbox while preserving module-owned writes in `src/data_platform/layer1/validation_discovery/infrastructure/` per O02–O08 (partial).
- [ ] T154 [T] Add NoSQL/file publication journeys and all O09 negative cases, including restart and Layer 2 consumer compatibility, in `tests/layer1/` per O09/AC2–AC9 (missing).
- [ ] T155 [E] Update M03 traceability and checkpoint evidence without claiming CP03-v2 PASS before production Wave A gates in `specs/003-l1-m03-validation-discovery/traceability.md` and `integration/layer1/evidence/l1-m03-review-publication-handoff.md` per AC10 (missing).

**Dependency**: T150 → T151 → T152 → T153 → T154 → T155. Candidate, manifest and handoff remain distinct durable records.

## Phase 11: Convergence — operational reliability

- [ ] T156 [A] Replace reference-profile run/publication state with canonical M03 application services and durable ports per H05/H07 (contradicts).
- [ ] T157 [I] Compose worker/broker restart, cursor resume, partial-page recovery, retention and handoff outbox in M03-owned infrastructure per H05 (partial).
- [ ] T158 [T] Prove provider timeout, broker interruption, stale/publish conflict, duplicate/concurrent command and retention cleanup in `tests/layer1/validation_discovery/` per H05/H09 (partial).
- [ ] T159 [T] Run fresh and upgrade migrations for M03 durable state per H07/H09 (missing).
- [ ] T160 [E] Produce final CP03-v2 evidence while leaving the checkpoint NOT PASS until both real golden paths and every gate pass per H08/H09 (missing).

**Dependency**: T150–T155 → T156 → T157 → T158/T159 → T160.

## Phase 12: Provider-neutral run snapshots and projections

- [X] T161 [C] Extend the durable run snapshot with connector identity while retaining the exact adapter pin, configuration identity/hash, policy and execution budget.
- [X] T162 [A] Replace MongoDB-specific dispatch branches with exact registry resolution and reuse the original immutable snapshot for retry/resume.
- [X] T163 [D] Generalize technical projection identity and hierarchy for database/collection/index and drive/root/folder/file without applying MongoDB eligibility rules to files.
- [X] T164 [T] Prove snapshot persistence/round-trip, retry identity, provider-neutral worker identity and common-orchestration import boundaries.
- [X] T165 [E] Record `UNAVAILABLE` publication/provider outcomes honestly; CP03-v2 remains NOT PASS.

**Dependency**: T161 → T162/T163 → T164 → T165. Historical snapshots without `connector_key` retain the documented MongoDB compatibility default.

## Phase 13: Durable Google Drive traversal

- [X] T166 [C] Define credential-free `DriveTraversalCheckpointV1` and its serialization/budget invariants.
- [X] T167 [I] Persist the traversal checkpoint after every provider page using M03-owned checkpoint storage and resume it after worker restart.
- [X] T168 [A] Enforce cancellation/deadline/page/item/byte/depth limits before the next provider call and never publish a partial candidate.
- [X] T169 [T] Prove checkpoint save/resume, cancel-before-call, partial failure, duplicate/cycle handling and immutable run snapshot behavior.
- [X] T170 [E] Record CP-L1-C automated evidence and keep the live checkpoint `PENDING_EXTERNAL`.

**Dependency**: T166 → T167 → T168 → T169 → T170.

## Phase 14: Durable provider-aware candidates

- [X] T171 [D] Bind every candidate immutably to source/configuration/discovery run, adapter pin, fact origin, provenance and eligibility policy.
- [X] T172 [A] Compare the latest durable candidate/manifest and classify INITIAL, NO_CHANGE, CONFIG_ONLY, NON_BREAKING or BREAKING before persistence.
- [X] T173 [I] Persist candidate assets/provenance across restart and fail explicitly when the current 10 MiB durable boundary is exceeded.
- [X] T174 [S] Prevent candidate writes for cancelled, expired, partial or invalid runs and reject content/credential-shaped metadata.
- [X] T175 [T] Prove deterministic checksum, diff classification, restart persistence, mixed eligibility and security invariants.
- [X] T176 [E] Record sanitized candidate and automated evidence without claiming publication.

**Dependency**: T171 → T172/T173/T174 → T175 → T176.

## Phase 15: Production review, publication and handoff

- [X] T177 [C] Extend the management contract with organization context, optimistic versions, backend allowed actions, manifest history and handoff state.
- [X] T178 [D] Enforce review resolution, candidate decision, publication binding and read-reference validity invariants.
- [X] T179 [A] Implement production facade candidate/review/decision/publish/manifest/handoff/audit capabilities.
- [X] T180 [I] Add PostgreSQL immutable artefacts, review history, idempotent receipts, manifest/reference, audit and outbox writes.
- [X] T181 [S] Update UI decisions to consume backend `allowed_actions`, surface conflicts and render manifest/handoff history.
- [X] T182 [T] Cover role, stale version, unresolved review, idempotency, tenant isolation, immutable artefact and Layer 2 credential-safety behavior.
- [X] T183 [E] Record automated CP-L1-D/E evidence and keep live PostgreSQL/provider dependencies explicit.

**Dependency**: T177 → T178/T179 → T180 → T181/T182 → T183.

## 2026-10-24 closure reconciliation

T145–T160 are historical convergence rows and are `SUPERSEDED` where T161–T183 provide the
provider-neutral run, durable Drive checkpoint, candidate and production review/publication
implementation. They remain unchecked because their original wording includes live provider,
broker and PostgreSQL recovery evidence that is still `PENDING_EXTERNAL`. The authoritative
remaining acceptance work is L5-M02 T093/T094 plus CP-L1-A through CP-L1-F.

## Phase 16: MongoDB manifest identity binding (2026-11-14)

- [X] T184 [D] Preserve per-collection `id_bson_type` and `id_bson_type_source` through candidate, canonical metadata and published asset provenance without retaining sampled `_id` values.
- [X] T185 [T] Verify observed, mixed and empty collection identity bindings reach immutable handoff projections and remain fail-closed after an observed type drift.

## Phase 17: Deleted-process re-handoff recovery (2026-11-15)

- [X] T186 [A] Issue a fresh event identity for an operator-requested manifest re-handoff so the Layer 2 durable inbox distinguishes replay from broker redelivery.
- [X] T187 [S] Renew an expired ACTIVE read reference for the same immutable CURRENT manifest while keeping disabled/archived sources fail-closed.
- [X] T188 [T] Verify renewed reference persistence, immutable manifest/assets and replay causation in `tests/layer1/unit/test_management_runtime_release_paths.py`.
