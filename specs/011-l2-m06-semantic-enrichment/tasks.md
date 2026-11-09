---
description: "Dependency-ordered module implementation tasks"
---

# Tasks: L2-M06 — Semantic Enrichment & Relation Extraction

**Input**: `spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/`,
`quickstart.md`, `traceability.md`, `baseline-analysis.md`, and
`planning-constraints.md`.

**Rule**: Tasks follow architecture dependencies, never user-story or historical-feature phases.
Contract drafts remain DRAFT until their checkpoint passes. M06 is the feature owner; changes under
M01/M04/M05/M08 are narrowly scoped producer-owned contract bridges.

## Format

`- [ ] T001 [P?] [C|D|A|I|S|T|E] Action with exact file path`

Labels: Contract, Domain, Application/Ports, Infrastructure/Adapters, Surface, Tests, Evidence.

## Phase 1 — Contract checkpoint

### Producer-owned input and review bridges

- [X] T001 [C] Define `ExactRefV1`, role-bound `ModuleInputBundleV1`, generation and fence primitives in `src/data_platform/layer2/processing_workflow/public/v2/references.py`
- [X] T002 [C] Define additive `ProcessingStepCommandV2` and `ProcessingStepStatusV2` without changing V1 semantics in `src/data_platform/layer2/processing_workflow/public/v2/steps.py`
- [X] T003 [C] Define profile-aware dependency and aggregate-run snapshot V2 contracts in `src/data_platform/layer2/processing_workflow/public/v2/snapshots.py`
- [X] T004 [P] [C] Define exact sealed `NormalizationBatchReferenceV2` and page/count/root contracts in `src/data_platform/layer2/cleaning_normalization/public/v2/outputs.py`
- [X] T005 [P] [C] Define strict `EvidenceSliceV1` record/document locators and resolver request/response limits in `src/data_platform/layer2/cleaning_normalization/public/v2/evidence.py`
- [X] T006 [C] Define M04 exact reader and durable evidence resolver protocols for M06/M08 consumers in `src/data_platform/layer2/cleaning_normalization/public/v2/reader.py`
- [X] T007 [P] [C] Define M05 exact member, membership and upstream-relation references in `src/data_platform/layer2/entity_resolution/public/v2/members.py`
- [X] T008 [P] [C] Define M05 exact entity snapshot/page/count/root contracts without embedding inferred attribute values in `src/data_platform/layer2/entity_resolution/public/v2/entities.py`
- [X] T009 [C] Define M05 sealed batch, exact lookup and paged reader protocols for M06/M08 in `src/data_platform/layer2/entity_resolution/public/v2/reader.py`
- [X] T010 [P] [C] Define M05 owner-side review application request and applied receipt boundary in `src/data_platform/layer2/entity_resolution/public/v2/review.py`
- [X] T011 [P] [C] Define M08-owned `ReviewRequirementV1`, `ReviewOutcomeV1` and exact run binding contracts in `src/data_platform/layer2/quality_review/public/v1/review.py`

### M06-owned public contracts

- [X] T012 [C] Define strict common IDs, exact references, subject kinds, value states, checksums and versions in `src/data_platform/layer2/semantic_enrichment/public/v1/common.py`
- [X] T013 [C] Define metadata, enrichment, mention, claim, relation, conflict, assessment, confidence and disposition contracts in `src/data_platform/layer2/semantic_enrichment/public/v1/artifacts.py`
- [X] T014 [C] Define sealed semantic batch, page and exact artifact read contracts with accepted-view rules in `src/data_platform/layer2/semantic_enrichment/public/v1/batches.py`
- [X] T015 [C] Define M06 runtime command/status, invocation summary, review application and error contracts in `src/data_platform/layer2/semantic_enrichment/public/v1/runtime.py`

### Contract verification before consumers

