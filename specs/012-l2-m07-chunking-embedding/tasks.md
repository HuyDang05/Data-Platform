---
description: "Dependency-ordered module implementation tasks"
---

# Tasks: L2-M07 — Chunking & Embedding

**Input**: `spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/`, `quickstart.md`,
`traceability.md`, `baseline-analysis.md`, and `planning-constraints.md`.

**Rule**: Tasks follow architecture dependencies, never user-story or historical-feature phases.
Contract drafts remain `PROPOSED/DRAFT` until their checkpoint passes. M07 is the feature owner;
M01/M04/M06/M08/Layer 5 changes below are narrowly scoped producer-owned public bridges.

## Format

`- [ ] T001 [P?] [C|D|A|I|S|T|E] Action with exact file path`

Labels: Contract, Domain, Application/Ports, Infrastructure/Adapters, Surface, Tests, Evidence.

## Phase 1 — Contract checkpoint

### Producer-owned input, evidence and review bridges

- [X] T001 [C] Extend M01 V2 snapshot/input contracts with exact M07 chunk/embedding profile roots and conditional NORMALIZED/SEMANTIC roles in `src/data_platform/layer2/processing_workflow/public/v2/snapshots.py`
- [X] T002 [C] Verify and extend M01 V2 M07 command/status counts, generation, checkpoint and fence bindings without changing V1 semantics in `src/data_platform/layer2/processing_workflow/public/v2/steps.py`
- [X] T003 [P] [C] Extend M04 V2 normalized document element contracts with ordered hierarchy, structural role and truthful source-map granularity required by M07 in `src/data_platform/layer2/cleaning_normalization/public/v2/outputs.py`
- [X] T004 [C] Extend M04 V2 exact page/evidence reader protocols for M07 hierarchy, source-map and locator resolution in `src/data_platform/layer2/cleaning_normalization/public/v2/reader.py`
- [X] T005 [P] [C] Verify M06 V1 semantic batch contracts expose exact `ACCEPTED_ONLY` and `HUMAN_REVIEWED` successor bindings for M07 in `src/data_platform/layer2/semantic_enrichment/public/v1/batches.py`
- [X] T006 [P] [C] Extend M08 V1 review contracts with M07 chunk/embedding targets, reason codes and exact outcome binding in `src/data_platform/layer2/quality_review/public/v1/review.py`

### M07-owned public contracts

- [X] T007 [C] Define strict M07 IDs, exact references, checksums, access/sensitivity, state and error primitives in `src/data_platform/layer2/chunking_embedding/public/v1/common.py`
- [X] T008 [C] Define immutable `ChunkPolicyV1`, record serialization and render/masking/dependency rule references in `src/data_platform/layer2/chunking_embedding/public/v1/policies.py`
- [X] T009 [C] Define `ChunkSpanV1`, `DocumentChunkV1`, `ChunkCitationMapV1`, `ChunkLinkV1` and exclusion contracts in `src/data_platform/layer2/chunking_embedding/public/v1/chunks.py`
- [X] T010 [C] Define `ChunkSetManifestV1`, paginated chunk references, state counts, coverage and supersession contracts in `src/data_platform/layer2/chunking_embedding/public/v1/batches.py`
- [X] T011 [C] Define `EmbeddingProfileV1`, request/response/result, descriptor and invocation summary contracts in `src/data_platform/layer2/chunking_embedding/public/v1/embeddings.py`
- [X] T012 [C] Define `VectorShardReferenceV1`, row sidecar, checksum and encrypted payload metadata contracts in `src/data_platform/layer2/chunking_embedding/public/v1/vectors.py`
- [X] T013 [C] Define tenant-authorized chunk/citation/embedding/vector reader request/page protocols in `src/data_platform/layer2/chunking_embedding/public/v1/reader.py`
- [X] T014 [C] Define M07 runtime command/status, capability, sealed-event and review-application contracts in `src/data_platform/layer2/chunking_embedding/public/v1/runtime.py`

### Contract verification before implementation

