# Tasks: L5-M02 — Management Web Application

**Input**: `spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/`, `quickstart.md`.
**Rule**: Contract and generation precede consumers; verification and evidence are last.

## Phase 1 — Contract checkpoint

- [X] T001 [C] Refine typed dashboard/catalog/detail response schemas in `specs/004-l5-m01-management-gateway/contracts/openapi-management-gateway-v1.yaml` (WEB-FR-003/004/006/014).
- [X] T002 [C] Define UI routes and GET-only browser boundary in `specs/005-l5-m02-management-web-app/contracts/ui-route-contract.md` (WEB-FR-002/009/010).
- [X] T003 [P] [T] Extend producer contract verification in `tests/layer5/contract/test_management_gateway_contract.py` (WEB-FR-014).
- [X] T004 [E] Record additive compatibility and package decisions in `specs/005-l5-m02-management-web-app/research.md` and `docs/version-matrix.md`.

**Checkpoint**: OpenAPI schemas resolve and generated consumer types can be produced before UI code.

## Phase 2 — UI domain and design system

- [X] T005 [D] Implement runtime schemas, view mappings, labels and catalog filter invariants in `frontend/management-web-app/src/features/management/model.ts` (WEB-FR-003–008).
- [X] T006 [P] [D] Implement route/navigation availability model in `frontend/management-web-app/src/app/navigation.tsx` (WEB-FR-001/002).
- [X] T007 [P] [S] Implement Ant Design tokens, responsive layout, focus and feedback styles in `frontend/management-web-app/src/styles/` (WEB-FR-011–013).
- [X] T008 [P] [T] Add model/filter unit tests in `frontend/management-web-app/src/features/management/model.test.ts`.

## Phase 3 — Frontend foundation and legacy boundary

- [X] T009 [I] Create strict Vite/TypeScript/ESLint/Vitest/Playwright foundation and pinned lockfile under `frontend/management-web-app/` (WEB-SC-006).
- [X] T010 [I] Configure the development proxy and production base in `frontend/management-web-app/vite.config.ts` (WEB-FR-010).
- [X] T011 [I] Mark `frontend/management-console/README.md` legacy/deprecated and document single-root rollback in `docs/runbooks/local-development.md` (WEB-FR-015, WEB-SC-007).
- [X] T012 [P] [T] Add lockfile/version/legacy boundary verification in `frontend/management-web-app/src/test/foundation.test.ts`.

## Phase 4 — Application and API adapter

- [X] T013 [A] Generate OpenAPI types into `frontend/management-web-app/src/api/generated/schema.ts` and add drift scripts in `frontend/management-web-app/package.json` (WEB-FR-014).
- [X] T014 [A] Implement same-origin typed reads and Problem Details normalization in `frontend/management-web-app/src/api/management.ts` (WEB-FR-008–010).
- [X] T015 [P] [A] Configure TanStack Query lifecycle and cache defaults in `frontend/management-web-app/src/app/providers.tsx` (WEB-FR-008).
- [X] T016 [P] [T] Add API boundary and error tests in `frontend/management-web-app/src/api/management.test.ts`.

## Phase 5 — Application surfaces

- [X] T017 [S] Implement application shell, enabled/disabled navigation, top bar, breadcrumb, status, user and notification region in `frontend/management-web-app/src/app/AppShell.tsx` (WEB-FR-001/002/011–013).
- [X] T018 [S] Implement real dashboard states in `frontend/management-web-app/src/features/dashboard/DashboardPage.tsx` (WEB-FR-003/008/009).
- [X] T019 [S] Implement 15-item catalog and five filter groups in `frontend/management-web-app/src/features/connectors/ConnectorCatalogPage.tsx` (WEB-FR-004/005/007/008).
- [X] T020 [S] Implement server-authoritative connector detail in `frontend/management-web-app/src/features/connectors/ConnectorDetailPage.tsx` (WEB-FR-006/007/008).
- [X] T021 [S] Wire router, providers and entry point in `frontend/management-web-app/src/app/router.tsx`, `src/main.tsx` and `index.html` (WEB-SC-001).
- [X] T022 [P] [T] Add dashboard/catalog/detail component tests in `frontend/management-web-app/src/features/**/*.test.tsx` (WEB-SC-001/002/004).

