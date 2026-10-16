# L5-M02 assets, operations, approvals and audit evidence

Date: 2026-10-16. Checkpoint: `PARTIAL`.

Active routes: `/assets`, `/assets/:id`, `/operations/runs`, `/operations/runs/:id`, `/approvals`,
`/approvals/:id`, `/audit`. `/settings` remains disabled. All pages use the generated L5-M01 client;
the browser never contacts a provider and page load never triggers validate/discover/publish.

Evidence:

- frontend unit/component: 12/12 passed;
- accessibility smoke: 1/1 passed with no serious/critical dashboard violation;
- type-check, ESLint, OpenAPI drift check and Vite production build passed;
- browser E2E passed at 1440x1000 and 390x844 with 20 management GET requests and 18 screenshots;
- screenshots are under `integration/layer5/evidence/screenshots/`;
- two backend reference journeys (MongoDB and S3 PDF) passed through candidate, approval, manifest,
  handoff and restart; negative gates cover unresolved review, out-of-scope-only, stale version,
  duplicate publish and unauthorized actor.

Not claimed: provider-backed UI mutation journeys. Canonical Wave A remains `BETA`, so the creation
wizard is correctly locked. Run filters/actions and audit filters are also remaining UI parity work.

Rollback: remove the seven operational child routes and restore their four navigation entries to
disabled. No legacy frontend, source payload or provider credential is deleted or migrated.