- [X] T015 [T] Add M01 M07 role/profile/DAG/status strictness and unchanged-V1 compatibility tests in `tests/layer2/contract/processing_workflow/test_m07_v2_compatibility.py`
- [X] T016 [P] [T] Add M04 hierarchy/source-map/evidence and unchanged-V1 compatibility tests in `tests/layer2/contract/cleaning_normalization/test_m07_v2_compatibility.py`
- [X] T017 [P] [T] Add M06 accepted-only/human-reviewed semantic input producer-consumer tests in `tests/layer2/contract/semantic_enrichment/test_m07_semantic_consumer.py`
- [X] T018 [P] [T] Add M08 M07 review requirement/outcome producer-consumer fixture tests in `tests/layer2/contract/chunking_embedding/test_m08_review_compatibility.py`
- [X] T019 [P] [T] Add strict M07 public contract tests for versions, enums, state-dependent fields, limits and ref-only payloads in `tests/layer2/contract/chunking_embedding/test_public_contracts.py`
- [X] T020 [T] Validate Pydantic JSON Schema output and examples against all reviewed M07 planning schemas in `tests/layer2/contract/chunking_embedding/test_json_schemas.py`

**Contract checkpoint CP-M07-C**: T001–T020 pass; M01/M04/M06/M08 producer-consumer shapes are
machine-verifiable; predecessor V1 fixtures remain compatible; M07 contracts remain DRAFT and are
not called published. T021 and later are blocked until this checkpoint passes.

## Phase 2 — Framework-free domain

- [X] T021 [D] Define stable chunk, citation, profile, cache, vector, access, integrity, resource and recovery error codes in `src/data_platform/layer2/chunking_embedding/domain/errors.py`
- [X] T022 [P] [D] Implement organization-scoped session/set/chunk/job/cache/shard/effect identifiers in `src/data_platform/layer2/chunking_embedding/domain/identifiers.py`
- [X] T023 [D] Implement domain-separated canonical JSON hashing, `chunk_key`, artifact ID, cache key and collection roots in `src/data_platform/layer2/chunking_embedding/domain/canonicalization.py`
- [X] T024 [P] [D] Implement immutable chunk/render/record/masking/access policy and embedding profile invariants in `src/data_platform/layer2/chunking_embedding/domain/policies.py`
- [X] T025 [P] [D] Implement Unicode code-point source spans, roles, exact bounds and evidence checksum invariants in `src/data_platform/layer2/chunking_embedding/domain/spans.py`
- [X] T026 [D] Implement document/record/section/access partition and stable local-anchor construction in `src/data_platform/layer2/chunking_embedding/domain/structure.py`
- [X] T027 [D] Implement heading/list/paragraph/table/code/JSON/condition atomic-unit and dependency rules in `src/data_platform/layer2/chunking_embedding/domain/units.py`
- [X] T028 [D] Implement deterministic min/target/hard-max packing, earliest-boundary tie-break and two-pass termination in `src/data_platform/layer2/chunking_embedding/domain/packing.py`
- [X] T029 [D] Implement safe sentence/token-character/syntax splitting and indivisible oversize behavior in `src/data_platform/layer2/chunking_embedding/domain/splitting.py`
- [X] T030 [D] Implement same-partition overlap suffix selection, 64-token cap and primary-content precedence in `src/data_platform/layer2/chunking_embedding/domain/overlap.py`
- [X] T031 [D] Implement versioned document/record/table/semantic text rendering with masking and exact prepared-token accounting in `src/data_platform/layer2/chunking_embedding/domain/rendering.py`
- [X] T032 [D] Implement ordered citation segments, generated/mask roles, coverage validation and authorized source resolution semantics in `src/data_platform/layer2/chunking_embedding/domain/citations.py`
- [X] T033 [D] Implement immutable chunk/link/content-state/embedding-state and under-min/low-value/oversize invariants in `src/data_platform/layer2/chunking_embedding/domain/chunks.py`
- [X] T034 [D] Implement affected-partition, overlap/dependency-neighbor invalidation and safe reuse/full-rechunk decisions in `src/data_platform/layer2/chunking_embedding/domain/incremental.py`
- [X] T035 [P] [D] Implement embedding request/item/result state, whole-envelope integrity and valid-partial retry rules in `src/data_platform/layer2/chunking_embedding/domain/embeddings.py`
- [X] T036 [P] [D] Implement finite/dimension/norm validation, L2 normalization and canonical `FLOAT32_LE` row/shard encoding rules in `src/data_platform/layer2/chunking_embedding/domain/vectors.py`
- [X] T037 [P] [D] Implement union-interval coverage, token/overlap/duplicate/eligibility/cache/failure metrics and empty-denominator semantics in `src/data_platform/layer2/chunking_embedding/domain/metrics.py`
- [X] T038 [D] Implement session/checkpoint/fence, chunk-set READY/COMMITTED/SUPERSEDED and no-PUBLISHED state machines in `src/data_platform/layer2/chunking_embedding/domain/sessions.py`