- [X] T016 [T] Add M01 V2 strictness, role binding, generation/fence and unchanged-V1 compatibility tests in `tests/layer2/contract/processing_workflow/test_m06_v2_compatibility.py`
- [X] T017 [P] [T] Add M04 exact batch/evidence resolver schema and unchanged-V1 compatibility tests in `tests/layer2/contract/cleaning_normalization/test_m06_v2_compatibility.py`
- [X] T018 [P] [T] Add M05 page/exact lookup/review receipt and unchanged-V1 compatibility tests in `tests/layer2/contract/entity_resolution/test_m06_v2_compatibility.py`
- [X] T019 [P] [T] Add M08 review intake/outcome producer-consumer fixture tests in `tests/layer2/contract/semantic_enrichment/test_m08_review_compatibility.py`
- [X] T020 [P] [T] Add strict M06 contract tests for unknown fields, versions, enums, limits and immutable serialization in `tests/layer2/contract/semantic_enrichment/test_public_contracts.py`
- [X] T021 [T] Verify Pydantic JSON Schema output against all reviewed schemas and examples in `tests/layer2/contract/semantic_enrichment/test_json_schemas.py`

**Contract checkpoint CP-M06-C**: T001–T021 pass; producer/consumer shapes are machine-verifiable;
V1 fixtures remain compatible; no DRAFT contract is described as published. T022 and later are
blocked until this checkpoint passes.

## Phase 2 — Framework-free domain

- [X] T022 [D] Define stable semantic, evidence, policy, integrity, budget, review and recovery error codes in `src/data_platform/layer2/semantic_enrichment/domain/errors.py`
- [X] T023 [P] [D] Implement organization-scoped logical/artifact/session/work/effect identities in `src/data_platform/layer2/semantic_enrichment/domain/identifiers.py`
- [X] T024 [D] Implement `L2-SEMANTIC-CANONICAL-V1` and domain-separated artifact/collection hashing in `src/data_platform/layer2/semantic_enrichment/domain/canonicalization.py`
- [X] T025 [P] [D] Implement semantic subject bindings and distinct VALID/MISSING/NULL/EMPTY/UNKNOWN/INVALID/REDACTED/CONFLICT value states in `src/data_platform/layer2/semantic_enrichment/domain/subjects.py`
- [X] T026 [D] Implement immutable semantic artifact, predecessor and logical-head invariants in `src/data_platform/layer2/semantic_enrichment/domain/artifacts.py`
- [X] T027 [P] [D] Implement bounded three-valued condition trees with polarity, modality and exception semantics in `src/data_platform/layer2/semantic_enrichment/domain/conditions.py`
- [X] T028 [P] [D] Implement event-time intervals and Asia/Ho_Chi_Minh calendar-day calculation in `src/data_platform/layer2/semantic_enrichment/domain/temporal.py`
- [X] T029 [D] Implement approved/effective policy selection, retired-history proof and overlap conflict rules in `src/data_platform/layer2/semantic_enrichment/domain/policies.py`
- [X] T030 [D] Implement source rank, business-time comparison, missing preservation and immutable conflict transitions in `src/data_platform/layer2/semantic_enrichment/domain/conflicts.py`
- [X] T031 [P] [D] Implement typed relation direction/cardinality and M05 upstream-projection de-duplication in `src/data_platform/layer2/semantic_enrichment/domain/relations.py`
- [X] T032 [D] Implement `SEMCONF-1`, calibration cap, hard-failure precedence and disposition thresholds in `src/data_platform/layer2/semantic_enrichment/domain/confidence.py`
- [X] T033 [P] [D] Implement per-call, per-agent, journey and run invocation budget state and uncertainty transitions in `src/data_platform/layer2/semantic_enrichment/domain/invocations.py`
- [X] T034 [D] Implement session/work-unit/checkpoint/fence state machines and seal guards in `src/data_platform/layer2/semantic_enrichment/domain/sessions.py`
- [X] T035 [P] [D] Implement advisory assessment separation of facts, policy, conditions and conclusion in `src/data_platform/layer2/semantic_enrichment/domain/assessments.py`
- [X] T036 [D] Implement M01 profile-aware M04-only or M04+M05 dependency selection and one aggregate M08 node per run in `src/data_platform/layer2/processing_workflow/domain/snapshots.py`

**Domain checkpoint CP-M06-D**: framework-free invariants cover BR01–BR14 and INV-01–INV-14;
domain imports contain no Pydantic, SQLAlchemy, Celery, HTTP/provider SDK or another module's
private package.

