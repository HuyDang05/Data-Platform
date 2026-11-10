---
description: "Dependency-ordered module implementation tasks"
---

# Tasks: L2-M08 — Quality Validation & Review Workflow

**Input**: `spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/`, `quickstart.md`,
`traceability.md`, `baseline-analysis.md`, and `planning-constraints.md`.

**Rule**: Tasks follow architecture dependencies, never user-story or historical-feature phases.
Contracts remain `PROPOSED/DRAFT` until their checkpoint passes. M08 owns quality/review/manifest
authority; M01/M05/M06/M07/Layer 5/shared publication tasks are narrowly scoped owner bridges.

## Format

`- [ ] T001 [P?] [C|D|A|I|S|T|E] Action with exact file path`

Labels: Contract, Domain, Application/Ports, Infrastructure/Adapters, Surface, Tests, Evidence.

## Phase 1 — Contract checkpoint

### M08-owned quality, review and manifest contracts

- [X] T001 [C] Define strict exact refs, checksums, paged sets, actor attestations, state and stable error primitives in `src/data_platform/layer2/quality_review/public/v1/common.py`
- [X] T002 [C] Define `QualityRuleV1`, `QualityRuleResultV1`, `QualityReportV1`, `RuleAdjudicationV1` and QUALITY-1 references in `src/data_platform/layer2/quality_review/public/v1/quality.py`
- [X] T003 [P] [C] Define `ReviewTaskV1`, lease requests/results, `ReviewDecisionV1`, `ReviewEffectV1` and `WaitSetV1` in `src/data_platform/layer2/quality_review/public/v1/reviews.py`
- [X] T004 [P] [C] Define `ArtifactManifestV1`, groups, entries, omissions, head, lifecycle and completion receipts in `src/data_platform/layer2/quality_review/public/v1/manifests.py`
- [X] T005 [P] [C] Define reference-only quality/review/reevaluation/rework/manifest/publication event contracts in `src/data_platform/layer2/quality_review/public/v1/events.py`
- [X] T006 [C] Export the reviewed M08 V1 contract surface without changing legacy review V1 semantics in `src/data_platform/layer2/quality_review/public/v1/__init__.py`

### Versioned owner and final-publication bridges

- [X] T007 [C] Define breaking-safe `ReviewRequirementV2`, `ReviewOutcomeV2`, `AppliedReviewReceiptV2` and query-by-outcome contracts in `src/data_platform/layer2/quality_review/public/v2/review_bridge.py`
- [X] T008 [C] Preserve and document V1 `ACCEPT` compatibility while exporting capability-gated V2 review bridge in `src/data_platform/layer2/quality_review/public/v2/__init__.py`
- [X] T009 [P] [C] Define strict `FinalPublicationCommitRequestV3`, `ArtifactReceiptV3`, `BatchCommitReceiptV3`, lifecycle and resolve-binding contracts in `src/data_platform/layer2/contracts/v3/publication.py`
- [X] T010 [C] Export publication V3 beside unchanged V1/V2 contracts in `src/data_platform/layer2/contracts/v3/__init__.py`

### Producer/consumer contract deltas

- [X] T011 [C] Add M01 typed human/owner/quality blocker refs, reevaluation-ready, root-lineage rework and final completion bindings in `src/data_platform/layer2/processing_workflow/public/v2/review.py`
- [X] T012 [C] Extend M01 V2 command/status input roles for exact quality bundle, accepted producer sets and final manifest receipt without changing V1 in `src/data_platform/layer2/processing_workflow/public/v2/steps.py`
- [X] T013 [P] [C] Add M05 public V2 entity-review outcome/receipt/query adapter contracts with member/revision/fatal-conflict binding in `src/data_platform/layer2/entity_resolution/public/v2/review.py`
- [X] T014 [P] [C] Add M06 public V2 semantic-review outcome/receipt/query contracts with exact claim/relation/evidence binding in `src/data_platform/layer2/semantic_enrichment/public/v2/review.py`
- [X] T015 [P] [C] Add M07 public V2 chunk/embedding-review outcome/receipt/query contracts with exact set/profile binding in `src/data_platform/layer2/chunking_embedding/public/v2/review.py`
- [X] T016 [C] Define shared V3 final-publication port protocol while retaining V2 intermediate semantics in `src/data_platform/layer2/publication/ports/layer3_publication_v3.py`
- [X] T017 [P] [C] Define trusted Layer 5 management v2 quality/review/effect/manifest/problem projections in `src/data_platform/layer5/management_gateway/contracts_v2.py`

### Machine-verifiable contract checkpoint