**Domain checkpoint CP-M07-D**: framework-free invariants cover BR01–BR13 and M07-INV-01–12;
domain imports contain no Pydantic, SQLAlchemy, Celery, HTTP/model/tokenizer SDK or another module's
private package.

## Phase 3 — Application and ports

### Ports

- [X] T039 [A] Define exact M04 normalized hierarchy/page/evidence and optional M06 accepted-semantic reader ports in `src/data_platform/layer2/chunking_embedding/ports/upstream.py`
- [X] T040 [P] [A] Define exact-count/token-offset tokenizer and safe sentence/syntax segmenter ports in `src/data_platform/layer2/chunking_embedding/ports/tokenizer.py`
- [X] T041 [P] [A] Define provider-neutral embedding batch/result/reconciliation and capability ports in `src/data_platform/layer2/chunking_embedding/ports/embedding.py`
- [X] T042 [P] [A] Define tenant/access/masking-scoped embedding cache lookup/CAS/quarantine/eviction ports in `src/data_platform/layer2/chunking_embedding/ports/cache.py`
- [X] T043 [P] [A] Define encrypted chunk/vector artifact stage/open/receipt ports in `src/data_platform/layer2/chunking_embedding/ports/artifacts.py`
- [X] T044 [P] [A] Define current-access/revocation, masking attestation and outbound policy ports in `src/data_platform/layer2/chunking_embedding/ports/security.py`
- [X] T045 [P] [A] Define chunk/session/job/cache/shard/checkpoint/inbox/outbox repository and UoW protocols in `src/data_platform/layer2/chunking_embedding/ports/persistence.py`
- [X] T046 [P] [A] Define M08 review intake/outcome and applied-effect receipt ports in `src/data_platform/layer2/chunking_embedding/ports/review.py`
- [X] T047 [P] [A] Define refs/checksums-only M01/M08/L5 messaging ports in `src/data_platform/layer2/chunking_embedding/ports/messaging.py`
- [X] T048 [P] [A] Define sanitized audit, bounded metrics, quota, clock and ID runtime ports in `src/data_platform/layer2/chunking_embedding/ports/runtime.py`

### Application models and use cases

- [X] T049 [A] Define internal M07 commands/results and exact ref translations using domain/public contracts only in `src/data_platform/layer2/chunking_embedding/application/models.py`
- [X] T050 [P] [A] Implement organization/root/access/current-revoke/sensitivity authorization guards in `src/data_platform/layer2/chunking_embedding/application/authorization.py`
- [X] T051 [A] Implement exact role/root/count/profile/capability/fence preflight for `PlanChunkSet` in `src/data_platform/layer2/chunking_embedding/application/commands/plan_chunk_set.py`
- [X] T052 [A] Implement inbox/effect claim, session creation and frozen source snapshot binding in `src/data_platform/layer2/chunking_embedding/application/commands/consume_step.py`
- [X] T053 [A] Implement ordered hierarchy resolution, atomic-unit creation, low-value exclusions and partition planning in `src/data_platform/layer2/chunking_embedding/application/commands/plan_partitions.py`
- [X] T054 [A] Implement structure-aware build/split/overlap/render/repack for the next bounded partition in `src/data_platform/layer2/chunking_embedding/application/commands/build_next_partition.py`
- [X] T055 [A] Implement span/citation/access/coverage/hash validation and immutable chunk staging in `src/data_platform/layer2/chunking_embedding/application/commands/validate_chunks.py`
- [X] T056 [A] Implement affected-set recomputation, outside-partition reuse and new-version citation rebinding in `src/data_platform/layer2/chunking_embedding/application/commands/rechunk_incrementally.py`
- [X] T057 [A] Implement exact render/mask/prefix/token preparation and embedding eligibility/skip decisions in `src/data_platform/layer2/chunking_embedding/application/commands/prepare_embedding_input.py`
- [X] T058 [A] Implement scoped cache validation, quota reservation, current-policy recheck and bounded batch formation in `src/data_platform/layer2/chunking_embedding/application/commands/embed_pending_batch.py`
- [X] T059 [A] Implement provider response envelope/item validation, staged partial successes and missing/transient-only retry in `src/data_platform/layer2/chunking_embedding/application/commands/reconcile_embedding_batch.py`
- [X] T060 [A] Implement canonical vector row/shard build, checksum verification and encrypted artifact staging in `src/data_platform/layer2/chunking_embedding/application/commands/stage_vector_shard.py`
- [X] T061 [A] Implement chunk/embedding terminal-count, required-item, receipt and metric guards for set sealing in `src/data_platform/layer2/chunking_embedding/application/commands/seal_embedding_set.py`
- [X] T062 [A] Implement checkpoint resume, uncertain external effect reconciliation, cancellation and bounded recovery in `src/data_platform/layer2/chunking_embedding/application/commands/recover_session.py`
- [X] T063 [A] Implement exact M08 outcome application with stale generation/input/fence rejection and immutable successor/rework trigger in `src/data_platform/layer2/chunking_embedding/application/commands/apply_review.py`
- [X] T064 [A] Implement exact chunk-set/page/citation/embedding-descriptor/vector authorization query services in `src/data_platform/layer2/chunking_embedding/application/queries/read_artifacts.py`
- [X] T065 [P] [A] Implement source→M04→M03/raw→policy/tokenizer/model/run/checkpoint lineage query in `src/data_platform/layer2/chunking_embedding/application/queries/read_lineage.py`