## Phase 3 — Application and ports

### Ports

- [X] T037 [A] Define exact M04/M05 batch, page and object reader ports in `src/data_platform/layer2/semantic_enrichment/ports/upstream.py`
- [X] T038 [P] [A] Define tenant-authorized bounded evidence resolver port in `src/data_platform/layer2/semantic_enrichment/ports/evidence.py`
- [X] T039 [P] [A] Define frozen context, policy, schema, taxonomy, profile and calibration registry ports in `src/data_platform/layer2/semantic_enrichment/ports/policies.py`
- [X] T040 [P] [A] Define bounded provider-neutral model request/result/reconciliation port in `src/data_platform/layer2/semantic_enrichment/ports/model.py`
- [X] T041 [P] [A] Define encrypted protected-payload staging/read/delete-reference port in `src/data_platform/layer2/semantic_enrichment/ports/content.py`
- [X] T042 [P] [A] Define M08 review intake/outcome and applied-receipt ports in `src/data_platform/layer2/semantic_enrichment/ports/review.py`
- [X] T043 [P] [A] Define M06 repositories, CAS heads, transaction and unit-of-work protocols in `src/data_platform/layer2/semantic_enrichment/ports/persistence.py`
- [X] T044 [P] [A] Define refs/checksums-only status, review and batch outbox ports in `src/data_platform/layer2/semantic_enrichment/ports/messaging.py`
- [X] T045 [P] [A] Define sanitized audit and bounded metric ports without raw content or chain-of-thought in `src/data_platform/layer2/semantic_enrichment/ports/audit.py`
- [X] T046 [P] [A] Define clock, ID, lease, deadline and application runtime protocols in `src/data_platform/layer2/semantic_enrichment/ports/runtime.py`

### Application models and use cases

- [X] T047 [A] Define internal application commands/results using domain and public contracts only in `src/data_platform/layer2/semantic_enrichment/application/models.py`
- [X] T048 [P] [A] Implement organization/root/current-revoke/ACL/sensitivity authorization guards in `src/data_platform/layer2/semantic_enrichment/application/authorization.py`
- [X] T049 [A] Implement exact role resolution, sealed-root/count validation and fail-closed profile preflight in `src/data_platform/layer2/semantic_enrichment/application/commands/resolve_input.py`
- [X] T050 [A] Implement inbox/idempotency claim and session creation for `ConsumeSemanticStep` in `src/data_platform/layer2/semantic_enrichment/application/commands/consume_step.py`
- [X] T051 [A] Implement bounded rule/model candidate generation with durable budget reservation in `src/data_platform/layer2/semantic_enrichment/application/commands/extract_next_unit.py`
- [X] T052 [A] Implement schema, taxonomy, value, evidence, ACL, integrity and support-coverage gates in `src/data_platform/layer2/semantic_enrichment/application/commands/validate_candidates.py`
- [X] T053 [A] Implement deterministic field selection, OPEN conflict persistence and no-silent-winner behavior in `src/data_platform/layer2/semantic_enrichment/application/commands/resolve_conflicts.py`
- [X] T054 [P] [A] Implement temporal policy evaluation and advisory derived assessment in `src/data_platform/layer2/semantic_enrichment/application/commands/compute_assessment.py`
- [X] T055 [A] Implement terminal-count verification, accepted-view filtering, page roots and exact batch sealing in `src/data_platform/layer2/semantic_enrichment/application/commands/seal_batch.py`
- [X] T056 [A] Implement checkpoint resume, same-key provider reconciliation, cancellation and bounded recovery in `src/data_platform/layer2/semantic_enrichment/application/commands/recover_session.py`
- [X] T057 [A] Implement exact M08 outcome application with stale-binding rejection and immutable successor/receipt in `src/data_platform/layer2/semantic_enrichment/application/commands/apply_review.py`
- [X] T058 [A] Implement exact batch/page/artifact/policy/invocation/review-effect query services in `src/data_platform/layer2/semantic_enrichment/application/queries/read_semantics.py`

### Producer-owner application bridges