- [X] T018 [T] Add M08 quality/review/manifest/event strictness and state-dependent-field tests in `tests/layer2/contract/quality_review/test_public_contracts.py`
- [X] T019 [P] [T] Add V1 unchanged and V2 owner bridge compatibility tests for `APPROVE→ACCEPT`, exact bindings and query receipts in `tests/layer2/contract/quality_review/test_review_bridge_compatibility.py`
- [X] T020 [P] [T] Add publication V3 strict tests proving V2 acknowledgement cannot validate as V3 receipt in `tests/layer2/contract/quality_review/test_publication_v3.py`
- [X] T021 [P] [T] Add M01 wait-set/reevaluation/rework/completion producer-consumer tests in `tests/layer2/contract/processing_workflow/test_m08_v2_compatibility.py`
- [X] T022 [P] [T] Add M05/M06/M07 owner outcome and receipt producer-consumer tests in `tests/layer2/contract/quality_review/test_owner_consumers.py`
- [X] T023 [P] [T] Add management v2 HTTP/Problem Details and unchanged-v1 compatibility tests in `tests/layer5/contract/test_layer2_quality_management_v2.py`
- [X] T024 [T] Validate Pydantic/schema parity, Draft 2020-12 schemas, OpenAPI and positive/negative examples in `tests/layer2/contract/quality_review/test_design_schemas.py`
- [X] T025 [E] Record reviewed compatibility/maturity decisions and blocked consumers without promoting contracts in `integration/layer2/contract-registry.md`

**Contract checkpoint CP-M08-C**: T001–T025 pass; V1 review and V2 publication fixtures remain
compatible; new V2/V3 boundaries are machine-verifiable and remain DRAFT. T026+ are blocked until
this checkpoint passes.

## Phase 2 — Framework-free domain

### Quality and critic invariants

- [X] T026 [D] Define stable quality, review, lease, effect, manifest, publication, lifecycle and security error codes in `src/data_platform/layer2/quality_review/domain/errors.py`
- [X] T027 [P] [D] Implement organization-scoped identifiers, semantic keys and exact-reference primitives in `src/data_platform/layer2/quality_review/domain/identifiers.py`
- [X] T028 [D] Implement domain-separated canonical hashing for rule bundles, decisions, issue sets, manifests, entries, receipt sets and publication keys in `src/data_platform/layer2/quality_review/domain/canonicalization.py`
- [X] T029 [P] [D] Implement immutable quality rule/bundle/applicability/severity/blocking/waiver/remediation invariants in `src/data_platform/layer2/quality_review/domain/rules.py`
- [X] T030 [D] Implement `PASS/WARN/FAIL/NOT_APPLICABLE/ERROR`, applicability proof and immutable rule-result invariants in `src/data_platform/layer2/quality_review/domain/results.py`
- [X] T031 [D] Implement QUALITY-1 dimension/ratio/applicable-denominator/group-MIN scoring and explicit configuration/technical errors in `src/data_platform/layer2/quality_review/domain/scoring.py`
- [X] T032 [D] Implement ordered technical/blocking/8000/9500/producer/effect gate and separate machine/adjudicated reports in `src/data_platform/layer2/quality_review/domain/quality.py`
- [X] T033 [P] [D] Implement QR-001..QR-016 registry descriptors, phase separation and never-waive policies in `src/data_platform/layer2/quality_review/domain/quality_rules.py`
- [X] T034 [P] [D] Implement bounded critic request/finding validation, allowlists, budgets and no-authority semantics in `src/data_platform/layer2/quality_review/domain/critic.py`

### Review, effect and wait-set invariants

- [X] T035 [D] Implement review requirement identity/dedupe, exact target/scope/evidence/action/role/due invariants in `src/data_platform/layer2/quality_review/domain/requirements.py`
- [X] T036 [D] Implement review task state machine, 15-minute lease, 72-hour due, DB-clock/CAS and terminal/stale/cancel rules in `src/data_platform/layer2/quality_review/domain/reviews.py`
- [X] T037 [D] Implement immutable decision validation, duplicate-hash semantics, bounded patch operations and server-attested actor invariants in `src/data_platform/layer2/quality_review/domain/decisions.py`
- [X] T038 [D] Implement pending/applied/failed owner effect and exact receipt validation invariants in `src/data_platform/layer2/quality_review/domain/effects.py`
- [X] T039 [D] Implement separate human/owner/quality blocker sets, reevaluation readiness and resolved/cancelled transitions in `src/data_platform/layer2/quality_review/domain/wait_sets.py`
- [X] T040 [D] Implement root-target lineage content-cycle accounting, two-cycle bound and replay-versus-rework policy in `src/data_platform/layer2/quality_review/domain/rework.py`

### Manifest, publication and retention invariants

- [X] T041 [D] Implement immutable artifact entry/group/omission/external-binding validation and accepted-view filtering in `src/data_platform/layer2/quality_review/domain/artifacts.py`
- [X] T042 [D] Implement deterministic manifest scope/version/checksum/completeness and DRAFT/COMMITTING/PUBLISHED lifecycle in `src/data_platform/layer2/quality_review/domain/manifests.py`
- [X] T043 [D] Implement required/optional applicability, partial dependency closure and forbidden downgrade rules in `src/data_platform/layer2/quality_review/domain/partial.py`
- [X] T044 [D] Implement publication intent/key/deadline/attempt and exact missing/extra/duplicate/mismatched receipt-set verification in `src/data_platform/layer2/quality_review/domain/publication.py`
- [X] T045 [D] Implement manifest-head CAS, correction/supersession and cancel-versus-publish race invariants in `src/data_platform/layer2/quality_review/domain/lifecycle.py`
- [X] T046 [P] [D] Implement authorized revoke, deny overlay, propagation state and no-predecessor-fallback invariants in `src/data_platform/layer2/quality_review/domain/revocation.py`
- [X] T047 [P] [D] Implement retention pins, reference reachability, dry-run cleanup and tombstone/redaction rules in `src/data_platform/layer2/quality_review/domain/retention.py`

