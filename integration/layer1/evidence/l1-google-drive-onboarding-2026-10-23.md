# Google Drive onboarding and durable metadata discovery — 2026-10-23

Status: **CP-L1-B AUTOMATED PASS; CP-L1-C AUTOMATED PASS / LIVE `PENDING_EXTERNAL`; PRODUCTION UNAVAILABLE**.

## Scope and baseline

- Base commit: `c4a22cdf010a38b7b76ba90b9daf4e2851cbf553`; implementation is intentionally
  uncommitted and unpushed.
- The change completes the development/test-gated Google Drive source flow from one-time Service
  Account input through durable metadata-only discovery. It does not promote the connector in
  production.
- No database migration was required. `DriveTraversalCheckpointV1` is stored in the existing
  M03-owned `DiscoveryCheckpointRow.coverage` JSON document.
- Locked dependencies: `google-auth==2.41.1` and `google-api-python-client==2.187.0` in
  `pyproject.toml` and `uv.lock`.

## CP-L1-B — credential and onboarding evidence

- Service Account JSON accepts only the reviewed Google fields, requires `type=service_account`,
  `client_email`, `private_key` and `token_uri`, and is bounded to 64 KiB. Parsing performs no
  provider call.
- Vault storage is encrypted at rest, tenant-scoped, restart-resolvable and revocable. Unknown
  fields and malformed inputs fail with a constant safe message.
- Source registration exchanges the secret exactly once, passes only `credential_ref` to M01 and
  revokes the reference if registration fails.
- The response exposes only reference ID, credential type, masked identifier and timestamp. GET,
  configuration and checkpoint projections contain no Service Account JSON or private key.
- The browser wizard supports paste/upload, client-email sharing guidance, multiple root IDs,
  Shared Drive ID, recursion, MIME filters, shortcut policy and max depth. Creation ends at
  `DRAFT` / `NOT_RUN` and does not auto-start a run.

## CP-L1-C — automated discovery evidence

- The only Google client surface is `files.get` plus `files.list`, using
  `drive.metadata.readonly`; download, export, media and content methods are absent.
- Validation checks every explicit root for existence, folder type, trash state and Shared Drive
  membership. There is no root or full-text auto-discovery.
- Discovery is BFS over multiple roots with all page tokens, Shared Drive `corpora=drive` /
  `driveId`, stable `gdrive://<drive-or-my-drive>/<file-id>` identities, deduplication, shortcut
  non-traversal and depth protection.
- Credential-free checkpoints are saved after every accepted provider page. Restart resumes the
  page token/queue/visited/dedup state; cancellation, deadline and page/item/byte budgets are
  checked before another provider call. A partial or failed traversal never creates a candidate.
- 401 is not retried; 403 and 404 remain distinct; 429/5xx use a bounded three-attempt exponential
  backoff with jitter; timeout and protocol errors are normalized without provider bodies.

## Verification record

Focused Google Drive/backend suites passed 44 tests. The Drive source component suite passed two
journeys. API drift, TypeScript, ESLint and production build passed. Desktop/narrow Playwright E2E
passed with 35 observed management requests and 18 screenshots. The focused suites cover vault
whitelist/limits/isolation/revoke, gateway rollback and
safe receipt, metadata-client allow-list/retries, root validation, pagination/BFS/shared-drive/
dedup/cycle handling, checkpoint save/resume/cancel/partial behavior, generated OpenAPI, MongoDB
regression, and the Google Drive component/browser journey.

The final full backend functional suite passed 418 tests without coverage enforcement. The prior
full coverage execution passed all 416 tests present at that point, but the repository-wide release
gate remains FAIL at 80.89% versus the configured 85%; this pre-existing global gap is not
represented as a PASS.

## Live acceptance — `PENDING_EXTERNAL`

No real Google credential or folder was available in this environment, so no live PASS is claimed.
To close CP-L1-C live acceptance:

1. Create a least-privilege Google Cloud Service Account and retain its JSON only for the one-time
   wizard submission.
2. Share each selected root folder with its `client_email` as Viewer. For a Shared Drive, add the
   account as a member and record the Shared Drive ID.
3. Start the stack with profile `development` or `test` and
   `DATA_PLATFORM_ENABLE_GOOGLE_DRIVE_RUNTIME=true`; production/CI must remain fail-closed.
4. Create the source, refresh the detail page and confirm `DRAFT`, validation `NOT_RUN`, discovery
   `NOT_RUN`, an opaque credential reference, and no key material.
5. Run Validate, then Discover. Confirm only Drive v3 `files.get`/`files.list` calls with the
   metadata-readonly scope; capture multi-page/nested results and restart once mid-traversal to
   prove resume.
6. Revoke folder access and repeat validation to capture the safe 403/404 behavior. Cancel a
   separate discovery before its next page and confirm no further provider call or candidate.
7. Store sanitized request/response logs, run/candidate IDs and timings in a new dated evidence
   file; never retain the JSON or private key.

Rollback is non-destructive: set the activation flag to false and restart. Existing source,
checkpoint, audit and encrypted vault records remain for controlled review/revocation.
