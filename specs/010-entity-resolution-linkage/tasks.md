---
description: "Dependency-ordered L2-M05 Entity Resolution & Record Linkage implementation tasks"
---

# Tasks: L2-M05 — Entity Resolution & Record Linkage

**Input**: `spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/`, `quickstart.md`.  
**Rule**: Contract → Domain → Application/Ports → Infrastructure/Adapters → Worker → Tests → Evidence.  
**Scope**: Implement M05 only. M04 receives the minimum owner-public resolver addition. M08 behavior
remains unimplemented and capability-gated; its schema is a consumer compatibility oracle only.

## Format

`- [ ] T001 [P?] [C|D|A|I|S|T|E] Action with exact file path`

Labels: Contract, Domain, Application/Ports, Infrastructure/Adapters, Surface, Tests, Evidence.

## Phase 1 — Contract checkpoint

- [X] T001 [C] Freeze strict Draft 2020-12 policy/member/candidate/feature/conflict/decision/review/entity/relation/transition/evaluation/checkpoint/reader unions in `specs/010-entity-resolution-linkage/contracts/entity-resolution-contracts-v1.schema.json`
- [X] T002 [P] [C] Freeze the additive M04 generic-artifact resolver request/typed terminal response in `specs/010-entity-resolution-linkage/contracts/upstream-entity-resolution-input-v1.schema.json`
- [X] T003 [P] [C] Freeze the future M08 reviewed-outcome consumer oracle and label it non-published in `specs/010-entity-resolution-linkage/contracts/review-outcome-input-v1.schema.json`
- [X] T004 [C] Expand deterministic customer/order/ticket/document-mention, hard-conflict, review, relation, split/merge, checkpoint/reader and gold-evaluation examples in `specs/010-entity-resolution-linkage/contracts/examples/entity-resolution-boundary-v1.json`
- [X] T005 [P] [C] Add `NormalizationBatchResolveRequestV1` and owner resolver protocol while preserving the existing reader in `src/data_platform/layer2/cleaning_normalization/public/v1/reader.py`
- [X] T006 [C] Define organization-bound IDs, canonicalization version, entity/relation/decision closed enums and safe reason codes in `src/data_platform/layer2/entity_resolution/public/v1/common.py`
- [X] T007 [C] Define immutable blocking/feature/conflict/threshold/survivorship policy versions, promotion gates and bounded-work limits in `src/data_platform/layer2/entity_resolution/public/v1/policies.py`
- [X] T008 [P] [C] Define exact M04-bound `EntityMemberVersionV1`, document mention citation binding and effective/system validity contracts in `src/data_platform/layer2/entity_resolution/public/v1/members.py`
- [X] T009 [C] Define `EntityCandidateV1`, block admissions, typed fixed-point features, availability states and vector checksum contracts in `src/data_platform/layer2/entity_resolution/public/v1/candidates.py`
- [X] T010 [C] Define fatal/reviewable conflict, closed link decision, safe explanation and exact `EntityReviewRequirementV1` contracts in `src/data_platform/layer2/entity_resolution/public/v1/decisions.py`
- [X] T011 [C] Define stable canonical entity snapshot, membership, source-attributed attribute, typed relation and explicit transition contracts in `src/data_platform/layer2/entity_resolution/public/v1/entities.py`
- [X] T012 [P] [C] Define gold fixture metadata, exact count/denominator metrics, confidence/sample sufficiency and segment promotion contracts in `src/data_platform/layer2/entity_resolution/public/v1/evaluation.py`
- [X] T013 [C] Define immutable work-manifest/candidate/decision/transition/terminal checkpoint branches and predecessor binding in `src/data_platform/layer2/entity_resolution/public/v1/checkpoints.py`
- [X] T014 [C] Define terminal-only resolution batch reference, read request/page and `EntityResolutionBatchReaderV1` protocol in `src/data_platform/layer2/entity_resolution/public/v1/reader.py`
- [X] T015 [C] Register compatibility ranges, supported majors and closed-union lookup in `src/data_platform/layer2/entity_resolution/public/v1/registry.py`
- [X] T016 [C] Re-export only supported M05 v1 public contracts without enabling runtime in `src/data_platform/layer2/entity_resolution/public/v1/__init__.py`
- [X] T017 [P] [C] Prove M04 resolver producer/M05 consumer parity plus organization/artifact/root/terminal rejection in `tests/layer2/contract/cleaning_normalization/test_m05_input_resolver.py`
- [X] T018 [P] [C] Prove M01 `ProcessingStepCommandV1(RESOLVE_ENTITIES)` and reference-only status compatibility in `tests/layer2/contract/entity_resolution/test_m01_command_status_compatibility.py`
- [X] T019 [P] [C] Validate all JSON schemas/examples, closed enums, unknown major, prohibited bodies and deterministic mutations in `tests/layer2/contract/entity_resolution/test_json_schemas.py`
- [X] T020 [P] [C] Prove Python DTO/schema parity and policy/member/candidate/decision/entity/checkpoint invariants in `tests/layer2/contract/entity_resolution/test_public_contracts.py`
- [X] T021 [P] [C] Prove the review oracle rejects stale candidate/member/feature/conflict/threshold bindings and remains non-published in `tests/layer2/contract/entity_resolution/test_review_outcome_compatibility.py`
- [X] T022 [C] Record DRAFT ownership, compatibility and the M08 capability gap without claiming publication in `specs/010-entity-resolution-linkage/contracts/README.md`

