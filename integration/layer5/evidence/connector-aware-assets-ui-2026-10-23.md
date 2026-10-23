# Connector-aware data model/assets UI evidence — 2026-10-23

Status: **AUTOMATED UI/E2E PASS; READY FOR REVIEW; PUBLICATION NOT COMPLETE**.

## Implemented behavior

- Source detail reads the backend asset projection and does not create validation or discovery work
  during initial load, refresh, filtering or detail selection.
- Google Drive displays an explicit drive/root/folder/file tree with node icons and filters for
  name, MIME, eligibility, folder and review state.
- MongoDB displays database/collection/index and retains technical metadata without document or
  sample content.
- Asset detail displays technical metadata, fact origin, provenance, eligibility reason, policy
  version, candidate checksum/version and change type. There is no Layer 1 content preview.
- Loading, empty, error and unavailable states are explicit. The browser does not infer allowed
  actions or eligibility.

## Automated evidence

- Component coverage: Drive mixed-state tree/filter/detail, Mongo hierarchy, empty/unavailable
  states, backend query/error behavior and no automatic discovery.
- Browser coverage: isolated preview API port 8011; Google Drive create -> validate -> discover ->
  wait for durable run -> display tree/detail -> reload -> verify persisted assets, on desktop and
  narrow viewports.
- The browser run observes management API requests only and asserts that no provider content route
  is requested.
- Machine-readable evidence: `integration/layer5/evidence/l5-m02-browser-e2e.json`.
- Screenshots:
  - `integration/layer5/evidence/screenshots/drive-assets-desktop.png`
  - `integration/layer5/evidence/screenshots/drive-assets-narrow.png`

## Verification record

- Frontend unit suite: 10 files / 21 tests passed.
- Accessibility suite: 1 test passed.
- API drift check, TypeScript typecheck, ESLint and production build passed; the build reports only
  the existing chunk-size advisory.
- Desktop and narrow browser E2E passed with 44 management requests and 20 screenshots.
- `npm test -- --run`: **10 files / 21 tests passed** on the final sequential run.
- `npm run test:a11y`: **1 test passed**.
- `npm run typecheck`, `npm run lint`, `npm run check:api`, `npm run build` and
  `node --check scripts/run-e2e.mjs`: PASS. Production build retains only the existing bundle-size
  advisory.
- Repository backend: **441 tests passed**; Ruff passed; mypy passed across **465 source files**.

## Remaining checkpoints

- Browser evidence uses the deterministic persistent preview, not a user-owned live Drive account.
- Production Drive activation and live restart/cancel acceptance remain `PENDING_EXTERNAL`.
- No approval, manifest publication or Layer 2 handoff was executed or claimed.