- [X] T059 [A] Implement M04 exact durable evidence resolution with tenant/root/checksum checks in `src/data_platform/layer2/cleaning_normalization/application/queries/resolve_evidence_v2.py`
- [X] T060 [P] [A] Implement M05 exact entity/member/relation and sealed-page lookup without inferred values in `src/data_platform/layer2/entity_resolution/application/queries/read_resolution_v2.py`
- [X] T061 [P] [A] Implement M05 exact review-outcome owner application and receipt creation in `src/data_platform/layer2/entity_resolution/application/commands/apply_review_v2.py`
- [X] T062 [A] Implement M01 V2 generation/wait/rework/fence/status handling while preserving V1 behavior in `src/data_platform/layer2/processing_workflow/application/commands/apply_step_status_v2.py`

**Application checkpoint CP-M06-A**: all use cases depend on ports/domain only; M06 never reads a
source or foreign table directly; external effects are requested only after durable reservation.

## Phase 4 — Infrastructure and adapters

- [X] T063 [I] Define organization-scoped M06 SQLAlchemy tables, constraints and indexes in `src/data_platform/layer2/semantic_enrichment/infrastructure/db/models.py`
- [X] T064 [I] Add roll-forward `l2m06_0001_semantic_enrichment` after `l2w4_0001` with only `m06_*` objects in `migrations/layer2/versions/l2m06_0001_semantic_enrichment.py`
- [X] T065 [I] Implement short-transaction M06 SQLAlchemy unit of work in `src/data_platform/layer2/semantic_enrichment/infrastructure/db/unit_of_work.py`
- [X] T066 [I] Implement inbox/effect/session/work/artifact/head/evidence/conflict/invocation/checkpoint/batch/review/outbox repositories in `src/data_platform/layer2/semantic_enrichment/infrastructure/db/repositories.py`
- [X] T067 [P] [I] Implement encrypted protected-payload object storage with checksum verification in `src/data_platform/layer2/semantic_enrichment/infrastructure/content/object_store.py`
- [X] T068 [P] [I] Implement durable M04 evidence locator storage/lookup behind its public V2 reader in `src/data_platform/layer2/cleaning_normalization/infrastructure/evidence_reader.py`
- [X] T069 [I] Implement M06 M04/M05 public-contract adapters with pagination, exact-root and tenant checks in `src/data_platform/layer2/semantic_enrichment/infrastructure/upstream.py`
- [X] T070 [P] [I] Implement immutable context/policy/schema/profile/calibration registry adapters in `src/data_platform/layer2/semantic_enrichment/infrastructure/policy_registry.py`
- [X] T071 [I] Implement explicit bounded RULE_ONLY/SINGLE_AGENT/MULTI_AGENT runner and allowlisted read tools in `src/data_platform/layer2/semantic_enrichment/infrastructure/model/bounded_runner.py`
- [X] T072 [I] Promote pinned HTTPX to runtime dependencies for the real model adapter in `pyproject.toml`
- [X] T073 [I] Implement pinned HTTP model adapter with 60-second deadline, same request key and sanitized failures in `src/data_platform/layer2/semantic_enrichment/infrastructure/model/http_adapter.py`
- [X] T074 [I] Implement lease/checkpoint scan and uncertain-effect reconciliation adapter in `src/data_platform/layer2/semantic_enrichment/infrastructure/recovery.py`
- [X] T075 [P] [I] Implement strict refs/checksums-only message serialization in `src/data_platform/layer2/semantic_enrichment/infrastructure/messaging/serialization.py`
- [X] T076 [I] Implement transactional outbox dispatch with bounded retries and idempotent delivery in `src/data_platform/layer2/semantic_enrichment/infrastructure/messaging/dispatcher.py`
- [X] T077 [I] Implement M01 status, M08 review-intake and downstream batch transport adapters in `src/data_platform/layer2/semantic_enrichment/infrastructure/messaging/adapters.py`
- [X] T078 [P] [I] Implement sanitized audit/metric adapter with bounded labels and usage/cost/timing codes in `src/data_platform/layer2/semantic_enrichment/infrastructure/audit.py`
- [X] T079 [P] [I] Implement frozen-corpus precision/recall/F1, grounding, calibration and cost evaluator in `src/data_platform/layer2/semantic_enrichment/infrastructure/evaluation.py`
- [X] T080 [I] Implement M05 public V2 exact reader adapter over M05-owned repositories in `src/data_platform/layer2/entity_resolution/infrastructure/reader_v2.py`