**Checkpoint C1**: T001–T022 pass machine verification and owner/consumer review before domain,
application, migration or worker implementation is accepted.

## Phase 2 — Framework-free domain

- [X] T023 [P] [D] Define stable fail-closed domain errors that expose no PII, raw text, host paths or runtime internals in `src/data_platform/layer2/entity_resolution/domain/errors.py`
- [X] T024 [P] [D] Implement `L2-M05-CANONICAL-JSON-V1`, domain-separated checksums, canonical pair/direction ordering and integer half-even scoring primitives in `src/data_platform/layer2/entity_resolution/domain/canonicalization.py`
- [X] T025 [D] Implement exact command/M04/input/policy/review/work-root binding validation and semantic effect identity in `src/data_platform/layer2/entity_resolution/domain/bindings.py`
- [X] T026 [D] Implement versioned multi-pass blocking keys, admission union/dedupe, source/type/temporal prefilters and deterministic truncation in `src/data_platform/layer2/entity_resolution/domain/blocking.py`
- [X] T027 [D] Implement closed feature availability, fixed-denominator feature vectors, signed contributions and no-renormalization missingness rules in `src/data_platform/layer2/entity_resolution/domain/features.py`
- [X] T028 [D] Implement trusted identifier, incompatible type, impossible temporal and trusted-source conflict precedence in `src/data_platform/layer2/entity_resolution/domain/conflicts.py`
- [X] T029 [D] Implement integer basis-point aggregation, threshold boundaries and score-policy checksums independent of host/runtime order in `src/data_platform/layer2/entity_resolution/domain/scoring.py`
- [X] T030 [D] Implement minimum-evidence profiles, exact review binding and deterministic `AUTO_LINK|NEEDS_REVIEW|NO_LINK` decisions in `src/data_platform/layer2/entity_resolution/domain/decisions.py`
- [X] T031 [D] Implement stable entity allocation receipts, immutable snapshot heads, membership uniqueness and no-op replay in `src/data_platform/layer2/entity_resolution/domain/entities.py`
- [X] T032 [D] Implement field-specific survivorship, trust/validity/member tie-breaking and full source/alternative attribution in `src/data_platform/layer2/entity_resolution/domain/survivorship.py`
- [X] T033 [D] Implement typed relation compatibility, document-mention preservation and temporal validity in `src/data_platform/layer2/entity_resolution/domain/relations.py`
- [X] T034 [D] Implement explicit add/remove/correction/merge/split lifecycle, deterministic anchor, cluster-wide validation and membership conservation in `src/data_platform/layer2/entity_resolution/domain/transitions.py`
- [X] T035 [D] Implement calibration/held-out separation, candidate recall, TP/FP/TN/FN, pairwise/cluster false merge/split and promotion gates in `src/data_platform/layer2/entity_resolution/domain/evaluation.py`
- [X] T036 [D] Implement session states, frozen work manifests, same-root reuse, changed-policy successor and bounded impact sets in `src/data_platform/layer2/entity_resolution/domain/sessions.py`
- [X] T037 [D] Implement monotonic manifest/candidate/decision/transition/terminal checkpoint chains that cannot pass durable receipts in `src/data_platform/layer2/entity_resolution/domain/checkpoints.py`
- [X] T038 [D] Implement acyclic snapshot/merge/split supersession graph validation and exactly-one-active-head invariants in `src/data_platform/layer2/entity_resolution/domain/supersession.py`
- [X] T039 [D] Export the framework-free M05 domain surface without infrastructure, M04 internal or M08 internal imports in `src/data_platform/layer2/entity_resolution/domain/__init__.py`