### Producer-owner application bridges

- [X] T066 [A] Implement M04 durable ordered hierarchy/source-map resolution for M07 behind public V2 contracts in `src/data_platform/layer2/cleaning_normalization/application/queries/read_chunking_input_v2.py`
- [X] T067 [P] [A] Implement M01 document-text versus semantic-text dependency selection, rework invalidation and M07 status handling in `src/data_platform/layer2/processing_workflow/domain/snapshots.py`
- [X] T068 [A] Implement M01 M07 generation/wait/fence/result handling while preserving prior executors in `src/data_platform/layer2/processing_workflow/application/commands/apply_step_status_v2.py`
- [X] T069 [P] [A] Implement M08 protocol fixture handling for M07 review requirements/outcomes and required-group semantics in `src/data_platform/layer2/quality_review/public/v1/review.py`

**Application checkpoint CP-M07-A**: use cases depend only on domain/ports; M07 never reads source or
foreign tables directly; external dispatch occurs only after durable reservation and current-access
recheck; required failures cannot be downgraded by M07.

## Phase 4 — Infrastructure and adapters

- [X] T070 [I] Define organization-scoped `m07_*` SQLAlchemy tables, state checks, unique constraints and indexes in `src/data_platform/layer2/chunking_embedding/infrastructure/db/models.py`
- [X] T071 [I] Add forward-only `l2m07_0001` after `l2m06_0001` with only M07-owned objects in `migrations/layer2/versions/l2m07_0001_chunking_embedding.py`
- [X] T072 [I] Implement short-transaction M07 SQLAlchemy unit of work with fence/CAS enforcement in `src/data_platform/layer2/chunking_embedding/infrastructure/db/unit_of_work.py`
- [X] T073 [I] Implement session/set/chunk/citation/link/exclusion/job/descriptor/shard/cache/checkpoint/inbox/effect/outbox repositories in `src/data_platform/layer2/chunking_embedding/infrastructure/db/repositories.py`
- [X] T074 [P] [I] Implement M04 and accepted-only M06 public reader adapters with exact root/page/tenant checks in `src/data_platform/layer2/chunking_embedding/infrastructure/upstream.py`
- [X] T075 [P] [I] Implement explicit deterministic `TEST_FAKE` tokenizer with Unicode offset maps for fixture composition only in `src/data_platform/layer2/chunking_embedding/infrastructure/tokenizer/fake.py`
- [X] T076 [P] [I] Implement pinned runtime tokenizer adapter with exact artifact fingerprint/count/offset verification in `src/data_platform/layer2/chunking_embedding/infrastructure/tokenizer/pinned_runtime.py`
- [X] T077 [P] [I] Implement versioned deterministic sentence and code/JSON syntax segmentation adapter in `src/data_platform/layer2/chunking_embedding/infrastructure/tokenizer/segmenter.py`
- [X] T078 [P] [I] Implement deterministic fixed-dimension `TEST_FAKE` embedding provider for fixtures in `src/data_platform/layer2/chunking_embedding/infrastructure/embedding/fake.py`
- [X] T079 [I] Implement configured pinned local real-model adapter with deadline, stable item IDs and profile fingerprint in `src/data_platform/layer2/chunking_embedding/infrastructure/embedding/local_runtime.py`
- [X] T080 [I] Implement optional external embedding adapter with secret resolution, endpoint allowlist and no implicit fallback in `src/data_platform/layer2/chunking_embedding/infrastructure/embedding/external_http.py`
- [X] T081 [I] Implement organization/access/masking/profile-scoped cache with checksum validation, CAS and quarantine in `src/data_platform/layer2/chunking_embedding/infrastructure/cache.py`
- [X] T082 [I] Implement little-endian float32 matrix/sidecar serialization and 256-row/4-MiB shard limits in `src/data_platform/layer2/chunking_embedding/infrastructure/vector_payload.py`
- [X] T083 [I] Implement encrypted chunk/vector staging and receipt verification through the shared artifact port in `src/data_platform/layer2/chunking_embedding/infrastructure/artifact_writer.py`
- [X] T084 [P] [I] Implement current access/revocation, masking attestation and provider dispatch policy adapter in `src/data_platform/layer2/chunking_embedding/infrastructure/security.py`
- [X] T085 [I] Implement checkpoint scan, lease recovery and uncertain-provider reconciliation adapter in `src/data_platform/layer2/chunking_embedding/infrastructure/recovery.py`
- [X] T086 [P] [I] Implement strict refs/checksums-only M07 event and status serialization in `src/data_platform/layer2/chunking_embedding/infrastructure/messaging/serialization.py`
- [X] T087 [I] Implement transactional outbox dispatch with aggregate ordering and bounded retry in `src/data_platform/layer2/chunking_embedding/infrastructure/messaging/dispatcher.py`
- [X] T088 [I] Implement M01 status, M08 sealed/review and Layer 5 safe-metadata transport adapters in `src/data_platform/layer2/chunking_embedding/infrastructure/messaging/adapters.py`
- [X] T089 [P] [I] Implement sanitized audit/metric adapter with bounded labels and no body/vector/PII in `src/data_platform/layer2/chunking_embedding/infrastructure/audit.py`
- [X] T090 [P] [I] Implement profile/capability registry adapter that distinguishes missing, fake, local-real and external readiness in `src/data_platform/layer2/chunking_embedding/infrastructure/profile_registry.py`

