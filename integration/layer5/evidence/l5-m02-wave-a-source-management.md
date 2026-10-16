# L5-M02 Wave A source-management evidence — 2026-10-16

Implemented routes: `/sources`, `/sources/new`, `/sources/:id`. The OpenAPI client is generated and
passes drift/type/lint checks. Unit tests pass with one worker (8/8); production build passes. The
accessibility smoke exceeded its original five-second timeout on this machine; after raising its
budget to 15 seconds, the clean rerun passed (1/1, no serious/critical violations). Browser
golden-path screenshots are not claimed:
the backend correctly exposes MongoDB/S3/Drive as BETA and the wizard therefore has no enabled
connector.

Browser E2E passed at desktop and 390px narrow viewports with 12 same-origin management GETs and
10 screenshots. New evidence is `sources-{desktop,narrow}.png` and
`source-wizard-locked-{desktop,narrow}.png`; the run proves refresh/navigation cause no provider
mutation, not a golden path.

Inactive routes remain Assets, Operations/Runs, Approvals, Audit and Settings. Rollback uses the
legacy console without deleting it; select exactly one frontend root at a time.