**Checkpoint D1**: T023–T039 pass deterministic domain vectors before use cases or adapters consume
the aggregates.

## Phase 3 — Application and ports

- [X] T040 [P] [A] Define M04 resolver/reader ports using only M04 public contracts in `src/data_platform/layer2/entity_resolution/ports/upstream.py`
- [X] T041 [P] [A] Define immutable policy assignment/catalog and segment-promotion lookup ports in `src/data_platform/layer2/entity_resolution/ports/policies.py`
- [X] T042 [P] [A] Define organization-keyed blocking/reverse-impact index ports without plaintext key exposure in `src/data_platform/layer2/entity_resolution/ports/index.py`
- [X] T043 [P] [A] Define command/session/manifest/member/candidate/feature/conflict/decision/entity/membership/relation/transition/evaluation/checkpoint/batch persistence ports in `src/data_platform/layer2/entity_resolution/ports/persistence.py`
- [X] T044 [P] [A] Define sensitive content staging, checksum verification, terminal sealing and reference-safe cleanup ports in `src/data_platform/layer2/entity_resolution/ports/content.py`
- [X] T045 [P] [A] Define future M08 reviewed-outcome consumer port and capability state without importing M08 internals in `src/data_platform/layer2/entity_resolution/ports/review.py`
- [X] T046 [P] [A] Define calibration/held-out gold fixture and deterministic evaluation report ports in `src/data_platform/layer2/entity_resolution/ports/evaluation.py`
- [X] T047 [P] [A] Define optional untrusted assist port whose output cannot satisfy evidence or decision gates in `src/data_platform/layer2/entity_resolution/ports/assist.py`
- [X] T048 [P] [A] Define body-free M01 status/outbox, safe audit, clock, deadline, fence, bounded-work and transaction ports in `src/data_platform/layer2/entity_resolution/ports/messaging.py`, `src/data_platform/layer2/entity_resolution/ports/audit.py`, and `src/data_platform/layer2/entity_resolution/ports/runtime.py`
- [X] T049 [A] Export the application-port boundary without concrete adapter imports in `src/data_platform/layer2/entity_resolution/ports/__init__.py`
- [X] T050 [P] [A] Implement organization/fence/deadline authorization and non-disclosing foreign-identity failure in `src/data_platform/layer2/entity_resolution/application/authorization.py`
- [X] T051 [P] [A] Define commands/results/work items, frozen manifest and reference-only receipts in `src/data_platform/layer2/entity_resolution/application/models.py`
- [X] T052 [P] [A] Implement safe M01 status projection with references/counts/states/reason codes only in `src/data_platform/layer2/entity_resolution/application/status.py`
- [X] T053 [A] Implement command validation, durable inbox dedupe, session creation and terminal redelivery reuse in `src/data_platform/layer2/entity_resolution/application/commands/consume_step.py`
- [X] T054 [A] Resolve exact M04 typed input plus immutable M05 policy/promotion bindings before work starts in `src/data_platform/layer2/entity_resolution/application/commands/resolve_input.py`
- [X] T055 [A] Freeze ordered member versions, block scope, policy/review roots and bounded impact set in `src/data_platform/layer2/entity_resolution/application/commands/freeze_work.py`
- [X] T056 [A] Generate the next bounded candidate unit through index ports and atomically advance candidate checkpoint intent in `src/data_platform/layer2/entity_resolution/application/commands/generate_candidates.py`
- [X] T057 [A] Calculate exact features/conflicts/scores and commit immutable decision receipts for the next bounded unit in `src/data_platform/layer2/entity_resolution/application/commands/score_candidates.py`
- [X] T058 [A] Apply singleton/add-member/typed-relation decisions while preserving mention identity and cluster-wide invariants in `src/data_platform/layer2/entity_resolution/application/commands/apply_decisions.py`
- [X] T059 [A] Consume only exact-version review outcomes and apply review-gated established merge/split transitions in `src/data_platform/layer2/entity_resolution/application/commands/apply_review.py`
- [X] T060 [A] Seal decision/snapshot/relation/transition/evaluation roots, terminal checkpoint, immutable batch and status outbox in `src/data_platform/layer2/entity_resolution/application/commands/seal_batch.py`
- [X] T061 [A] Recover manifest/candidate/decision/transition/seal work after crash, timeout, stale heads or lost acknowledgement without duplicate effects in `src/data_platform/layer2/entity_resolution/application/commands/recover_resolution.py`
- [X] T062 [A] Serve organization/root/cursor-bound pages only from sealed terminal batches in `src/data_platform/layer2/entity_resolution/application/queries/read_resolution_page.py`
- [X] T063 [A] Evaluate a frozen policy against calibration/held-out gold and emit exact reproducible metric counts/gates in `src/data_platform/layer2/entity_resolution/application/queries/evaluate_policy.py`
- [X] T064 [A] Export application commands and queries without leaking concrete infrastructure in `src/data_platform/layer2/entity_resolution/application/__init__.py`