**Infrastructure checkpoint CP-M06-I**: fresh migration is forward-only; no cross-module foreign
keys/joins/writes exist; provider calls occur outside database transactions; payloads are encrypted
references; uncertainty and retries preserve effect and budget identity.

## Phase 5 — Public surface, composition and workers

- [X] T081 [S] Implement tenant-authorized exact semantic batch/page/artifact reader facade in `src/data_platform/layer2/semantic_enrichment/public/v1/reader.py`
- [X] T082 [P] [S] Implement semantic policy/schema/profile capability registry facade in `src/data_platform/layer2/semantic_enrichment/public/v1/registry.py`
- [X] T083 [S] Implement application-only M06 runtime facade for commands, statuses and review outcomes in `src/data_platform/layer2/semantic_enrichment/public/v1/service.py`
- [X] T084 [S] Export the reviewed M06 V1 contract and facade surface in `src/data_platform/layer2/semantic_enrichment/public/v1/__init__.py`
- [X] T085 [S] Implement Celery task entry points that call only the M06 application facade in `src/data_platform/layer2/semantic_enrichment/workers/tasks.py`
- [X] T086 [P] [S] Register M06 worker operations and safe task names in `src/data_platform/layer2/semantic_enrichment/workers/registration.py`
- [X] T087 [S] Wire repositories, ports, adapters and rule/model profiles without global auto-mount in `src/data_platform/layer2/semantic_enrichment/composition.py`
- [X] T088 [S] Register M06 capability only when required exact contracts/adapters are composed in `src/data_platform/layer2/worker_registry.py`
- [X] T089 [S] Replace positional M06 input selection with V2 role-bound bundles while preserving other executors in `src/data_platform/layer2/runtime_executors.py`

**Surface checkpoint CP-M06-S**: workers contain no business rules; public readers expose no private
entities; model mode is unavailable without a pinned profile; rule-only remains independently
composable.

## Phase 6 — Required tests and verification

### Deterministic domain and application scenarios

- [X] T090 [T] Test canonicalization, domain-separated roots and deterministic replay hashes in `tests/layer2/unit/semantic_enrichment/test_canonicalization.py`
- [X] T091 [P] [T] Test T06-01..03 source/time winner, OPEN equal-rank conflict and MISSING preservation in `tests/layer2/unit/semantic_enrichment/test_field_selection.py`
- [X] T092 [P] [T] Test T06-04..05 typed claims/relations, modality, three-valued conditions and invalid taxonomy rejection in `tests/layer2/unit/semantic_enrichment/test_claims_and_relations.py`
- [X] T093 [P] [T] Test T06-07 draft exclusion, approved intervals, retired history, overlap conflict and calendar days in `tests/layer2/unit/semantic_enrichment/test_temporal_policies.py`
- [X] T094 [P] [T] Test T06-06 locator existence, Unicode offsets, checksum, support coverage and hard evidence failure in `tests/layer2/unit/semantic_enrichment/test_evidence_gates.py`
- [X] T095 [P] [T] Test T06-09..10 `SEMCONF-1`, 8999 cap, thresholds and immutable review successor in `tests/layer2/unit/semantic_enrichment/test_confidence_and_review.py`
- [X] T096 [P] [T] Test T06-08/T06-14 call/token/lookup/cost caps, injection isolation and conservative uncertain usage in `tests/layer2/unit/semantic_enrichment/test_invocation_budgets.py`
- [X] T097 [P] [T] Test T06-11..13 M05 projection de-duplication, frozen tenant context and accepted-only downstream view in `tests/layer2/unit/semantic_enrichment/test_boundary_invariants.py`
- [X] T098 [T] Test consume/resolve/extract/validate/conflict/assessment/seal/recover/review use-case orchestration in `tests/layer2/unit/semantic_enrichment/test_application.py`
- [X] T099 [T] Test session transitions, fence/CAS, duplicate commands, crash windows and committed RPO 0 in `tests/layer2/unit/semantic_enrichment/test_sessions_and_recovery.py`

