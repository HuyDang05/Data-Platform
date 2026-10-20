# MongoDB Atlas UI readiness evidence — 2026-10-20

## Result

Functional code readiness is **PASS**. Live deployment acceptance is **PENDING USER-OWNED
ATLAS**. The repository-wide coverage gate remains **PENDING**: all 384 backend tests pass, but
aggregate coverage is 80.97%, below the configured 85% threshold. This pre-existing suite-wide
quality gate is reported separately and is not being weakened or hidden for this feature.

The canonical production composition now supports browser source creation, encrypted one-time
credential capture, durable validation/discovery, restart-safe polling and MongoDB catalog metadata
projection. No Atlas password or document payload is returned to the browser.

## Automated evidence

- Complete Python suite without the coverage gate: 384 passed, 2 dependency-deprecation warnings.
- Complete Python suite with coverage: 384 functional tests passed; aggregate coverage 80.97%, so
  the configured 85% gate failed.
- Python architecture/source/M03/gateway selection: 89 passed.
- MongoDB catalog/adapter selection: 14 passed, including TLS SRV construction, scope filtering,
  metadata operations and invalid-host rejection.
- L5 gateway API selection: 14 passed.
- Frontend unit/component: 14 passed.
- Accessibility smoke: 1 passed.
- TypeScript typecheck and ESLint: passed.
- OpenAPI generated-client drift: passed.
- Vite production build: passed (bundle-size warning only; performance optimization is deferred).
- Browser E2E: passed for desktop and narrow viewports; 15 connectors, catalog-only negative path,
  enabled source creation and six-step source wizard; no provider action on page load.

Browser evidence:

- `screenshots/source-wizard-desktop.png`
- `screenshots/source-wizard-narrow.png`
- `l5-m02-browser-e2e.json`

## Live acceptance still required

Use `docs/runbooks/mongodb-atlas-ui-onboarding.md` with a user-owned Atlas database. Record the
created source ID, successful validation run ID and successful discovery run ID here. This evidence
cannot be replaced by a synthetic password, a mock provider or a direct code/configuration change.