**Checkpoint A1**: T040–T064 pass fake-port use-case tests; review application remains disabled when
the M08-owned capability is absent.

## Phase 4 — Infrastructure and adapters

- [X] T065 [P] [I] Implement exact identifier/contact/order/ticket/foreign-reference/composite/mention block derivation in `src/data_platform/layer2/entity_resolution/infrastructure/matching/blocking.py`
- [X] T066 [P] [I] Implement bounded deterministic token overlap and normalized edit similarity without host-locale behavior in `src/data_platform/layer2/entity_resolution/infrastructure/matching/string_features.py`
- [X] T067 [P] [I] Implement source/type/lifecycle compatibility and versioned temporal-distance buckets in `src/data_platform/layer2/entity_resolution/infrastructure/matching/temporal_features.py`
- [X] T068 [I] Implement the M04 owner query resolving a generic artifact to an exact terminal normalization reference in `src/data_platform/layer2/cleaning_normalization/application/queries/resolve_normalization_batch_reference.py`
- [X] T069 [I] Wire the M04 resolver through owner composition without exposing storage internals in `src/data_platform/layer2/cleaning_normalization/composition.py`
- [X] T070 [I] Adapt the M04 owner resolver and strict reader without internal imports or content-location construction in `src/data_platform/layer2/entity_resolution/infrastructure/upstream_reader.py`
- [X] T071 [P] [I] Implement append-only organization/input/segment policy assignment and exact checksum/promotion resolution in `src/data_platform/layer2/entity_resolution/infrastructure/policy_catalog.py`
- [X] T072 [P] [I] Implement organization-keyed digest block/reverse-impact local index with deterministic ordering in `src/data_platform/layer2/entity_resolution/infrastructure/index/local.py`
- [X] T073 [I] Map tenant-first safe-metadata `m05_*` tables, constraints and indexes with no names/addresses/contacts/document bodies in `src/data_platform/layer2/entity_resolution/infrastructure/db/models.py`
- [X] T074 [I] Create forward migration `l2m05_0001` after `l2m04_0001` for only M05-owned tables in `migrations/layer2/versions/l2m05_0001_entity_resolution.py`
- [X] T075 [I] Implement append-only repositories, semantic dedupe, entity-head CAS, supersession queries and terminal projections in `src/data_platform/layer2/entity_resolution/infrastructure/db/repositories.py`
- [X] T076 [I] Implement atomic impact-set decision/snapshot/membership/relation/transition/checkpoint/outbox transactions with canonical multi-head revision checks in `src/data_platform/layer2/entity_resolution/infrastructure/db/unit_of_work.py`
- [X] T077 [P] [I] Implement body-free persistence/read projection mapping for application DTOs in `src/data_platform/layer2/entity_resolution/infrastructure/db/projections.py`
- [X] T078 [P] [I] Implement checksum-addressed local content staging/sealing/cleanup for development and reject it in production composition in `src/data_platform/layer2/entity_resolution/infrastructure/content/local.py`
- [X] T079 [I] Implement bounded session/checkpoint/stale-head recovery claims and reference-safe orphan cleanup in `src/data_platform/layer2/entity_resolution/infrastructure/recovery.py`
- [X] T080 [P] [I] Implement body-free versioned command/status/review-requirement serialization in `src/data_platform/layer2/entity_resolution/infrastructure/messaging/serialization.py`
- [X] T081 [I] Implement retry-bounded status/review outbox dispatch and acknowledgement handling in `src/data_platform/layer2/entity_resolution/infrastructure/messaging/dispatcher.py`
- [X] T082 [I] Implement M01 command/status transport adapters while retaining reference-only payloads in `src/data_platform/layer2/entity_resolution/infrastructure/messaging/adapters.py`
- [X] T083 [I] Implement deterministic gold split validation, exact metric counts, confidence gate and report checksum adapter in `src/data_platform/layer2/entity_resolution/infrastructure/gold_evaluator.py`
- [X] T084 [I] Export infrastructure adapters without broadening the public module boundary in `src/data_platform/layer2/entity_resolution/infrastructure/__init__.py`