**Domain checkpoint CP-M08-D**: BR01–BR18, QR-001..016 and review/publication invariants are pure,
deterministic and framework-free. No Pydantic, FastAPI, SQLAlchemy, Celery/model/storage SDK or
another module private package is imported.

## Phase 3 — Application and ports

### Ports

- [X] T048 [A] Define exact M04/M05/M06/M07 sealed-set, accepted-view, evidence, lineage and producer-acceptance reader ports in `src/data_platform/layer2/quality_review/ports/producers.py`
- [X] T049 [P] [A] Define M05/M06/M07 outcome dispatch and query-by-outcome receipt ports in `src/data_platform/layer2/quality_review/ports/owners.py`
- [X] T050 [P] [A] Define M01 generation/fence/cancel, reevaluation, rework and final-completion ports in `src/data_platform/layer2/quality_review/ports/workflow.py`
- [X] T051 [P] [A] Define quality/review/manifest/publication/head/inbox/outbox/audit repository and UoW protocols in `src/data_platform/layer2/quality_review/ports/persistence.py`
- [X] T052 [P] [A] Define V3 prepare/status/paged-receipt/resolve/lifecycle publication port in `src/data_platform/layer2/quality_review/ports/publication.py`
- [X] T053 [P] [A] Define tenant/principal/role/scope/current-ACL/revoke authorization ports in `src/data_platform/layer2/quality_review/ports/security.py`
- [X] T054 [P] [A] Define bounded critic invocation and structured finding port in `src/data_platform/layer2/quality_review/ports/critic.py`
- [X] T055 [P] [A] Define reference-only messaging, audit, metric, clock, ID and budget runtime ports in `src/data_platform/layer2/quality_review/ports/runtime.py`
- [X] T056 [P] [A] Define retention reference-graph and lifecycle propagation ports in `src/data_platform/layer2/quality_review/ports/retention.py`

### Application models and review/quality use cases

- [X] T057 [A] Define internal commands/results and safe translations between public contracts and domain values in `src/data_platform/layer2/quality_review/application/models.py`
- [X] T058 [P] [A] Implement tenant/principal/role/data-scope/patch/current-revoke authorization guards in `src/data_platform/layer2/quality_review/application/authorization.py`
- [X] T059 [A] Implement independent `IntakeReviewRequirement` transaction with dedupe, task, wait-set and outbox in `src/data_platform/layer2/quality_review/application/commands/intake_review.py`
- [X] T060 [A] Implement exact producer-set preflight, QR execution, QUALITY-1 aggregation and immutable report creation in `src/data_platform/layer2/quality_review/application/commands/evaluate_artifact_set.py`
- [X] T061 [A] Implement critic invocation after deterministic rules and validate/discard/propose findings within shared budgets in `src/data_platform/layer2/quality_review/application/commands/verify_critic_findings.py`
- [X] T062 [A] Implement claim, renew, release and expiry with server-time/version/lease checks in `src/data_platform/layer2/quality_review/application/commands/manage_review_lease.py`
- [X] T063 [A] Implement duplicate-first decision submission, patch/evidence validation, task transition, pending effect and transactional outbox in `src/data_platform/layer2/quality_review/application/commands/submit_review_decision.py`
- [X] T064 [A] Implement authorized rule adjudication without mutating machine score/result in `src/data_platform/layer2/quality_review/application/commands/adjudicate_rule.py`
- [X] T065 [A] Implement outcome V2 mapping/dispatch with V1 compatibility capability and owner-specific action rules in `src/data_platform/layer2/quality_review/application/commands/dispatch_owner_outcome.py`
- [X] T066 [A] Implement query-by-outcome lost-receipt reconciliation and exact effect transition in `src/data_platform/layer2/quality_review/application/commands/reconcile_owner_effect.py`
- [X] T067 [A] Implement successor closure, reevaluation-ready and wait-set resolution events without self-deadlock in `src/data_platform/layer2/quality_review/application/commands/reevaluate_successor.py`
- [X] T068 [A] Implement typed M01 rework request, two-cycle escalation and replay-required outcomes in `src/data_platform/layer2/quality_review/application/commands/request_rework.py`

### Manifest and publication use cases

