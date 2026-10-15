# L5-M02 Management Web Application evidence

**Date**: 2026-10-15  
**Status**: PASS for the requested App Shell, Dashboard, Connector Catalog and Connector Detail increment

## Operational routes

| Route | Status | Evidence |
| --- | --- | --- |
| `/dashboard` | ACTIVE | real `GET /api/management/v1/dashboard`; desktop/narrow screenshots |
| `/connectors` | ACTIVE | real 15-item catalog; five filter dimensions; desktop/narrow screenshots |
| `/connectors/:connectorKey` | ACTIVE | real detail read; backend-authoritative action visibility |
| `/` | ACTIVE redirect | redirects to `/dashboard` |
| Sources, Assets, Operations/Runs, Approvals, Audit, Settings | NOT ACTIVE | labelled `Sắp có`; no link or route action |

## Browser evidence

`npm run test:e2e` starts the real L5-M01 FastAPI preview and the production Vite build, then
executes both workflows at 1440×1000 and 390×844. Result:

- PASS: 15 connector cards.
- PASS: catalog-only/non-available detail has no create button or wizard path.
- PASS: all 8 observed API requests are `GET /api/management/v1/...`.
- PASS: zero validate, discover or publish request on load/refresh.
- PASS: zero serious/critical axe violation on dashboard and connector detail.
- PASS: six screenshots generated under `integration/layer5/evidence/screenshots/`.
- Machine-readable run: `integration/layer5/evidence/l5-m02-browser-e2e.json`.

## Verification

| Gate | Result |
| --- | --- |
| OpenAPI producer contract | PASS — 2 tests |
| Generated-client drift | PASS |
| TypeScript strict type-check | PASS |
| ESLint | PASS, zero warnings |
| Unit/component tests | PASS — 8 tests |
| Accessibility component smoke | PASS — 1 test |
| Browser E2E/accessibility | PASS — 2 workflows × 2 viewports |
| Production build | PASS |
| Repository Python regression | PASS — 333 tests; Ruff and mypy pass |
| Repository contract verifier | PASS |

The production bundle reports a non-blocking chunk-size warning; performance optimization is
outside this business-logic-first increment. npm audit also reports transitive dependency findings
that require the separately deferred security review; no audit auto-fix was applied.

## Legacy and rollback

The legacy files `frontend/management-console/index.html`, `styles.css` and `app.js` remain present
and unchanged. `README.md` marks the directory `LEGACY / DEPRECATED / ROLLBACK ONLY`.

Rollback: stop serving `frontend/management-web-app/dist` and select
`frontend/management-console` as the single static root. Do not serve both roots, delete either
tree, change Layer 1 data, or run a migration downgrade.