### Adapter, persistence and boundary tests

- [X] T100 [T] Verify fresh Layer 2 upgrade, M06 table ownership, indexes and non-destructive downgrade policy in `tests/layer2/integration/semantic_enrichment/test_migrations.py`
- [X] T101 [P] [T] Verify immutable ledgers, logical-head CAS, inbox/effect uniqueness and atomic checkpoint/outbox persistence in `tests/layer2/integration/semantic_enrichment/test_persistence.py`
- [X] T102 [P] [T] Verify M04/M05 exact reader pagination, tenant isolation, roots, counts and durable locator behavior in `tests/layer2/integration/semantic_enrichment/test_upstream_adapters.py`
- [X] T103 [P] [T] Verify encrypted payload integrity and absence of protected bodies in queryable rows in `tests/layer2/integration/semantic_enrichment/test_content_visibility.py`
- [X] T104 [P] [T] Verify strict message serialization, outbox retry/idempotency and refs-only payloads in `tests/layer2/integration/semantic_enrichment/test_messaging.py`
- [X] T105 [P] [T] Verify organization isolation and cross-tenant/current-revoke denial for every reader/review/model boundary in `tests/layer2/security/semantic_enrichment/test_organization_isolation.py`
- [X] T106 [P] [T] Verify secret, prompt, body, PII and chain-of-thought exclusion plus prompt-injection containment in `tests/layer2/security/semantic_enrichment/test_payload_and_injection_safety.py`
- [X] T107 [P] [T] Verify candidate/evidence/condition/relation/page/token/call/cost bounds, RSS and 1-to-4 worker metrics in `tests/layer2/performance/semantic_enrichment/test_bounded_workload.py`
- [X] T108 [P] [T] Extend module/domain/application dependency guards for M06 and all producer bridges in `tests/architecture/test_boundaries.py`
- [X] T109 [T] Add deterministic MongoDB and Drive PDF/DOCX/TXT semantic gold cases with exact expected roots in `integration/layer2/fixtures/semantic-enrichment-v1/corpus.json`
- [X] T110 [T] Verify the local RULE_ONLY M04/M05→M06 sealed-batch boundary journey in `tests/layer2/e2e/checkpoints/test_cp_l2_04_m06_boundary.py`
- [X] T111 [T] Verify M08 review intake/outcome fixture, stale rejection and accepted-only M07 consumer view in `tests/layer2/e2e/checkpoints/test_cp_l2_04_m06_review.py`
- [X] T112 [T] Verify pinned real-adapter capability, missing-profile block, uncertain reconciliation and three-mode frozen evaluation in `tests/layer2/e2e/checkpoints/test_cp_l2_04_m06_model.py`
- [X] T113 [P] [T] Add a protocol-only M07 consumer proving non-accepted candidates cannot become semantic text in `tests/layer2/fixtures/semantic_enrichment/m07_protocol_consumer.py`

**Verification checkpoint CP-M06-T**: formatting, Ruff, strict mypy, coverage ≥85%, contract,
architecture, unit, integration, security, recovery, performance and relevant end-to-end suites
pass with no skip/xfail counted. Real model quality remains `BLOCKED_CONFIGURATION` if required
pins/credentials are absent; fake/local paths cannot satisfy real-adapter acceptance.

## Phase 7 — Evidence and traceability

- [X] T114 [E] Register exact contract owners, versions, maturity and compatibility outcomes in `integration/layer2/contract-registry.md`
- [X] T115 [P] [E] Update the profile-aware M06 dependency edges and aggregate M08 node in `integration/layer2/dependency-graph.md`
- [X] T116 [E] Record CP-M06-C/D/A/I/S/T commands, environments and remaining external gates in `integration/layer2/checkpoints.md`
- [X] T117 [E] Map every BR/AC/INV/NFR/T06 item to implemented symbols, tests and evidence status in `specs/011-l2-m06-semantic-enrichment/traceability.md`
- [X] T118 [E] Record exact commit, migration head, fixture/policy/context/profile roots, commands, results, skips and blockers in `integration/layer2/evidence/l2-m06-semantic-enrichment-2026-11-05.md`
- [X] T119 [P] [E] Record frozen three-mode metrics, Wilson-bound calibration decision, cost and grounding failures in `integration/layer2/evidence/l2-m06-semantic-evaluation-2026-11-05.md`
- [X] T120 [E] Replace illustrative commands with verified repository commands and final evidence links in `specs/011-l2-m06-semantic-enrichment/quickstart.md`