**Checkpoint I1**: T065–T084 pass migration, persistence, index, content, messaging, recovery and gold
adapter tests before worker registration.

## Phase 5 — Worker surface and composition

- [X] T085 [S] Implement bounded claim/resolve/freeze/candidate/score/apply/seal/recover/evaluate worker entrypoints with safe diagnostics in `src/data_platform/layer2/entity_resolution/workers/tasks.py`
- [X] T086 [S] Register module-local queues/tasks with global runtime and optional assist disabled by default in `src/data_platform/layer2/entity_resolution/workers/registration.py`
- [X] T087 [S] Export only the module worker registration surface in `src/data_platform/layer2/entity_resolution/workers/__init__.py`
- [X] T088 [S] Wire ports/adapters/use cases, reject local storage/index in production, capability-gate review outcomes and keep global activation closed in `src/data_platform/layer2/entity_resolution/composition.py`
- [X] T089 [S] Document ownership, runtime/review/auto-link gates, DRAFT contracts, safe operations and non-goals in `src/data_platform/layer2/entity_resolution/README.md`

**Checkpoint S1**: M05 is importable and locally composable but not globally mounted; auto-link,
review consumption and optional LLM assist remain independently capability-gated.

## Phase 6 — Verification

- [X] T090 [P] [T] Cover canonical JSON, pair/direction ordering, basis-point rounding, domain-separated IDs and mutation checksums in `tests/layer2/unit/entity_resolution/test_canonicalization.py`
- [X] T091 [P] [T] Cover every block type, union/dedupe/rank, tenant/type/source/time prefilter and deterministic truncation at bounds in `tests/layer2/unit/entity_resolution/test_blocking.py`
- [X] T092 [P] [T] Cover feature availability, missingness, token/edit/temporal golden vectors, fixed denominator and no implicit renormalization in `tests/layer2/unit/entity_resolution/test_features.py`
- [X] T093 [P] [T] Cover fatal/reviewable conflict precedence, minimum evidence and threshold−1/equal/+1 decisions in `tests/layer2/unit/entity_resolution/test_conflicts_and_scoring.py`
- [X] T094 [P] [T] Cover stable IDs, singleton/no-op replay, membership uniqueness, mention preservation and deterministic survivorship attribution in `tests/layer2/unit/entity_resolution/test_entities_and_survivorship.py`
- [X] T095 [P] [T] Cover typed relations, temporal validity, deterministic anchor, cluster-wide conflicts, merge/split conservation and acyclic supersession in `tests/layer2/unit/entity_resolution/test_relations_and_transitions.py`
- [X] T096 [P] [T] Cover exact review binding, stale-version rejection, rejection scope and fatal-conflict non-override in `tests/layer2/unit/entity_resolution/test_review_binding.py`
- [X] T097 [P] [T] Cover candidate recall, TP/FP/TN/FN, pairwise/cluster metrics, confidence/sample gates and repeatable evaluation checksums in `tests/layer2/unit/entity_resolution/test_evaluation.py`
- [X] T098 [T] Cover session/work freeze, checkpoint monotonicity, changed-policy successor, impact overflow and 100-delivery semantic dedupe in `tests/layer2/unit/entity_resolution/test_sessions_and_checkpoints.py`
- [X] T099 [T] Cover command authorization, typed resolution, candidate/score/apply/seal/recovery/evaluation and complete-only reads with fake ports in `tests/layer2/unit/entity_resolution/test_application.py`
- [X] T100 [P] [T] Verify empty/prior-head/repeated migration upgrades, one Layer 2 head and `m05_*` ownership in `tests/layer2/integration/entity_resolution/test_migrations.py`
- [X] T101 [P] [T] Verify tenant-first persistence, multi-head atomic CAS, append-only replay, supersession and terminal projections in `tests/layer2/integration/entity_resolution/test_persistence.py`
- [X] T102 [P] [T] Verify block/reverse indexes, keyed digest isolation, deterministic rank and production-local rejection in `tests/layer2/integration/entity_resolution/test_index_and_content.py`
- [X] T103 [P] [T] Verify M04 resolver/reader root/cursor/checksum failures and policy assignment immutability in `tests/layer2/integration/entity_resolution/test_upstream_and_policy_adapters.py`
- [X] T104 [P] [T] Verify command/status/review serialization, retry/outbox acknowledgement and absence of PII bodies in `tests/layer2/integration/entity_resolution/test_messaging.py`
- [X] T105 [T] Fault-inject before/after manifest, candidate, decision, multi-head transition, checkpoint, seal and acknowledgement to prove exact resume in `tests/layer2/integration/entity_resolution/test_recovery.py`
- [X] T106 [T] Verify capability-gated composition, module-local workers and disabled review/auto-link/assist in unsafe configurations in `tests/layer2/integration/entity_resolution/test_composition.py`
- [X] T107 [P] [T] Verify calibration/held-out cluster separation, segment gates, insufficient samples and inactive 0.90/0.70 seeds in `tests/layer2/integration/entity_resolution/test_gold_evaluation.py`
- [X] T108 [P] [T] Prove organization/input/block/entity/review/cursor isolation and non-disclosing foreign failures in `tests/layer2/security/entity_resolution/test_organization_isolation.py`
- [X] T109 [P] [T] Seed name/address/email/phone/document/prompt/secret canaries and prove exclusion from SQL, logs, audit, metrics, status and exceptions in `tests/layer2/security/entity_resolution/test_payload_and_secret_exclusion.py`
- [X] T110 [P] [T] Exercise candidate/block/pair/feature/member/head/impact/byte/deadline limits at bound−1/bound/bound+1 and the 99% deadline criterion in `tests/layer2/performance/entity_resolution/test_bounded_workload.py`
- [X] T111 [P] [T] Enforce framework-free domain, public-only M04 imports, no M08 internals/Layer3 writes and no LLM decision path in `tests/architecture/test_boundaries.py`
- [X] T112 [T] Prove deterministic customer/order/ticket/document-mention resolution through one sealed downstream reader in `tests/layer2/e2e/checkpoints/test_cp_l2_03_m05_boundary.py`
- [X] T113 [T] Prove crash/redelivery/stale-head/review-version/new-policy recovery and explicit split/merge without over-promoting CP-L2-02/03/04 in `tests/layer2/e2e/checkpoints/test_cp_l2_03_m05_recovery.py`
- [X] T114 [T] Execute and reconcile every command and expected outcome in `specs/010-entity-resolution-linkage/quickstart.md`

