# Management runtime cutover report

> Historical decision from 2026-10-16. Superseded quality numbers are retained below for audit.
> Current release-gate evidence is
> `integration/layer1/evidence/l1-final-release-gate-2026-10-24.md`.

Date: 2026-10-16. Decision: **NO-GO / NOT CUT OVER**.

The React application and L5-M01 routes are implemented and browser-tested, but production parity
is incomplete. Provider execution is not ready, trusted session-derived RBAC is absent, full fresh
and upgrade migration evidence is incomplete, aggregate coverage is below 85%, and no real NoSQL
plus file journey has passed. Therefore the default production runtime is not changed and legacy
components are retained as deprecated/reference rollback assets.

## Rollback procedure

1. Stop the React/Vite management process or remove its static mount.
2. Restore the previous single legacy frontend root; never serve both roots ambiguously.
3. Keep operational PostgreSQL/Supabase, Redis, migrations, source history and manifests intact.
4. Disable Wave B bindings back to `NOT_IMPLEMENTED` if their local adapter change is implicated.
5. Record the failing correlation/evidence before resuming traffic.

No legacy component was deleted in this checkpoint.

## Gate evidence

- Frontend type-check, lint, 12 unit/component tests, one accessibility smoke test, OpenAPI drift
  check and production build passed.
- Browser E2E passed at 1440x1000 and 390x844 with 18 screenshots, keyboard focus checks, no
  serious/critical axe finding and no automatic validate/discover/publish request.
- `npm audit` reports 0 vulnerabilities after dependency updates. Release evidence must be rerun on
  a supported Node version; the evidence workstation uses unsupported Node 23.7.0.
- Python regression behavior passed: 364 tests. The repository gate still fails because aggregate
  coverage is 81.43%, below the required 85%.
- The production bundle is 1,485.77 kB (471.70 kB gzip), above the current 500 kB chunk warning;
  no approved performance budget/result exists.

Accordingly, neither `LAYER1_IMPLEMENTED = True` nor `L1-CP03-v2 PASS` is authorized.

## 2026-10-24 addendum

The automated gate now passes with 461 backend tests and 85.10% branch coverage; the management
routes, Drive metadata candidate workflow, review/publication/handoff and migration head
`l1m03_0002` are composed. The cutover decision remains **NO-GO / PENDING_EXTERNAL** because live
Atlas, live owner-controlled Drive and recovery/backup evidence have not been supplied.

The additive migration rollback is operational, not destructive: stop traffic, disable the new
connector/action capability and restore the previous application build while retaining all rows.
Do not downgrade `l1m03_0002` or delete candidate/manifest/reference tables during incident
response. A schema downgrade requires a separately reviewed data-retention plan and backup proof.
