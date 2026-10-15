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
