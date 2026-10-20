# Wave B and hardening evidence — 2026-10-16

Decision: **NO-GO / NOT CUT OVER / CP03-v2 NOT PASS**.

## Delivered evidence

- DynamoDB, Cassandra and SharePoint injected-client metadata adapters implement bounded,
  metadata-only validation/discovery shapes, pagination cursors, normalized failures and cleanup.
- A deterministic six-core conformance suite covers the adapter contract for MongoDB, S3-compatible,
  Google Drive, DynamoDB, Cassandra and SharePoint.
- The canonical catalog remains exactly 15 entries: six thesis-core `BETA` entries and nine
  catalog-only `NOT_IMPLEMENTED` entries. Every entry is VIEW-only.
- Management mutations have role and organization headers at the gateway boundary; viewer denial
  and organization-scoped source listing have automated tests. These headers are not yet a trusted
  session identity and therefore do not satisfy the production RBAC gate.
- Frontend type-check, lint, 12 unit/component tests, one accessibility smoke test, OpenAPI drift
  check and production build pass.
- Browser E2E passes at desktop and narrow viewports with keyboard focus checks, zero
  serious/critical axe findings, 18 screenshots and no automatic validate/discover/publish request.
- `npm audit` reports zero vulnerabilities for the installed tree.
- Python behavior passes 364 tests; Ruff passes.

## Unmet gates

- Repository coverage is 81.43%, below the required 85%.
- No live-provider credential/conformance/E2E run exists for any core connector.
- No independent real NoSQL and unstructured-file UI-to-persistence/restart-to-Layer-2 pair exists.
- Production provider execution remains fail-closed; the preview manager is not production state.
- Trusted session-derived RBAC, full tenant enforcement, CSRF/CORS release proof, secret-canary
  release proof, fault injection, migration upgrade/fresh proof and performance budgets are absent.
- The built main JavaScript chunk is 1,485.77 kB (471.70 kB gzip), above Vite's 500 kB warning.
- Tests ran on Node 23.7.0, which is outside the current supported toolchain engine range; release
  sign-off must rerun on Node 20.19+, Node 22.13+, or Node 24+.

## Rollback and preservation

No legacy UI, synchronous M03 transition reference, PostgreSQL demo, operational PostgreSQL data,
migration or manifest history was deleted. Roll back by stopping the React management process,
restoring the prior single legacy frontend root and leaving provider actions disabled. Never serve
both frontend roots ambiguously.