## Phase 6 — Verification and evidence

- [X] T023 [T] Add axe accessibility smoke tests in `frontend/management-web-app/src/test/accessibility.test.tsx` (WEB-SC-005).
- [X] T024 [T] Add a real L5-M01 preview server and Playwright GET-only journeys in `frontend/management-web-app/e2e/` and `scripts/run_management_gateway_preview.py` (WEB-SC-002/003/005).
- [X] T025 [T] Run API generation drift, typecheck, lint, unit/component, accessibility, browser E2E and production build gates (WEB-SC-006).
- [X] T026 [E] Record requirement traceability in `specs/005-l5-m02-management-web-app/traceability.md`.
- [X] T027 [E] Record routes, screenshots, network evidence, limitations and rollback in `integration/layer5/evidence/l5-m02-management-web-app.md`.

## Dependencies and parallel work

- T001–T004 block generated client and all surface work.
- T005/T006/T007 can proceed in parallel after the contract checkpoint; T008 consumes T005.
- T009/T010 precede executable frontend gates; T011 is independent and preserves rollback.
- T013 consumes T009 and blocks T014; T015 is independent after foundation; T016 consumes T014.
- T017 precedes route page integration; T018–T020 may proceed in parallel after T005/T014/T015.
- T021 integrates T017–T020. T022–T024 consume the completed routes. T025 gates T026/T027.

## Done when

- [X] Every task has an ID, label, action and exact path.
- [X] All 15 functional requirements and seven success criteria map to code/tests/evidence.
- [X] No skipped/xfail test or fixture-only screen is counted as production evidence.
- [X] Legacy files remain and exactly one production frontend root is selected.

## 2026-10-16 Convergence — Wave A source-management UI

- [ ] T028 [C] Extend the canonical L5-M02 user behavior and acceptance criteria for `/sources`, the six-step wizard and `/sources/:id` in `specs/005-l5-m02-management-web-app/spec.md`, `data-model.md` and `contracts/ui-route-contract.md`.
- [X] T029 [A] Regenerate the OpenAPI client and implement typed source/run mutations, Problem Details and query invalidation in `frontend/management-web-app/src/api/`.
- [X] T030 [S] Implement searchable/filterable/sortable source registry states in `frontend/management-web-app/src/features/sources/SourceListPage.tsx`.
- [X] T031 [S] Implement the six-step schema-driven source wizard with masked review and receipt in `frontend/management-web-app/src/features/sources/SourceCreatePage.tsx`.
- [X] T032 [S] Implement source detail sections, backend-authoritative actions and restart-safe run polling/cancel/retry in `frontend/management-web-app/src/features/sources/SourceDetailPage.tsx` and `RunStatusPanel.tsx`.
- [X] T033 [S] Enable only completed source routes/navigation in `frontend/management-web-app/src/app/router.tsx` and `navigation.tsx`.
- [ ] T034 [T] Add unit/component/accessibility/browser tests for MongoDB and file golden paths plus catalog-only, structured-file, credential, timeout and refresh negatives in `frontend/management-web-app/src/` and `e2e/`.
- [ ] T035 [E] Record generated-client drift, commands, screenshots, active/inactive routes, provider setup and rollback in `specs/005-l5-m02-management-web-app/traceability.md` and `integration/layer5/evidence/l5-m02-wave-a-source-management.md`.

**Wave A dependency**: T028 → T029 → T030/T031/T032 → T033 → T034 → T035. UI never contacts providers or stores secrets.

## Phase 8: Convergence — Assets, operations, approvals and audit UI

