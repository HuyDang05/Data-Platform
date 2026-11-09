# Traceability: L5-M02 Management Web Application

| Requirement | Implementation | Verification / evidence |
| --- | --- | --- |
| WEB-FR-001–002 | `src/app/AppShell.tsx`, `navigation.tsx`, `router.tsx` | component/browser navigation evidence |
| WEB-FR-003 | `features/dashboard/DashboardPage.tsx` | dashboard component test; desktop/narrow E2E screenshots |
| WEB-FR-004–005 | `features/connectors/ConnectorCatalogPage.tsx`, `ConnectorCard.tsx` | 15-card component and browser assertions |
| WEB-FR-006–007 | `features/connectors/ConnectorDetailPage.tsx`, `canCreateSource` | detail E2E proves no create path when denied |
| WEB-FR-008 | `components/AsyncState.tsx`, query states, `ManagementApiError` | API/component tests and retained stale banner |
| WEB-FR-009–010 | `api/management.ts`, Vite proxy | E2E network evidence contains management GET only |
| WEB-FR-011–013 | Ant tokens, `styles/global.css`, Ant icon imports | axe smoke plus desktop/narrow browser audits |
| WEB-FR-014 | generated `schema.ts`, `generate:api`, `check:api` | drift command and L5-M01 producer contract tests |
| WEB-FR-015 | legacy README and local runbook | foundation test and preserved legacy directory |
| WEB-SC-001–007 | combined routes, tests, evidence and rollback | `integration/layer5/evidence/l5-m02-management-web-app.md` |

No Layer 1 implementation is owned or redefined by this module.

## Operational review delta (2026-10-16)

| Requirement | Implementation | Verification / evidence |
| --- | --- | --- |
| O01–O02 | `features/operations/OperationalPages.tsx` asset list/detail and fact-origin projection | operational component tests; desktop/narrow screenshots |
| O03 | run list/detail with backend polling, progress, history and correlation ID | gateway integration tests; browser route evidence |
| O04–O06 | candidate/HITL/decision/publish UI and backend gates | Wave A manager unit tests and gateway integration test |
| O07 | receipt handoff projection and consumer-shape assertions | `test_golden_candidate_publish_handoff_and_restart` |
| O08 | safe audit page | operational component/browser evidence |
| O09 | two reference golden paths, eligibility/stale/idempotency/role/restart negatives | `integration/layer5/evidence/l5-m02-review-publication.md` |

The earlier preview-only golden paths remain historical evidence; canonical MongoDB execution is
tracked separately below, while file-provider golden paths are still pending.

## Canonical-runtime error containment (2026-10-20)

Operational capabilities missing from the canonical M01/M03 composition now fail closed as
browser-safe Problem Details 503 instead of an unhandled 500. Production navigation and direct
routes do not query those capabilities. Regression evidence consists of 11 focused backend tests,
14 frontend unit/component tests, the accessibility smoke, API drift check, production build and a
desktop/narrow browser run whose network log contains only dashboard, connector and source GETs.

## MongoDB Atlas self-service delta (2026-10-20)

| Requirement | Implementation | Verification / evidence |
| --- | --- | --- |
| WEB-FR-016–018 | Atlas six-step wizard, encrypted credential vault, M01 registration facade | vault, gateway contract/API and source-registry tests |
| WEB-FR-019 | PyMongo metadata-only client and durable M03 validate/discover workers | adapter tests, M03 durable-store tests and architecture suite |
| WEB-FR-020 | source detail polling and collection/validator/index projection | component tests and desktop/narrow source-wizard screenshots |
| US-05 scenario 6 | controlled source-wizard fields with in-memory retention across unmounted steps | `SourceCreatePage.test.tsx` forward/back and complete-payload regression |
| Atlas deployment acceptance | user-owned Atlas project | pending one real UI validation/discovery run; see `integration/layer5/evidence/mongodb-atlas-ui-readiness.md` |

MongoDB is now the sole core connector with production create/validate/discover actions. The
synchronous Wave A preview manager remains transition reference only and is not composed by
`build_layer1_composition`.

## Generated multi-connector boundary (2026-10-22)

| Requirement | Implementation | Verification / evidence |
| --- | --- | --- |
| Discriminated source-create client | generated `schema.ts` from L5-M01 OpenAPI | API drift check and TypeScript typecheck |
| MongoDB compatibility | existing wizard submits the MongoDB union member | component/unit regression suite |
| Drive activation safety | no selectable Drive wizard path while backend status is `BETA` | catalog/action policy plus production build |

The generated file is not hand-maintained. Production remains unavailable; a development/test-only
Google Drive wizard and automated browser journey are now covered by
`integration/layer5/evidence/google-drive-ui-onboarding-2026-10-23.md`. Live provider acceptance is
still `PENDING_EXTERNAL`.

## Google Drive onboarding delta (2026-10-23)

| Requirement | Implementation | Verification / evidence |
| --- | --- | --- |
| Drive generated request/receipt | OpenAPI discriminated union and `CredentialReceipt`; generated `schema.ts` | contract drift, TypeScript and gateway contract tests |
| Connector-specific wizard | `SourceCreatePage.tsx`, conditional Zod validation | Mongo regression plus Drive component journey |
| Secret-safe DRAFT creation | one-time paste/upload, masked review, post-success clear, no automatic run | component and desktop/narrow browser assertions |
| Explicit runtime journey | source detail refresh, Validate and Discover commands | ephemeral preview browser E2E; no browser provider/content request |

## Durable run action compatibility fix (2026-10-23)

| Requirement | Implementation | Verification / evidence |
| --- | --- | --- |
| Explicit Validate/Discover action | Browser actions are translated at `Layer1ManagementFacade.request_run` to the canonical M03 durable kinds | `test_request_run_translates_browser_action_to_canonical_durable_kind` covers both actions and their browser-safe response projection |

