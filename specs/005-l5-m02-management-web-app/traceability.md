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

Full UI-to-provider golden paths are not claimed while canonical Wave A remains `BETA`.

## Canonical-runtime error containment (2026-10-20)

Operational capabilities missing from the canonical M01/M03 composition now fail closed as
browser-safe Problem Details 503 instead of an unhandled 500. Production navigation and direct
routes do not query those capabilities. Regression evidence consists of 11 focused backend tests,
14 frontend unit/component tests, the accessibility smoke, API drift check, production build and a
desktop/narrow browser run whose network log contains only dashboard, connector and source GETs.