**Checkpoint T1**: all selected and full-repository gates pass; no skip/xfail, DRAFT schema, local
adapter, compatibility oracle or synthetic gold fixture is counted as published/live acceptance.

## Phase 7 — Evidence and traceability

- [X] T115 [E] Record exact commit/tree, environment, M04/gold/policy checksums, commands, TP/FP/TN/FN, false merge/split metrics, coverage, skips and live blockers in `integration/layer2/evidence/l2-m05-entity-resolution-2026-10-28.md`
- [X] T116 [E] Update M04 resolver and M05 contract ownership/version/maturity without describing DRAFT or the M08 oracle as published in `integration/layer2/contract-registry.md`
- [X] T117 [E] Update CP-L2-02 contribution, CP-L2-03 status and CP-L2-04 non-claim conservatively from approved evidence only in `integration/layer2/checkpoints.md`
- [X] T118 [E] Map every BR/NFR/AC to completed code, tests and evidence and retain production/provider/M08 residual gates in `specs/010-entity-resolution-linkage/traceability.md`
- [X] T119 [E] Reconcile the cross-module Layer 2 dependency/evidence map and keep fixture/gold/local claims distinct from live acceptance in `integration/layer2/traceability.md`

**Checkpoint E1**: evidence is dated, reproducible and honest. Local M05 implementation may advance
CP-L2-03 only to IN PROGRESS; it cannot complete M06/M07, publish M08 or claim production readiness.