**Infrastructure checkpoint CP-M07-I**: migration is forward-only; no cross-module foreign keys/
joins/writes exist; inference/object calls stay outside DB transactions; text/vector payloads are
encrypted references; retries preserve request/effect/profile identity.

## Phase 5 — Public surface, composition and workers

- [X] T091 [S] Implement tenant-authorized exact chunk-set/page/citation/embedding/vector reader facade in `src/data_platform/layer2/chunking_embedding/public/v1/reader.py`
- [X] T092 [P] [S] Implement chunk/embedding policy and capability registry facade with real/fake/blocking reasons in `src/data_platform/layer2/chunking_embedding/public/v1/registry.py`
- [X] T093 [S] Implement application-only M07 runtime facade for planning, batching, recovery, sealing and review outcomes in `src/data_platform/layer2/chunking_embedding/public/v1/service.py`
- [X] T094 [S] Export the reviewed M07 V1 contract/facade surface in `src/data_platform/layer2/chunking_embedding/public/v1/__init__.py`
- [X] T095 [S] Implement Celery task entry points that call only the M07 application facade in `src/data_platform/layer2/chunking_embedding/workers/tasks.py`
- [X] T096 [P] [S] Register M07 worker operations and safe task names in `src/data_platform/layer2/chunking_embedding/workers/registration.py`
- [X] T097 [S] Wire repositories, ports, fake/local/external profiles and artifact boundary without global auto-mount in `src/data_platform/layer2/chunking_embedding/composition.py`
- [X] T098 [S] Register M07 capability only when exact contracts, profile and required adapters are composed in `src/data_platform/layer2/worker_registry.py`
- [X] T099 [S] Replace placeholder M07 execution with V2 role-bound application dispatch while preserving other executors in `src/data_platform/layer2/runtime_executors.py`
- [X] T100 [S] Add safe M07 capability, counts, profile and blocker projections without text/vector bodies in `src/data_platform/layer5/management_gateway/layer2_capabilities.py`
- [X] T101 [S] Add exact chunk/citation metadata and embedding-job status reads to the Layer 5 facade in `src/data_platform/layer5/management_gateway/layer2_runtime.py`
- [X] T102 [S] Expose authorized M07 metadata/citation routes with exact version requirements and no vector response in `src/data_platform/layer5/management_gateway/api.py`