**Evidence checkpoint CP-M06-E**: evidence is last and reports actual status. M06 may claim only its
verified intermediate capability; M08 final publication and production/provider acceptance remain
separate gates.

## Dependencies

### Blocking chain

```text
T001–T015 contracts
    → T016–T021 contract verification / CP-M06-C
    → T022–T036 domain / CP-M06-D
    → T037–T062 application and ports / CP-M06-A
    → T063–T080 infrastructure and adapters / CP-M06-I
    → T081–T089 surfaces / CP-M06-S
    → T090–T113 verification / CP-M06-T
    → T114–T120 evidence / CP-M06-E
```

### Exact dependency checkpoints

- T002–T003 depend on T001.
- T006 depends on T004–T005; T009 depends on T007–T008.
- T012–T015 consume the reviewed planning schemas in `contracts/`; T016–T021 block all domain work.
- T026 depends on T023–T025; T029–T032 depend on T025–T028 as applicable; T034 depends on T023–T024
  and T033.
- T049 depends on T037–T048 and CP-M06-D; T050–T058 depend on T049 plus their named ports.
- T055 depends on T052–T054; T056 depends on T050–T055; T057 depends on T042–T048 and T052.
- T059–T062 depend on their Phase 1 owner contracts and must pass owner compatibility tests before
  T069, T080 or T089 consume them.
- T063–T066 depend on the complete persistence ports and domain entities; T064 precedes T100–T101.
- T069 depends on T059–T060; T071 depends on T039–T040 and T051–T052; T073 depends on T071–T072.
- T074–T077 depend on T043–T046 and their corresponding repositories/serializers.
- T081–T084 depend on T058 and infrastructure readers; T085–T089 depend on CP-M06-I and the public
  service/composition surface.
- T090–T113 depend on the corresponding implementation tasks; T110 depends on T100–T109, T111 on
  T057/T077/T081/T113, and T112 on T071–T079 plus operator configuration.
- T114–T120 are blocked until CP-M06-T results exist. T118 cannot report PASS for any skipped,
  synthetic-only or externally blocked gate.

## Parallel opportunities

- After T001, T004/T005, T007/T008, T010/T011 and T012 can proceed in parallel because owners/files
  differ; their consumer contracts still wait for the corresponding pair.
- After CP-M06-C, T023/T025/T027/T028/T031/T033/T035 can proceed in parallel; aggregate rules wait
  for their prerequisites.
- After CP-M06-D, independent ports T037–T046 and T048 can proceed in parallel.
- After application interfaces stabilize, protected content, evidence reader, policy registry,
  serialization, audit and evaluation adapters T067/T068/T070/T075/T078/T079 can proceed in parallel.
- Phase 6 unit, integration, security and performance files marked `[P]` can run concurrently after
  their implementation dependencies; E2E remains ordered after migrations/adapters.
- T115 and T119 can be drafted in parallel after CP-M06-T, but T116–T118/T120 wait for final command
  results and exact evidence links.

## Requirement coverage