## Dependencies and parallel work

### Blocking dependency chain

1. **C1**: T001–T022 blocks every domain/application/infrastructure/surface task.
2. **D1**: T023–T039 blocks T050–T064 and all matching/persistence consumers.
3. **Ports before adapters**: T040–T049 blocks T070–T084; T005/T017 blocks T068–T070.
4. **Application before composition**: T050–T064 blocks T085–T089.
5. **Migration before persistence integration**: T073–T076 blocks T100–T105.
6. **Surface before end-to-end**: T085–T089 blocks T106, T112–T114.
7. **Verification before evidence**: T090–T114 blocks T115–T119.

### Parallel opportunities

- After T006/T007, T008 and T012 can proceed in parallel; T009–T016 converge on the public registry.
- After C1, T023/T024 can start in parallel; blocking, feature, conflict and entity branches split
  after their shared canonical/binding primitives are stable.
- T040–T048 are independent port files and can proceed in parallel before T049.
- T065–T067, T071/T072 and T077/T078 can proceed in parallel once their ports/contracts exist.
- Unit tests T090–T097 and isolation/bounds tests T108–T111 can be parallelized by file after the
  corresponding implementation is stable.

## Requirement coverage

- BR01–BR06: T005–T020, T024–T025, T040, T053–T055, T068–T070, T090, T099, T103.
- BR07–BR13: T007, T009, T026, T042, T047, T056, T065–T067, T072, T091–T092, T102, T110–T111.
- BR14–BR20: T007, T009–T010, T027–T030, T057, T066–T067, T092–T093, T107.
- BR21–BR27: T010, T028–T030, T057, T093, T096, T109, T111.
- BR28–BR34: T008, T011, T031–T034, T038, T043–T045, T058–T059, T075–T076, T094–T096.
- BR35–BR44: T012–T014, T034–T038, T046–T047, T055, T059–T063, T079, T083, T097–T107, T112–T114.
- NFR01–NFR12: T023–T025, T040–T049, T052, T060–T062, T071–T084, T098–T119.
- AC01–AC20: T017–T021, T090–T114 and dated evidence T115–T119.

## Done when

- [X] Every task has a unique sequential ID, one architecture label, an action and at least one exact path.
- [X] Contract checkpoint C1 passes before domain/application implementation is accepted.
- [X] Ports precede adapters; migration precedes dependent integration tests; evidence runs last.
- [X] Every BR, NFR and AC maps to implementation, verification and evidence tasks.
- [X] No skipped/xfail test, DRAFT contract, M08 oracle, local adapter or synthetic gold result is counted as published/live acceptance.
- [X] CP-L2-02/03/04 retain honest status unless exact approved evidence independently satisfies every gate.

## Operator-triggered cross-source execution delta (2026-11-15)

- [X] T120 [A] Treat M05 execution as an explicit multi-source cohort action after every selected source has completed M04.
- [X] T121 [S] Revalidate distinct-source membership and M04 success in the backend immediately before dispatch; never trust browser readiness alone.
- [X] T122 [A] Keep repeated cohort starts effect-safe by dispatching only still-pending manual nodes and returning `ALREADY_STARTED` otherwise.
- [X] T123 [T] Verify the manual orchestration gate while retaining the existing durable global entity indexes used across M05 batches.