**Surface checkpoint CP-M07-S**: workers contain no business rules; public readers expose no private
entities; missing profile is visibly blocked; `TEST_FAKE` cannot report real readiness; status/events
contain no chunk body/vector/secret/PII.

## Phase 6 — Required tests and verification

### Deterministic domain and application scenarios

- [X] T103 [T] Test domain-separated chunk/artifact/cache/set hashes and deterministic replay identity in `tests/layer2/unit/chunking_embedding/test_canonicalization.py`
- [X] T104 [P] [T] Test T07-01 condition/exception packing, dependency links and incomplete-context behavior in `tests/layer2/unit/chunking_embedding/test_dependency_packing.py`
- [X] T105 [P] [T] Test T07-02 exact same-input order/key/text/input-hash determinism in `tests/layer2/unit/chunking_embedding/test_deterministic_chunking.py`
- [X] T106 [P] [T] Test T07-03 affected partition/neighbors, outside reuse and new-version citation binding in `tests/layer2/unit/chunking_embedding/test_incremental_rechunk.py`
- [X] T107 [P] [T] Test T07-04 table row/header roles, continuation locators and no duplicate primary fact in `tests/layer2/unit/chunking_embedding/test_tables.py`
- [X] T108 [P] [T] Test T07-09 low-value exclusions, short-important retention and no zero vector in `tests/layer2/unit/chunking_embedding/test_low_value.py`
- [X] T109 [P] [T] Test T07-10 full lineage resolution and truthful DOCX/TXT/PDF granularity in `tests/layer2/unit/chunking_embedding/test_lineage.py`
- [X] T110 [P] [T] Test T07-11 Unicode emoji/combining offsets, mask mapping and generated-segment non-evidence in `tests/layer2/unit/chunking_embedding/test_citations_unicode.py`
- [X] T111 [P] [T] Test T07-15 indivisible oversize, no truncation, model-limit skip and metric denominator semantics in `tests/layer2/unit/chunking_embedding/test_oversize_and_metrics.py`
- [X] T112 [T] Test exact token/prefix/context/masking accounting, overlap precedence and two-pass conflict termination in `tests/layer2/unit/chunking_embedding/test_token_budget.py`
- [X] T113 [T] Test Plan/Build/Validate/Prepare/Embed/Reconcile/Stage/Seal/Recover/Review application orchestration in `tests/layer2/unit/chunking_embedding/test_application.py`

### Embedding, cache, security and failure scenarios

- [X] T114 [P] [T] Test T07-05 blocked unmasked/external/revoked requests produce zero outbound calls in `tests/layer2/security/chunking_embedding/test_provider_dispatch.py`
- [X] T115 [P] [T] Test T07-06 wrong dimension/fingerprint/unknown IDs fail whole response and prevent commit in `tests/layer2/unit/chunking_embedding/test_response_integrity.py`
- [X] T116 [P] [T] Test T07-07 valid cache hit and corrupt checksum quarantine-to-miss behavior in `tests/layer2/unit/chunking_embedding/test_cache.py`
- [X] T117 [P] [T] Test T07-08 valid partial success, missing/transient-only retry and duplicate/unknown ID rejection in `tests/layer2/unit/chunking_embedding/test_partial_batches.py`
- [X] T118 [P] [T] Test T07-12 NaN/Infinity/zero norm/model drift rejection and stable float32 checksums in `tests/layer2/unit/chunking_embedding/test_vectors.py`
- [X] T119 [P] [T] Test T07-13 same-text tenant/ACL/masking cache isolation and current revoke in `tests/layer2/security/chunking_embedding/test_organization_isolation.py`
- [X] T120 [P] [T] Test T07-14 missing profile preflight and `TEST_FAKE` rejection at real/final gates in `tests/layer2/unit/chunking_embedding/test_profile_gates.py`
- [X] T121 [T] Test secret/body/unmasked restricted PII/vector exclusion from messages, logs and errors in `tests/layer2/security/chunking_embedding/test_payload_safety.py`

### Adapter, persistence, surface and integration gates