- [X] T036 [C] Extend canonical UI behavior/routes for `/assets`, `/operations/runs`, `/approvals` and `/audit` in `specs/005-l5-m02-management-web-app/spec.md`, `data-model.md` and `contracts/ui-route-contract.md` per O01–O08.
- [X] T037 [A] Regenerate the client and add typed asset/run/review/publication/manifest/handoff/audit queries and mutations in `frontend/management-web-app/src/api/` per O01–O08.
- [X] T038 [S] Implement NoSQL/file Asset Explorer and detail with fact origin, eligibility, provenance, evidence and warnings in `frontend/management-web-app/src/features/operations/OperationalPages.tsx` per O01/O02.
- [ ] T039 [S] Implement run list/detail, filters, progress, history and allowed actions in `frontend/management-web-app/src/features/operations/` per O03 (list/detail/progress/history complete; filters and command controls remain).
- [X] T040 [S] Implement candidate review, HITL eligibility, approval/rejection/request-changes, publication receipt and handoff state in `frontend/management-web-app/src/features/operations/OperationalPages.tsx` per O02/O04–O07.
- [X] T041 [S] Implement browser-safe audit list/detail filters in `frontend/management-web-app/src/features/operations/OperationalPages.tsx` per O08.
- [X] T042 [S] Enable only completed navigation/routes in `frontend/management-web-app/src/app/` per AC1.
- [ ] T043 [T] Add unit/component/accessibility/browser journeys and all negative publication cases in `frontend/management-web-app/src/` and `e2e/` per O09/AC1–AC9 (MongoDB onboarding browser evidence is complete; full review/publication and file-provider mutation journeys remain pending).
- [X] T044 [E] Record screenshots, route matrix, network evidence, checkpoint result and rollback in `specs/005-l5-m02-management-web-app/traceability.md` and `integration/layer5/evidence/l5-m02-review-publication.md` per AC10.

**Dependency**: T036 → T037 → T038/T039/T040/T041 → T042 → T043 → T044. No review or publish decision is client-authoritative.

## Phase 9: Convergence — accessibility, performance and cutover

- [ ] T045 [S] Complete run/audit filters, backend-authoritative run controls, manifest history and responsive tables per H04/H07 (partial).
- [ ] T046 [T] Add keyboard, focus-order, screen-reader, contrast, form-error, reduced-motion and small-viewport checks for every active route per H04 (partial).
- [ ] T047 [T] Establish thesis-scale dashboard/catalog/source/run/asset performance budgets and evidence per H05 (missing).
- [ ] T048 [I] Make the new management application the default only after production gateway parity, real golden paths, rollback rehearsal and security/migration gates per H07 (missing).
- [ ] T049 [E] Update user guide, route matrix, version/support matrix and cutover/rollback report per H08/H09 (documents updated; final cutover evidence remains blocked).

**Dependency**: T045 → T046/T047 → T048 → T049. Legacy removal is not authorized by this phase.

## Phase 10: 2026-10-20 canonical-runtime error containment

- [X] T050 [A] Fail closed with Problem Details 503 when a gateway reader lacks an operational capability in `src/data_platform/layer5/management_gateway/application.py`, with unit and API regression coverage.
- [X] T051 [S] Disable navigation and API reads for operational routes absent from the canonical composition while retaining honest deep-link states in `frontend/management-web-app/src/app/`.
- [X] T052 [S] Replace deprecated Ant Design props and add the SVG favicon in `frontend/management-web-app/`.
- [X] T053 [T] Update browser E2E to prove unsupported routes issue no API request and rerun typecheck, lint, tests, accessibility, contract drift and production build gates.
- [X] T054 [E] Align the route contract and local/user runbooks with the canonical production capability boundary.

**Dependency**: T050/T051/T052 → T053 → T054. This phase contains runtime errors; it does not claim M03 production parity or complete T039/T043/T045–T049.

## Phase 11: MongoDB Atlas self-service onboarding

- [X] T055 [C] Specify one-time credential capture, masked receipt and explicit Atlas validate/discover behavior in `specs/005-l5-m02-management-web-app/spec.md` and the L5-M01 OpenAPI contract.
- [X] T056 [D] Implement a server-managed credential vault and MongoDB source registration orchestration without returning raw secrets.
- [X] T057 [I] Compose the pinned PyMongo adapter with durable M03 validation/discovery workers and production source projections.
- [X] T058 [S] Replace the generic source form with MongoDB Atlas fields, masked review and receipt; enable source create/detail from backend policy.
- [X] T059 [T] Add contract, secret-redaction, adapter, API, component and browser tests for credential isolation, normalized timeout failures and durable refresh recovery.
- [ ] T060 [E] Run deployment acceptance against a user-owned Atlas project and record the validation/discovery run IDs. The shipped connector is `AVAILABLE` from executable adapter and contract evidence; environment-specific acceptance cannot be fabricated without an Atlas account.