- [X] T069 [A] Implement accepted-view manifest composition, canonical sorting/roots and optional omission closure in `src/data_platform/layer2/quality_review/application/commands/compose_manifest.py`
- [X] T070 [A] Implement DRAFT intent freeze, generation/head/access preflight and stable V3 publication key in `src/data_platform/layer2/quality_review/application/commands/prepare_publication.py`
- [X] T071 [A] Implement external V3 commit orchestration outside DB transactions and paged receipt collection in `src/data_platform/layer2/quality_review/application/commands/commit_manifest.py`
- [X] T072 [A] Implement exact receipt equality, same-key timeout recovery, integrity quarantine and bounded publication reconcile in `src/data_platform/layer2/quality_review/application/commands/reconcile_publication.py`
- [X] T073 [A] Implement final generation/cancel/head CAS transaction with receipts, PUBLISHED, supersession, audit, outbox and completion in `src/data_platform/layer2/quality_review/application/commands/finalize_publication.py`
- [X] T074 [A] Implement correction, revoke/deny propagation and retention lifecycle commands in `src/data_platform/layer2/quality_review/application/commands/apply_manifest_lifecycle.py`
- [X] T075 [P] [A] Implement exact quality/review/effect/wait-set/audit query services in `src/data_platform/layer2/quality_review/application/queries/read_quality_review.py`
- [X] T076 [P] [A] Implement exact manifest/head/intent/receipt/lifecycle and serving-eligibility query services in `src/data_platform/layer2/quality_review/application/queries/read_publication.py`

### Owner/workflow application bridges

- [X] T077 [A] Implement M01 typed blocker-set, reevaluation-ready, root-lineage generation/counter and final receipt handling in `src/data_platform/layer2/processing_workflow/application/commands/apply_m08_status_v2.py`
- [X] T078 [A] Implement M05 V2 entity outcome apply/query with exact member revisions and fatal-conflict enforcement in `src/data_platform/layer2/entity_resolution/application/commands/apply_review_v2.py`
- [X] T079 [P] [A] Implement M06 V2 semantic outcome apply/query with immutable successor/evidence/checksum binding in `src/data_platform/layer2/semantic_enrichment/application/commands/apply_review_v2.py`
- [X] T080 [P] [A] Implement M07 V2 chunk/embedding outcome apply/query with immutable set/profile binding in `src/data_platform/layer2/chunking_embedding/application/commands/apply_review_v2.py`

**Application checkpoint CP-M08-A**: use cases depend only on domain/ports; early intake does not
depend on final evaluation; M08 never writes foreign state; decision/effect/PASS/PUBLISHED/completion
remain separate; all external calls have durable semantic identities.

## Phase 4 — Infrastructure and adapters

### Owned persistence and recovery

- [X] T081 [I] Define organization-scoped `m08_*` SQLAlchemy tables, checks, unique constraints and indexes in `src/data_platform/layer2/quality_review/infrastructure/db/models.py`
- [X] T082 [I] Add forward-only M08-owned migration after current Layer 2 head in `migrations/layer2/versions/l2m08_0001_quality_review_publication.py`
- [X] T083 [I] Register only M08 metadata in the existing Layer 2 migration environment in `migrations/layer2/env.py`
- [X] T084 [I] Implement short-transaction M08 SQLAlchemy UoW with DB-clock, task/wait/head/generation CAS in `src/data_platform/layer2/quality_review/infrastructure/db/unit_of_work.py`
- [X] T085 [I] Implement rule/evaluation/report/review/decision/effect/wait-set repositories in `src/data_platform/layer2/quality_review/infrastructure/db/quality_review_repositories.py`
- [X] T086 [I] Implement manifest/head/intent/receipt/lifecycle/retention-pin repositories in `src/data_platform/layer2/quality_review/infrastructure/db/publication_repositories.py`
- [X] T087 [I] Implement inbox/outbox/audit repositories and immutable event payload catalog in `src/data_platform/layer2/quality_review/infrastructure/db/messaging_repositories.py`

### Cross-module, critic and publication adapters

- [X] T088 [P] [I] Implement exact M04/M05/M06/M07 public producer readers with tenant/root/count/version checks in `src/data_platform/layer2/quality_review/infrastructure/adapters/producers.py`
- [X] T089 [I] Implement M05/M06/M07 V2 outcome dispatch and query-by-outcome adapters with capability-gated V1 compatibility in `src/data_platform/layer2/quality_review/infrastructure/adapters/owners.py`
- [X] T090 [P] [I] Implement M01 reevaluation/rework/completion adapter with generation/fence/cancel checks in `src/data_platform/layer2/quality_review/infrastructure/adapters/workflow.py`
- [X] T091 [P] [I] Implement trusted identity, role/scope, current ACL/revoke and cross-tenant non-disclosure adapter in `src/data_platform/layer2/quality_review/infrastructure/adapters/security.py`
- [X] T092 [P] [I] Implement bounded structured critic adapter with no chain-of-thought persistence and explicit execution kind in `src/data_platform/layer2/quality_review/infrastructure/critic/structured_model.py`
- [X] T093 [I] Implement encrypted production-like V3 bridge that verifies decrypted plaintext and durable external bindings in `src/data_platform/layer2/publication/infrastructure/final_publication_v3.py`
- [X] T094 [I] Implement M08 V3 adapter with same-key status/receipt pagination/lifecycle/resolve operations in `src/data_platform/layer2/quality_review/infrastructure/adapters/publication.py`
- [X] T095 [P] [I] Implement reference-graph retention, dry-run cleanup and lifecycle propagation adapter in `src/data_platform/layer2/quality_review/infrastructure/adapters/retention.py`