- [X] T122 [T] Verify fresh Layer 2 upgrade, upgrade after `l2m06_0001`, M07 ownership/indexes and non-destructive downgrade policy in `tests/layer2/integration/chunking_embedding/test_migrations.py`
- [X] T123 [P] [T] Test repository uniqueness, state-dependent constraints, tenant keys and cache CAS winner behavior in `tests/layer2/integration/chunking_embedding/test_persistence.py`
- [X] T124 [P] [T] Test crash windows, duplicate/out-of-order delivery, stale fences, reconciliation, RPO 0 and resume bound in `tests/layer2/integration/chunking_embedding/test_recovery.py`
- [X] T125 [P] [T] Test M04/M06 exact readers, process-independent locator resolution and semantic accepted-only filtering in `tests/layer2/integration/chunking_embedding/test_upstream_adapters.py`
- [X] T126 [P] [T] Test fake/pinned-local/external adapter capability, deadline, item binding and no fallback in `tests/layer2/integration/chunking_embedding/test_embedding_adapters.py`
- [X] T127 [P] [T] Test vector shard binary/sidecar checksums, encryption, receipts and authorized reopening in `tests/layer2/integration/chunking_embedding/test_vector_artifacts.py`
- [X] T128 [P] [T] Test sealed events, outbox delivery, M01 status, M08 intake and refs-only payloads in `tests/layer2/integration/chunking_embedding/test_messaging.py`
- [X] T129 [P] [T] Test public readers, exact version requirements, current authorization and safe Layer 5 routes in `tests/layer2/integration/chunking_embedding/test_public_surface.py`
- [X] T130 [T] Test bounded pages/batches/text/shards/RSS and emit latency/throughput/cache/coverage report in `tests/layer2/performance/chunking_embedding/test_bounded_workload.py`
- [X] T131 [T] Add real local embedding smoke requiring pinned profile/dimension/checksum/provenance and explicit blocked configuration in `tests/layer2/integration/chunking_embedding/test_real_embedding_smoke.py`
- [X] T132 [T] Test M04→M07 document mode, optional M06→M07 semantic mode, artifact staging and M08 required/final boundary in `tests/layer2/e2e/checkpoints/test_cp_l2_04_retrieval_preparation.py`
- [X] T133 [T] Extend architecture tests for M07 private-import, framework-free domain, owner-write and no-vector-index rules in `tests/architecture/test_boundaries.py`

**Verification checkpoint CP-M07-T**: all applicable contract/domain/application/integration/security/
resource/E2E gates pass; skipped real-model/infrastructure tests remain explicitly blocked; fake and
intermediate results are not production/final evidence.

## Phase 7 — Evidence and traceability

- [X] T134 [E] Update BR01–BR13, AC01–AC10, T07-01–15 and NFR implementation/test mappings with exact symbols in `specs/012-l2-m07-chunking-embedding/traceability.md`
- [X] T135 [E] Update M07 contract maturity and producer-consumer verification without promoting unsupported states in `integration/layer2/contract-registry.md`
- [X] T136 [P] [E] Update profile-aware M04/M06→M07→M08 dependency and rework evidence links in `integration/layer2/dependency-graph.md`
- [X] T137 [E] Record exact commit, environment, fixture/profile roots, commands, results and blocked gates in `integration/layer2/evidence/l2-m07-chunking-embedding-2026-11-06.md`
- [X] T138 [E] Update CP-L2-04 status only to the evidence-supported level and preserve M08/final/live blockers in `integration/layer2/checkpoints.md`
- [X] T139 [E] Reconcile capability/readiness documentation with real/fake/intermediate/final distinctions in `src/data_platform/layer2/chunking_embedding/README.md`

Evidence tasks are last. T138 must not mark PASS unless the recorded contract, deterministic,
security, recovery, real-model and required integration gates actually passed in the stated
environment.

## Dependencies and parallel work

### Hard dependency chain

1. T001–T014 define producer and M07 contracts.
2. T015–T020 must pass CP-M07-C before T021–T102 implementation begins.
3. T021–T038 domain precede all application use cases that consume those invariants.
4. T039–T048 ports precede T049–T069 application implementations and all adapters.
5. T049–T069 precede T070–T090 infrastructure; T070 precedes T071, and T071–T073 precede
   persistence/recovery integration tests T122–T124.
6. T070–T090 precede T091–T102 composition/surface wiring.
7. T103–T121 can start after their domain/application dependencies; T122–T133 require relevant
   infrastructure/surface tasks and CP-M07-S.
8. T134–T139 require CP-M07-T and are the final tasks.

### Valid parallel opportunities