**Dependency**: T055 → T056 → T057 → T058 → T059 → T060. T060 is the remaining live deployment-evidence gate, not a reason to collect credentials outside the UI or reactivate the synchronous preview manager.

## Phase 12: MongoDB source-wizard state retention

- [X] T061 [S] Bind every Ant Design wizard field through React Hook Form controllers, retain
  unmounted-step values in memory, validate before advancing and submit only the canonical complete
  form in `frontend/management-web-app/src/features/sources/SourceCreatePage.tsx`.
- [X] T062 [T] Add a component regression journey covering identity, credential and discovery-scope
  forward/back navigation, masked review and the final source payload in
  `frontend/management-web-app/src/features/sources/SourceCreatePage.test.tsx`.
- [X] T063 [T] Extend desktop and narrow browser E2E with source-wizard forward/back retention checks
  without submitting a provider command in `frontend/management-web-app/scripts/run-e2e.mjs`.

**Dependency**: T061 → T062/T063. State retention is limited to the open wizard and does not authorize
localStorage/sessionStorage persistence of credentials.

## Phase 13: Multi-connector generated API boundary

- [X] T064 [C] Consume the gateway `connector_key` discriminator and generated MongoDB/Google Drive source-create union without hand-editing generated TypeScript.
- [X] T065 [T] Regenerate the API client and pass drift check, strict TypeScript compilation, lint, unit/component tests and production build while keeping the visible wizard MongoDB-only.
- [X] T066 [E] Record that Google Drive UI activation remains out of scope until the backend connector is production `AVAILABLE`.

**Dependency**: T064 → T065 → T066. Contract support does not make the Drive option selectable.

## Phase 14: Google Drive source wizard and run journey

- [X] T067 [C] Extend the browser model and route contract for a development-gated Google Drive onboarding path.
- [X] T068 [S] Split MongoDB and Google Drive wizard fields, including Service Account upload/paste, roots, Shared Drive, recursion, MIME filters, shortcuts, max depth, masked review and sharing instructions.
- [X] T069 [A] Submit the generated discriminated union once, clear credential input after completion and navigate to source detail without starting a run.
- [X] T070 [T] Add component/browser journeys for create → refresh → validate → discover and assert no provider/content operation from the browser.
- [X] T071 [E] Record CP-L1-B/CP-L1-C UI evidence and live acceptance steps.

**Dependency**: T067 → T068/T069 → T070 → T071. Production remains fail-closed until release approval.

## Phase 15: Browser action to durable-run compatibility

- [X] T072 [A] Translate the browser-safe `validate` and `discover` source actions to the canonical
  durable-run kinds `validation` and `discovery` at the Layer 1 management facade boundary.
- [X] T073 [T] Add a production-orchestration regression test proving both source actions enqueue
  the correct durable run kind and retain the browser-safe response kind.
- [X] T074 [I] Make the Windows development launcher terminate complete API/worker/Vite process
  trees and reject occupied management ports instead of accepting readiness from a stale runtime.
- [X] T075 [E] Re-run the real source command through the Vite proxy and record its accepted and
  terminal durable-run evidence without exposing the Atlas credential.

**Dependency**: T072 → T073 → T074 → T075. The mapping is provider-neutral and does not contact
MongoDB during page load or bypass the explicit-action policy.

## Phase 16: Connector-aware data model and assets

- [X] T076 [C] Extend the generated API/browser model with stable node identity, hierarchy, eligibility, provenance and candidate metadata.
- [X] T077 [S] Replace dynamic key tables with Drive and MongoDB tree presentations and connector-specific technical details.
- [X] T078 [A] Add name/MIME/eligibility/folder/review filters, asset detail and explicit loading/empty/error/unavailable states without automatic discovery.
- [X] T079 [T] Add UI tree/filter/detail, no-content security and MongoDB regression coverage.
- [X] T080 [T] Prove Drive create/validate/discover/tree and restart-safe refresh on desktop and narrow browser profiles.
- [X] T081 [E] Record browser evidence and screenshots without claiming publication readiness.

**Dependency**: T076 → T077/T078 → T079/T080 → T081.