### Messaging, recovery and operations

- [X] T096 [P] [I] Implement strict ≤64KiB refs/checksums-only event/status serialization in `src/data_platform/layer2/quality_review/infrastructure/messaging/serialization.py`
- [X] T097 [I] Implement transactional outbox dispatcher with aggregate versioning and same-event redelivery in `src/data_platform/layer2/quality_review/infrastructure/messaging/dispatcher.py`
- [X] T098 [I] Implement independent review intake, evaluator, owner-effect and publication reconcile routes in `src/data_platform/layer2/quality_review/infrastructure/messaging/routes.py`
- [X] T099 [I] Implement bounded lease expiry, effect recovery and publication scan batches/deadlines in `src/data_platform/layer2/quality_review/infrastructure/recovery.py`
- [X] T100 [P] [I] Implement sanitized audit/metrics with correlation IDs, bounded labels and no body/vector/PII/secrets in `src/data_platform/layer2/quality_review/infrastructure/audit.py`

**Infrastructure checkpoint CP-M08-I**: migration is additive and module-owned; DB clock/CAS and
unique constraints enforce concurrency; object/model/network calls remain outside SQL transactions;
V3 environment labels and exact receipts cannot be forged from V2 acknowledgements.

## Phase 5 — Public surfaces, composition and workers

- [X] T101 [S] Implement tenant-authorized quality report, review task/decision/effect/wait-set and audit reader facade in `src/data_platform/layer2/quality_review/public/v1/readers.py`
- [X] T102 [P] [S] Implement exact manifest/head/intent/receipt/lifecycle and serving-eligibility reader facade in `src/data_platform/layer2/quality_review/public/v1/publication_readers.py`
- [X] T103 [S] Implement application-only M08 service facade for intake, evaluation, review, owner effect and publication commands in `src/data_platform/layer2/quality_review/public/v1/service.py`
- [X] T104 [S] Wire M08 repositories, ports, V2/V3 adapters, critic and runtime services in `src/data_platform/layer2/quality_review/composition.py`
- [X] T105 [S] Register independent intake/evaluation/effect/publication worker operations without business rules in `src/data_platform/layer2/quality_review/workers/tasks.py`
- [X] T106 [S] Register M08 operations/capabilities in the Layer 2 worker registry without package-import readiness claims in `src/data_platform/layer2/worker_registry.py`
- [X] T107 [S] Add management v2 quality/review/effect/manifest/reconcile/revoke routes with trusted auth and strict status codes in `src/data_platform/layer5/management_gateway/api_v2.py`
- [X] T108 [S] Add management v2 projection/application handlers using only M08/M01 public readers and commands in `src/data_platform/layer5/management_gateway/layer2_quality_runtime.py`
- [X] T109 [S] Extend capabilities with configured rule bundle, critic execution kind, V3 bridge environment and blocking readiness in `src/data_platform/layer5/management_gateway/layer2_capabilities.py`
- [X] T110 [S] Compose additive v2 routes while retaining management v1 `INTERMEDIATE_ONLY` behavior in `src/data_platform/layer5/management_gateway/api.py`

**Surface checkpoint CP-M08-S**: browser headers are not authority; 202 means accepted; list/status
never returns protected payload/vector; no force-publish route exists; package import does not imply
M08 or final-publication readiness.

## Phase 6 — Mandatory verification

### Domain/application acceptance tests

- [X] T111 [T] Add QUALITY-1, blocker order, group MIN, ERROR/NA/empty denominator and adjudication tests for T08-01..03/19/20 in `tests/layer2/unit/quality_review/test_quality_formula.py`
- [X] T112 [P] [T] Add QR-001..QR-016 applicability, phase, evidence and never-waive registry tests in `tests/layer2/unit/quality_review/test_quality_rules.py`
- [X] T113 [P] [T] Add critic hallucination discard, unconfirmed proposal, budget and rule-only tests for T08-04 in `tests/layer2/unit/quality_review/test_critic_findings.py`
- [X] T114 [P] [T] Add requirement/task/lease/due/stale/cancel state tests in `tests/layer2/unit/quality_review/test_review_tasks.py`
- [X] T115 [P] [T] Add decision idempotency, patch allowlist, actor binding and effect-separation tests in `tests/layer2/unit/quality_review/test_decisions_effects.py`
- [X] T116 [P] [T] Add blocker-class, reevaluation-ready, early-review and lost-receipt wait-set tests for T08-15/17 in `tests/layer2/unit/quality_review/test_wait_sets.py`
- [X] T117 [P] [T] Add root-lineage EDIT/REWORK accounting and third-cycle escalation tests for T08-08 in `tests/layer2/unit/quality_review/test_rework_policy.py`
- [X] T118 [P] [T] Add deterministic manifest/group/entry/partial/omission/dependency-closure tests for T08-12 in `tests/layer2/unit/quality_review/test_manifest_composition.py`
- [X] T119 [P] [T] Add exact receipt equality, publication key, head CAS, correction, revoke and retention tests for T08-09/10/13/18 in `tests/layer2/unit/quality_review/test_publication_lifecycle.py`