| Requirement group | Implementation tasks | Verification/evidence tasks |
| --- | --- | --- |
| BR01–BR04 / AC01–03 / T06-01..03 | T025, T026, T028–T030, T049–T053 | T091, T098, T109–T110, T117–T118 |
| BR05–BR07 / AC04–05 / T06-04..05,11 | T007–T009, T025–T027, T031, T052, T060, T069, T080 | T018, T092, T097, T102, T110, T117–T118 |
| BR08 / AC07 / T06-07 | T027–T029, T039, T054, T070 | T093, T098, T109–T110, T117–T118 |
| BR09 / AC05–06 / T06-05..06 | T005–T006, T025–T027, T038, T052, T059, T068 | T017, T092, T094, T102, T117–T118 |
| BR10–BR11 / AC08 / T06-08,12,14 | T033, T039–T040, T048–T052, T056, T070–T074 | T096–T099, T105–T107, T112, T117–T119 |
| BR12 / AC09 / T06-09 | T032, T039, T052, T070, T079 | T095, T112, T117–T119 |
| BR13 / AC04 / T06-04,07 | T027–T029, T035, T054 | T092–T093, T098, T117–T118 |
| BR14 / AC10 / T06-10 | T010–T011, T026, T030, T042, T057, T061 | T018–T019, T095, T111, T117–T118 |
| T06-13 / accepted-only M07 boundary | T014, T031, T055, T081 | T097, T111, T113, T117–T118 |
| INV-01..14 | T001–T015, T022–T089 | T016–T021, T090–T113, T117–T118 |
| NFR-01..03,08..24 applicable/partial | T022–T089 | T090–T120 |
| NFR-04/06/07/09 partial metrics | T045, T074, T078–T079 | T107, T112, T118–T119 |
| NFR-05 not applicable | No M06 implementation task | T117 records M03 ownership and exclusion |

## Done when

- [ ] Every task has a unique ID, one architecture label, an actionable verb and an exact file path.
- [ ] Contract checkpoint passes before domain/application consumers are implemented.
- [ ] Domain precedes use cases; ports precede adapters; migration precedes persistence/E2E tests.
- [ ] All acceptance requirements map to implementation, test and evidence tasks.
- [ ] No skipped/xfail, fake/local or blocked provider test is counted as production evidence.
- [ ] DRAFT contracts are not described as published.
- [ ] Final evidence distinguishes M06 intermediate acceptance from M08 final publication.

## P1 durable-persistence delta (2026-11-08)

- [X] T121 [I] Make semantic artifact-head replacement an atomic tenant-scoped lock/CAS operation using DB time in `src/data_platform/layer2/semantic_enrichment/infrastructure/db/repositories.py`.
- [X] T122 [T] Prove committed semantic session restart survival, tenant isolation and uncommitted rollback in `tests/layer2/integration/semantic_enrichment/test_sql_restart.py`.

## P2 shared-runtime wiring delta (2026-11-08)

- [X] T123 [S] Allow bootstrap to carry an M06 public runtime and exact M01 command/status adapter only under truthful readiness in `src/data_platform/bootstrap.py` and `src/data_platform/layer2/composition.py`.
- [X] T124 [T] Verify the M06 queue is registered by the real composition root only when the complete M06–M08 dependency set is ready in `tests/unit/foundation/test_process_shells.py`.
- [ ] T125 [T] Execute the concrete rule-only M06 owner adapter over real PostgreSQL/broker and upstream M04/M05 public V2 readers; blocked by the currently unconfigured process profile.

## P5 real-model and backend-journey delta (2026-11-08)

- [X] T126 [I] Add a digest-bound, HTTPS-allowlisted, secret-file-scoped M06 runtime profile loader and fail-closed preflight in `src/data_platform/layer2/semantic_enrichment/infrastructure/runtime_profile.py` and `scripts/preflight_layer2_models.py`.
- [X] T127 [I] Bind model requests to the pinned model/tokenizer/prompt/context/policy roots and reject provider usage beyond declared token/cost budgets in `src/data_platform/layer2/semantic_enrichment/infrastructure/model/http_adapter.py`.
- [X] T128 [T] Replace environment-only model evidence with a configured generator/critic port smoke that validates staged checksums and actual usage in `tests/layer2/integration/semantic_enrichment/test_real_model_smoke.py`.
- [ ] T129 [T] Execute SINGLE_AGENT and MULTI_AGENT_BOUNDED against an approved model and calibration receipt; blocked because `M06_REAL_MODEL_PROFILE` is not configured.
- [ ] T130 [E] Execute the MongoDB and Drive backend journeys through M01/M06/M08 and record run/evidence/review/manifest roots; blocked because no test-tenant published asset references or live model profile were supplied.