## Phase 17: Production review and publication workflow

- [X] T082 [C] Regenerate candidate review/publication contracts with organization and version headers.
- [X] T083 [A] Send expected versions and idempotency keys and render safe conflict/error feedback.
- [X] T084 [S] Drive review/decision/publish buttons exclusively from backend `allowed_actions`.
- [X] T085 [S] Display manifest history, publication receipt and Layer 2 handoff state.
- [X] T086 [T] Preserve component, accessibility, API drift and browser regression coverage.
- [X] T087 [E] Link UI evidence to CP-L1-D/E without treating preview state as production storage proof.

**Dependency**: T082 → T083/T084 → T085 → T086 → T087.

## Phase 18: Layer 1 final release gate

- [X] T088 [A] Compose organization-scoped dashboard metrics and honest platform-health
  availability from durable backend state.
- [X] T089 [S] Enable Assets, Runs, Approvals and Audit production routes and use backend
  `allowed_actions` for cancel/retry/review/publication.
- [X] T090 [T] Add release-path persistence, idempotency, review-gate and SQL adapter tests and
  restore repository branch coverage to at least 85% without exclusions.
- [X] T091 [T] Run Ruff, mypy, architecture, contracts, backend, frontend, accessibility, API drift,
  security and desktop/narrow browser gates.
- [X] T092 [D] Update migration head, local/Drive/live runbooks, traceability and checkpoint
  evidence with an honest pending-external decision.
- [ ] T093 [E] Execute owner-credential MongoDB Atlas and Google Drive live acceptance, recovery,
  backup/restore and failure-injection rehearsal.
- [ ] T094 [E] Approve CP-L1-A…F and production Google Drive activation against an exact commit.

**Dependency**: T088/T089 → T090/T091 → T092 → T093 → T094. T093/T094 require project-owner
credentials and infrastructure and are intentionally not simulated.

## 2026-10-24 closure reconciliation

T028/T034/T035/T039/T043/T045/T046/T049 are superseded where later phases T055–T092 provide the
same source, asset, run, review, responsive and evidence behavior. Thesis-scale performance,
default cutover, owner-credential live acceptance, recovery and approval remain open under
T047/T048/T060/T093/T094. The automated frontend gate passes; it does not satisfy those external
tasks.

## Phase 19: Connector-aware source-wizard maintenance

- [X] T095 [S] Preserve the selected connector when navigating from connector detail to source
  creation, and add Google Drive/MongoDB regression coverage for the wizard entry point.

## Phase 20: M06–M08 operator workflow (P6)

- [X] T096 [A] Add a session-only bearer-token adapter and V2 review/quality/publication API
  client with runtime validation and Problem Details status preservation.
- [X] T097 [S] Replace hard-coded future-module cards with backend readiness and extend run detail
  with M06/M07/M08 step/output counts, honest completion labels and review/publication links.
- [X] T098 [S] Implement role-gated M08 queue/detail, lease commands, idempotent decisions,
  202-effect polling, 409 reload and evidence redaction states.
- [X] T099 [S] Implement quality report, manifest groups/omissions/receipts, reconcile/revoke and
  authoritative lifecycle polling without optimistic publication success.
- [X] T100 [S] Add M06/M07 routes that explicitly report missing list-reader bindings instead of
  presenting fabricated semantic/chunk data.
- [X] T101 [T] Add component/auth/accessibility regressions and pass typecheck/lint/build/unit
  gates for the new routes.
- [ ] T102 [E] Complete the real-browser review/publication journey and screenshots after a
  configured P5 model/source and durable M08 review task are available.

**Dependency**: T096 → T097/T098/T099/T100 → T101 → T102. T102 cannot be replaced by mocked
network success or fixture-only state.

## Phase 21: Layer 2 run-detail performance (2026-11-14)

- [X] T103 [A] Consume paginated Layer 2 step/asset/output collections without a single multi-megabyte response in `frontend/management-web-app/src/api/management.ts`.
- [X] T104 [S] Load output projection only after the operator opens Outputs or Entity Resolution in `frontend/management-web-app/src/features/layer2/Layer2Pages.tsx`.
- [X] T105 [D] Accept lightweight step projections with output counts and omitted embedded output bodies in `frontend/management-web-app/src/features/layer2/model.ts`.
- [X] T106 [T] Pass strict TypeScript no-emit checking and ESLint for the changed Layer 2 frontend surfaces.
- [X] T107 [S] Replace skipped-step progress with backend-authoritative end-to-end asset progress and M02–M05 module counters in `frontend/management-web-app/src/features/layer2/Layer2Pages.tsx`.