- T003, T005 and T006 touch different owner modules and can run in parallel after M01 contract intent
  is fixed; T008–T012 touch different M07 contract files after T007.
- T022, T024 and T025 can run in parallel after T021; T035–T037 can run in parallel after shared
  policy/canonicalization primitives exist.
- Port definitions T040–T048 are parallel after T039 fixes upstream reference conventions.
- T074–T078, T084, T089 and T090 touch independent adapters after ports/application contracts.
- Unit/security test tasks explicitly marked `[P]` touch separate files and can run once their target
  implementation is complete.
- T134–T136 touch separate traceability/registry/graph files and may run in parallel after CP-M07-T;
  all three must agree before the evidence bundle and checkpoint update.

`[P]` never permits bypassing CP-M07-C, implementing an adapter before its port, running a dependent
integration test before migration/composition, or writing evidence before verification.

## Requirement coverage

- BR01–BR05: T008–T010, T023–T034, T051–T056, T103–T113.
- BR06–BR07: T044/T050/T057–T059/T084, T114/T119/T121.
- BR08–BR09: T011–T012, T035–T036, T057–T060, T075–T083, T115–T120/T126–T131.
- BR10–BR11: T027/T029/T031/T033, T053–T055, T107–T112.
- BR12–BR13: T034/T038, T056/T061–T065, T106/T109/T130/T132.
- AC01–AC10 and T07-01–T07-15: explicitly covered by T104–T120 and integration/E2E T122–T132.
- NFR01–24: contract, architecture, persistence, security, recovery, resource, surface and evidence
  tasks T015–T020, T121–T139; NOT_APPLICABLE/PARTIAL items retain owner/reason in traceability.

## Done when

- [X] Every task has an ID, phase label, action and exact path.
- [X] Contract checkpoint passes before implementation consumers.
- [X] No skipped/xfail or `TEST_FAKE` result is counted as real-model/final evidence.
- [X] All acceptance requirements map to implementation, tests and evidence.
- [X] M07 owns no vector index/search or final publication state.
- [X] DRAFT contracts are not described as published.

## P1 durable-persistence delta (2026-11-08)

- [X] T140 [I] Replace dynamic SQL table exports and ambiguous UoW/provider/reader typing with explicit durable bindings in `src/data_platform/layer2/chunking_embedding/infrastructure/db/` and its public reader/provider adapters.
- [X] T141 [T] Prove committed M07 session restart survival, tenant isolation and uncommitted rollback in `tests/layer2/integration/chunking_embedding/test_sql_restart.py`.

## P2 shared-runtime wiring delta (2026-11-08)

- [X] T142 [S] Add conditional shared M07 queue/dispatcher registration behind exact full-pipeline readiness in `src/data_platform/bootstrap.py` and `src/data_platform/layer2/worker_registry.py`.
- [X] T143 [T] Prove `SEMANTIC_TEXT` waits for the accepted M06 branch and M07 remains unregistered for an incomplete dependency set in `tests/layer2/unit/processing_workflow/test_snapshots.py` and `tests/unit/foundation/test_process_shells.py`.
- [ ] T144 [T] Execute a configured tokenizer/embedding profile through a separate M07 worker and durable UoW; blocked because no approved profile is configured.

## P5 real-embedding and backend-journey delta (2026-11-08)

- [X] T145 [I] Add a strict M07 runtime profile loader which verifies profile, tokenizer, runtime, secret-file, endpoint and artifact digests in `src/data_platform/layer2/chunking_embedding/infrastructure/runtime_profile.py`.
- [X] T146 [I] Implement the pinned `DATA_PLATFORM_MODEL_GATEWAY_V1` tokenizer/embedding adapter in `src/data_platform/layer2/chunking_embedding/infrastructure/embedding/http_gateway.py` without fake or latest fallback.
- [X] T147 [T] Replace the environment assertion with real tokenizer/inference/vector-integrity and durable descriptor restart-readback coverage in `tests/layer2/integration/chunking_embedding/test_real_embedding_smoke.py`.
- [ ] T148 [T] Execute the real embedding smoke and cache/worker restart against an approved profile; blocked because `M07_REAL_EMBEDDING_PROFILE` is not configured.
- [ ] T149 [E] Execute the Drive document journey through M01/M03/M04/M06/M07/M08 with an authoritative REAL_MODEL descriptor; blocked because no eligible published Drive asset/profile was supplied.