### Persistence, integration and recovery tests

- [ ] T120 [T] Add fresh/current migration, constraints, indexes, tenant keys and no-cascade-history tests in `tests/layer2/integration/quality_review/test_migration.py`
- [ ] T121 [T] Add real PostgreSQL competing-reviewer and duplicate-first concurrency tests for T08-05/07 in `tests/layer2/integration/quality_review/test_concurrent_decisions.py`
- [X] T122 [P] [T] Add EDIT owner successor, exact receipt, closure reevaluation and immutable history tests for T08-06 in `tests/layer2/integration/quality_review/test_edit_reevaluation.py`
- [X] T123 [P] [T] Add early M05 intake no-deadlock and M01 typed blocker/generation tests for T08-15 in `tests/layer2/integration/quality_review/test_early_review.py`
- [X] T124 [P] [T] Add lease expiry/renew/due/cancel races with DB/injectable clock for T08-16 in `tests/layer2/integration/quality_review/test_lease_cancel_races.py`
- [X] T125 [P] [T] Add lost owner receipt query, stale owner failure and no-double-apply tests for T08-17 in `tests/layer2/integration/quality_review/test_owner_receipt_recovery.py`
- [X] T126 [T] Add encrypted V3 bridge plaintext verification and missing/extra/mismatch/wrong-org receipt tests for T08-09 in `tests/layer2/integration/publication/test_final_publication_v3.py`
- [X] T127 [T] Add post-storage timeout, pre/post-DB crash, same-key recovery and outbox redelivery tests for T08-10/11 in `tests/layer2/integration/publication/test_publication_recovery.py`
- [X] T128 [T] Add concurrent correction/head CAS, optional partial, required failure and revoke propagation tests for T08-12/13/18 in `tests/layer2/integration/publication/test_manifest_lifecycle.py`

### Security, surface, architecture and performance tests

- [X] T129 [P] [T] Add tenant isolation, role/scope/lease authority, cross-tenant 404 and negative authorization tests in `tests/layer2/security/quality_review/test_authorization.py`
- [X] T130 [P] [T] Add safe event/status/error, patch path, evidence preview and secret/PII/vector leakage tests in `tests/layer2/security/quality_review/test_payload_safety.py`
- [X] T131 [P] [T] Extend architecture checks for framework-free M08, public-only owner access and no shared-publication authority drift in `tests/architecture/test_boundaries.py`
- [X] T132 [P] [T] Add management v2 claim/renew/release/decision/effect/reconcile/revoke API integration tests in `tests/layer5/integration/test_quality_review_api_v2.py`
- [ ] T133 [P] [T] Add status latency, >500 receipt pagination, reconcile batch/memory and 1→4 worker report harness in `tests/layer2/performance/quality_review/test_quality_publication_performance.py`
- [ ] T134 [T] Add deterministic full audit-chain and CP-L2-04 candidate journey covering T08-01..20 in `tests/layer2/e2e/checkpoints/test_cp_l2_04_quality_publication.py`

**Verification checkpoint CP-M08-T**: T018–T024 and T111–T134 pass without skip/xfail standing in
for evidence; local fake, development bridge, production-like bridge and future Layer3 results are
reported separately. NFR04/05/07/09 remain owner/shared gates where classified partial.

## Phase 7 — Evidence and handoff

- [ ] T135 [T] Run Ruff, strict mypy, full pytest/coverage≥85%, architecture, contract and secret-scan gates using commands documented in `specs/013-l2-m08-quality-review-publication/quickstart.md`
- [ ] T136 [T] Run fresh/current migration, real PostgreSQL concurrency/recovery, encrypted production-like bridge and management performance gates from `specs/013-l2-m08-quality-review-publication/quickstart.md`
- [X] T137 [E] Record exact commit/environment/config roots/fixtures/commands/results/blockers and separate development/production-like/Layer3 evidence in `integration/layer2/evidence/l2-m08-quality-review-publication-2026-11-06.md`
- [X] T138 [E] Update BR01–BR18, AC01–AC14, T08-01..20, QR-001..016 and NFR01–24 implementation/test/evidence mapping in `specs/013-l2-m08-quality-review-publication/traceability.md`
- [X] T139 [E] Update M08 contract maturity and dependency closure only after producer/consumer gates pass in `integration/layer2/contract-registry.md`
- [X] T140 [E] Update M01→M08→publication/L5 dependency edges and remaining blockers in `integration/layer2/dependency-graph.md`
- [X] T141 [E] Record CP-M08-C/D/A/I/S/T results and review CP-L2-04 status without automatic promotion in `integration/layer2/checkpoints.md`
- [X] T142 [E] Record operator/deferred hardening owners for real Layer3, full load/chaos/SLO, OCR and retrieval readiness in `integration/layer2/evidence/l2-m08-deferred-hardening.md`

## Dependencies and parallel work

### Blocking chain