## Phase 22: MongoDB `_id` binding UX (2026-11-14)

- [X] T108 [S] Add an `_id` type selector defaulting to per-collection automatic detection and explain the bounded identity-only behavior in `SourceCreatePage.tsx`.
- [X] T109 [T] Verify the wizard preserves and submits `id_bson_type=auto` without exposing credentials or sampled identities.

## Phase 23: Layer 2 operator run controls (2026-11-15)

- [X] T110 [A] Add the typed `restart` control client alongside cancel and checkpoint-reusing replay in `frontend/management-web-app/src/api/management.ts`.
- [X] T111 [S] Expose stop, safe replay, stop-and-fresh-restart and bulk stop controls with explicit confirmations on Layer 2 run list/detail pages in `frontend/management-web-app/src/features/layer2/Layer2Pages.tsx`.
- [X] T112 [T] Verify active fresh restart and bulk active-run cancellation in `frontend/management-web-app/src/features/layer2/Layer2Pages.test.tsx`.

## Phase 24: Cancellation dead-end recovery (2026-11-15)

- [X] T113 [S] Treat `CANCEL_REQUESTED` as operator-controllable on list and detail pages instead of disabling every action in `frontend/management-web-app/src/features/layer2/Layer2Pages.tsx`.
- [X] T114 [S] Expose `Hoàn tất dừng`, safe replay and fresh restart concurrently for a cancellation-pending current attempt, and include pending cancellations in bulk stop.
- [X] T115 [T] Add a regression proving cancellation-pending controls stay enabled and dispatch the authoritative backend action in `frontend/management-web-app/src/features/layer2/Layer2Pages.test.tsx`.

## Phase 25: Simplified process controls (2026-11-15)

- [X] T116 [S] Replace stop, safe replay, fresh restart and bulk stop UI with exactly `Xóa process` and `Chạy lại process` on list/detail pages.
- [X] T117 [S] Keep both controls enabled on historical attempts and confirm destructive lineage deletion explicitly.
- [X] T118 [T] Verify the two-control surface, historical-attempt restart and delete navigation in `frontend/management-web-app/src/features/layer2/Layer2Pages.test.tsx`.

## Phase 26: Approval-to-Layer-2 re-handoff (2026-11-15)

- [X] T119 [A] Load the complete paginated Layer 2 run inventory before deciding whether an approval source already has a process.
- [X] T120 [S] Enable `Publish lại vào Layer 2` for a PUBLISHED candidate whose source has no Layer 2 process, reusing its CURRENT manifest instead of creating a duplicate manifest version.
- [X] T121 [S] Keep publication disabled with a direct process link while the source still exists in Layer 2 processing.
- [X] T122 [T] Verify both deleted-process re-handoff and existing-process blocking in `frontend/management-web-app/src/features/operations/OperationalPages.test.tsx`.

## Phase 27: Layer 2 mutation header integrity (2026-11-15)

- [X] T123 [A] Merge per-request headers with the required management actor headers without allowing `RequestInit` to replace the complete header set.
- [X] T124 [S] Preserve HTTP status and render FastAPI validation issue locations instead of collapsing 422 responses into a generic message.
- [X] T125 [T] Verify re-handoff sends organization, principal, role and idempotency headers together in `frontend/management-web-app/src/api/management.test.ts`.

## Phase 28: Manual M05 cohort launcher (2026-11-15)

- [X] T126 [S] Add a live readiness table on the Entity Resolution page with per-source M04 progress and blocking reason.
- [X] T127 [S] Require at least two backend-ready selected sources before enabling `Bắt đầu Entity Resolution`.
- [X] T128 [S] Label M04-complete processing rows as `Sẵn sàng chạy M05` instead of generic running.
- [X] T129 [T] Pass strict TypeScript production build and the Entity Resolution page regression test.