This corrects the production-only `422 unknown run kind` failure that occurred before the MongoDB
adapter was invoked. Provider connection failures remain separate, normalized run outcomes.

Live verification after replacing the stale Windows process tree: source
`01a166a4-3dda-7830-acfc-7f071e37b16c` returned HTTP `202` for Validate; durable run
`ca0ddf74-ee87-4b91-89a7-7039ceb60e51` reached `SUCCEEDED`, and the persisted source validation
projection changed to `SUCCEEDED`.

## Connector-aware model/assets delta (2026-10-23)

| Requirement | Implementation | Verification / evidence |
| --- | --- | --- |
| Backend-owned persistent assets | source asset endpoint and typed generated model | source-detail query tests plus browser reload |
| Drive tree and filters | `ConnectorAssetExplorer.tsx` | mixed eligibility, MIME/folder/review/name filter tests |
| Mongo technical hierarchy | connector-specific database/collection/index rendering | Mongo tree regression test |
| Honest states and no automatic command | source detail query states | loading/empty/error/unavailable and no-discovery tests |
| Metadata/provenance detail, no preview | fixed detail fields and security notice | content/credential absence assertions |
| Desktop/narrow journey | isolated preview on port 8011 | `l5-m02-browser-e2e.json` and Drive screenshots |

Evidence: `integration/layer5/evidence/connector-aware-assets-ui-2026-10-23.md`.

## Production review/publication delta (2026-10-23)

| Requirement | Implementation | Verification / evidence |
| --- | --- | --- |
| Optimistic review/decision | generated client sends `expected_version` | conflict and component regression |
| Backend-authoritative buttons | approval detail consumes `allowed_actions` | TypeScript/component/browser gates |
| Explicit idempotent publish | generated publish operation and receipt UI | gateway replay/conflict tests |
| Manifest and handoff state | manifest-history table and publication receipt | desktop/narrow E2E plus API tests |
| Credential safety | browser-safe handoff projection only | contract/security assertions |

Production PostgreSQL migration/restore evidence remains linked from
`integration/layer1/evidence/l1-m03-review-publication-handoff-2026-10-23.md`.

## Final release-gate delta (2026-10-24)

| Requirement | Implementation | Verification / evidence |
| --- | --- | --- |
| Real dashboard and operational navigation | organization-scoped durable summary; Assets/Runs/Approvals/Audit routes | gateway/runtime tests and desktop/narrow E2E |
| Complete source detail | sanitized config, runs, assets, candidate, manifest/handoff and audit queries | source-detail component tests; refresh-safe browser journey |
| Backend-authoritative actions | cancel/retry/review/approve/publish consume `allowed_actions` | runtime/gateway tests; operational page tests |
| Durable publication boundary | manifest, read reference, receipt, outbox and audit rows | `test_management_runtime_release_paths.py` and SQL boundary tests |
| Recovery/security | restart/redelivery/cancel/stale/expiry tests; redaction and org isolation | full suite + security marker; final evidence report |
| Repository quality | frozen lock, migration, Ruff, mypy, architecture/contracts, backend/frontend/E2E | 461 backend tests, 85.10% branch coverage; `l1-final-release-gate-2026-10-24.md` |
| Live acceptance | owner-run Atlas/Drive and recovery rehearsal | `docs/runbooks/layer1-live-acceptance.md`; `PENDING_EXTERNAL` |

The 2026-10-24 closure rerun patched Zod to 4.6.7 and Vitest to 4.1.12. `npm ci`, API drift,
typecheck, lint, 22 unit/component tests, accessibility, production build, desktop/narrow E2E and
`npm audit` all pass; audit reports zero vulnerabilities. The run used unsupported Node 23.7.0, so
supported-Node release sign-off plus T093/T094 remain pending.

## Connector-aware wizard-entry fix (2026-10-27)

| Requirement | Implementation | Verification / evidence |
| --- | --- | --- |
| Google Drive detail opens the Google Drive wizard | connector detail carries `connector=google-drive`; source creation validates and consumes the requested connector | `ConnectorDetailPage.test.tsx` and `SourceCreatePage.test.tsx` |
| Generic source creation keeps its existing behavior | absent or unknown connector values fall back to MongoDB | existing MongoDB source-wizard component tests |
| Frontend regression safety | connector-specific link and first wizard step are asserted without issuing provider/content requests | 24 unit/component tests, TypeScript, ESLint and production build pass |

## M06–M08 operator workflow delta (P6, 2026-11-08)

| Requirement | Implementation | Verification / evidence | Result |
| --- | --- | --- | --- |
| Honest readiness/run completion | capability projection cards; M06–M08 run counts; final-publication warning | Layer2 component tests | AUTOMATED PASS |
| Trusted review workflow | session-only token, backend session, role-hidden actions, exact binding and evidence | QualityPages component + V2 integration tests | AUTOMATED PASS |
| Lease/decision semantics | claim/renew/release, stable payload idempotency, 202 polling and 409 reload | API/component and durable backend tests | AUTOMATED PASS |
| Quality/publication | quality scores/gate, groups, omissions, receipts, reconcile/revoke polling | TypeScript/lint/build and M08 API tests | AUTOMATED PASS |
| M06/M07 list/detail | honest no-reader state; no fabricated domain rows | route/component inspection | BLOCKED API BINDING |
| Browser refresh/restart journey | real backend, task, effect, final manifest and screenshots | `integration/layer2/evidence/system-completion/P6.md` | BLOCKED ENVIRONMENT |

The frontend distinguishes code presence, configuration, worker readiness, accepted commands,
applied effects and final publication. It does not treat a successful processing run as a
published manifest.