1. T001–T017 contracts → T018–T025 contract verification/decision.
2. CP-M08-C → T026–T047 domain.
3. Domain checkpoint → T048–T080 ports/use cases/owner bridges.
4. Application checkpoint → T081–T100 persistence/adapters/recovery.
5. Migration T082–T087 and adapters → T101–T110 surfaces/composition.
6. Relevant implementation plus migration precedes T111–T134 mandatory verification.
7. All required verification precedes T135–T142 evidence and any checkpoint/maturity update.

### Safe parallel groups

- Contract files T003–T005, T009, T013–T017 touch distinct owner files after T001 primitives.
- Domain rule/critic tasks T029/T033/T034 and revocation/retention T046/T047 touch distinct files
  after T027–T028; scoring/gate tasks remain sequential T030→T031→T032.
- Ports T048–T056 are parallel after domain contracts stabilize.
- Owner bridges T078–T080 are parallel after T007 and each owner contract task.
- Producer/security/critic adapters T088/T090–T092/T095 are parallel after their ports.
- Unit tests T112–T119 and security/surface tests T129–T133 touch distinct files after corresponding
  implementation. PostgreSQL publication recovery T126→T127→T128 is intentionally ordered.

## Requirement coverage

| Requirement set | Implementation tasks | Verification/evidence tasks |
| --- | --- | --- |
| BR01–05, QR-001..016, AC01–04 | T029–T034, T060–T064 | T111–T113, T134, T137–T138 |
| BR06 critic | T034, T054, T061, T092 | T113, T129–T130, T134 |
| BR07–10 task/lease/decision/stale | T035–T039, T059, T062–T067 | T114–T116, T121, T124, T129, T132 |
| BR11–12 owner effect/rework | T038–T040, T065–T068, T077–T080 | T117, T122–T125, T134 |
| BR13–16 manifest/receipts/partial | T041–T045, T069–T073, T093–T094 | T118–T120, T126–T128, T134 |
| BR17 lifecycle/revoke/retention | T045–T047, T074, T095 | T119, T128–T130, T134 |
| BR18 completion/audit | T073, T076–T077, T087, T097 | T127, T134, T137–T141 |
| T08-01..20 | T026–T110 | T111–T134, T138 |
| NFR01–03/06/08/10–24 | T081–T110 | T120–T136, T137–T142 |
| NFR04/05/07/09 partial scope | metrics/refs in T055/T100/T109 | T133, owner/shared evidence in T137/T142 |

## Done when

- [X] Every task has an ID, one architecture label, an action and exact file path
- [X] Contract checkpoint passes before implementation consumers
- [X] Domain precedes use cases, ports precede adapters, migration precedes integration tests
- [X] No skipped/xfail/fake/development result is counted as production-like or Layer3 evidence
- [X] All BR/AC/T08/QR/NFR map to implementation, mandatory tests and final evidence
- [X] DRAFT contracts/checkpoints are not promoted without their explicit evidence gate

## P1 durable-persistence delta (2026-11-08)

- [X] T143 [A] Add the short-transaction durable review service for DB-clock lease CAS and atomic inbox/decision/effect/outbox writes in `src/data_platform/layer2/quality_review/application/durable_review.py`.
- [X] T144 [I] Complete tenant-scoped SQL repositories and UoW exposure for review, wait-set, quality report, publication, receipt, retention pin, inbox and outbox authority in `src/data_platform/layer2/quality_review/infrastructure/db/`.
- [X] T145 [S] Require durable M08 UoW outside explicit test/development profiles and make Layer 5 quality reads use the owner UoW in `src/data_platform/layer2/quality_review/composition.py` and `src/data_platform/layer5/management_gateway/layer2_quality_runtime.py`.
- [X] T146 [T] Prove restart persistence, tenant isolation, duplicate reuse and atomic rollback locally in `tests/layer2/integration/quality_review/test_durable_review_persistence.py`.
- [ ] T147 [T] Execute real PostgreSQL competing claim/decision, restart, rollback and migration-upgrade gates using `tests/layer2/integration/quality_review/test_postgres_durable_concurrency.py`; blocked until `L2_P1_POSTGRES_TEST_URL` points at an isolated test database.

## P2 shared-runtime wiring delta (2026-11-08)

- [X] T148 [S] Add conditional M08 aggregate-gate queue/dispatcher registration and structured readiness without claiming final publication in `src/data_platform/bootstrap.py`, `src/data_platform/layer2/composition.py` and `src/data_platform/layer5/management_gateway/layer2_runtime.py`.
- [X] T149 [T] Prove exactly one run-level M08 node and require `FINAL_MANIFEST` before M01 final success in `tests/layer2/unit/processing_workflow/test_snapshots.py` and M01 propagation tests.
- [ ] T150 [T] Execute early review intake, wait-set/rework closure and final publication receipt through the real broker/worker path; deferred to the configured M08/publication prompt and not counted as P2 PASS.

## P3 trusted review and owner-effect delta (2026-11-08)

