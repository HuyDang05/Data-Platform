# Google Drive UI onboarding — 2026-10-23

Status: **CP-L1-B AUTOMATED PASS; LIVE CP-L1-C `PENDING_EXTERNAL`**.

The generated OpenAPI client now exposes a discriminated MongoDB/Google Drive create request. The
six-step source wizard renders connector-specific credential and scope fields, masks private-key
material in review, clears the one-time input after success, and displays the resulting
`DRAFT` / `NOT_RUN` receipt. Refresh performs only GET; Validate and Discover remain explicit user
commands.

Automated evidence consists of the `SourceCreatePage` component journey and the desktop/narrow
Playwright journey in `scripts/run-e2e.mjs`. The browser journey creates a development-preview
Drive source, refreshes it, explicitly runs Validate then Discover, checks that key material never
appears, and asserts the browser makes no Google API, download, export or media request. The preview
uses an ephemeral encrypted vault and does not represent live-provider evidence.

Production remains fail-closed. Live acceptance and rollback steps are recorded in
`integration/layer1/evidence/l1-google-drive-onboarding-2026-10-23.md`.