- [X] T151 [S] Mount management V2 on the actual API process and install a server-owned principal from the existing file-backed bearer boundary in `src/data_platform/bootstrap.py` and `src/data_platform/layer5/management_gateway/api_v2.py`.
- [X] T152 [A] Replace response-only lease/decision handlers with committed M08 UoW commands, exact request hashing, duplicate reuse and stale/conflict mapping in `src/data_platform/layer5/management_gateway/layer2_quality_runtime.py` and `api_v2.py`.
- [X] T153 [I] Persist the exact bounded `ReviewOutcomeV2` in the existing M08 outbox envelope and add public-port owner dispatch/receipt reconciliation in `src/data_platform/layer2/quality_review/application/`.
- [X] T154 [S] Add tenant-scoped cursor task listing, exact-version detail and metadata-only evidence preview without raw PII/vector exposure in the management V2 surface.
- [X] T155 [T] Verify trusted bearer identity, HTTP-to-SQL restart readback, same-key duplicate/different-hash conflict, stale browser, tenant isolation and owner receipt reconciliation in the P3 focused suites.
- [X] T156 [I] Persist root-target rework lineage in the M08 UoW and enforce the two-cycle policy across successor task identities and process restart.
- [ ] T157 [I] Configure concrete M05/M06/M07 V2 owner handlers and a broker worker in the deployable runtime; blocked because the current extended module bindings expose step executors only, not typed review apply/query handlers.
- [ ] T158 [T] Execute the full HTTP→PostgreSQL→broker→real owner successor→receipt→M01 resume journey, two-reviewer/renew race and owner-failure recovery on isolated infrastructure; no isolated PostgreSQL/broker owner runtime is configured in this workspace.

## P4 final-publication delta (2026-11-08)

- [X] T159 [A] Require the complete evidence-backed QR-001..QR-015 content result set for actual machine evaluation without converting ERROR to NOT_APPLICABLE.
- [X] T160 [D] Bind final manifests to workflow snapshot, input/policy roots, applicability proof, exact accepted entries and evidence/source retention dependencies.
- [X] T161 [I] Implement the V3 durable encrypted-artifact bridge with plaintext identity/checksum/size verification and truthful DEVELOPMENT/PRODUCTION_LIKE environment kind.
- [X] T162 [A] Implement durable prepare/external-commit/receipt-verification/head-CAS/published-outbox orchestration with stable publication keys and retry reuse.
- [X] T163 [A] Replace fixed reconcile/revoke responses with durable commands; gate revoke by server-configured DATA_STEWARD and deny visibility immediately after local REVOKED commit.
- [X] T164 [T] Prove required publication, exact receipts, retry non-duplication, visibility gating, corrupted required artifact failure and M01 completion binding using the encrypted local bridge.
- [ ] T165 [S] Register the M08 publication outbox worker and M01 completion consumer on the real broker process; blocked until a concrete M08 worker binding is supplied to bootstrap.
- [ ] T166 [T] Execute concurrent PostgreSQL head/cancel races, timeout-after-store-commit and broker/process-restart recovery; no isolated PostgreSQL/broker profile was supplied.

## P7 final validation delta (2026-11-08)

- [X] T167 [E] Add the repeatable three-mode operations/recovery handoff in `integration/layer2/P7-operations-runbook.md`.
- [X] T168 [T] Execute focused recovery/security/performance, architecture, contract, migration, static and frontend gates and record their exact classification in `integration/layer2/evidence/system-completion/P7.md`.
- [ ] T169 [T] Raise whole-repository branch coverage from 78.46% to the unchanged 85% gate by testing uncovered bootstrap/runtime/management paths; the P7 validation must remain FAIL until this passes.
- [ ] T170 [T] Execute the PostgreSQL/two-worker/two-reviewer and five process-fault boundaries in an isolated PostgreSQL/broker/encrypted-object-store topology; blocked by the unavailable Docker daemon and missing complete Compose topology.
- [ ] T171 [T] Execute the trusted browser journey and retain a safe trace/screenshots; blocked because no browser surface is connected.
- [ ] T172 [T] Execute 100-concurrent status/review load, 1-to-4 worker scaling and chaos measurements with an explicit test environment and acceptance thresholds.

## Final local-business implementation delta (2026-11-09)

- [X] T173 [S] Compose the durable SQLite `LOCAL_BUSINESS` API/dispatcher profile and one-command startup in `src/data_platform/demo/local_business.py`, `local_business_api.py` and `scripts/dev_management.py`.
- [X] T174 [I] Execute M06 semantics, M07 chunk/local deterministic embedding, M08 quality/review/effect/publication and M01 authoritative completion through public step contracts.
- [X] T175 [S] Add tenant-scoped semantic/chunk owner projections and connect the production frontend pages without raw vector/evidence payloads.
- [X] T176 [T] Prove three positive journeys, negative no-publish, duplicate reuse and process restart in `tests/layer2/e2e/test_local_business_runtime.py` and the public HTTP journey script.
- [X] T177 [T] Make pytest importlib collection mode canonical in `pyproject.toml` without lowering or removing the 85% quality gate.
- [X] T178 [E] Add the repeatable runbook, safe synthetic trace IDs, readiness matrix section and final local-business evidence.

