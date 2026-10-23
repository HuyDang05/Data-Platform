# L1-M03 production review, publication and handoff — 2026-10-23

Status: **CP-L1-D AUTOMATED FUNCTIONAL PASS; CP-L1-E AUTOMATED CONTRACT PASS;
LIVE POSTGRESQL/PROVIDER `PENDING_EXTERNAL`**.

## Migration and durable state

- New forward revision `l1m03_0002` follows `l1m03_0001`; no released migration was edited.
- Adds append-only candidate reviews, immutable artefacts and candidate decision versioning.
- Artefacts store checksum, byte length, serialized bytes, organization/source/config binding,
  timestamp and retention state. Writes verify SHA-256 and deduplicate within an organization.
- Existing candidate, manifest, reference, receipt, audit and outbox tables remain authoritative.

## Transaction boundary

Publication opens one SQLAlchemy transaction, locks the candidate/current manifest, verifies the
successful discovery and current M01 source/config binding, invokes the M01-owned publication
participant, then writes the M03 manifest, read reference, command receipt, audit and outbox event.
An exception before commit rolls back all effects. Same idempotency key and payload returns the
stored receipt; a changed payload returns `M03-IDEMPOTENCY-CONFLICT`.

## Security and authorization

- VIEWER is read-only; OPERATOR owns source/run commands; DATA_STEWARD/APPROVER owns review and
  decision; administrator roles remain policy supersets at the gateway.
- Candidate/assets/manifest/handoff/audit reads and all mutations are organization-scoped.
- Stale decision versions, unresolved reviews, rejected candidates, invalid bindings and wrong
  organizations fail closed.
- Layer 2 handoff contains published eligible metadata and an opaque `credential_ref_id`; it never
  contains password, private key, service-account JSON, token or file content.
- Disabled/archived sources, expired/revoked references and non-published assets cannot resolve.

## Automated verification

- Repository functional suite: **442 passed**; Ruff PASS; mypy PASS across **466 source files**.
- Frontend: **10 files / 21 tests** plus **1 accessibility test** passed; TypeScript, ESLint,
  generated API drift and production build passed (existing bundle-size advisory only).
- Desktop/narrow browser E2E passed with **44 management requests** and **20 screenshots**.
- Focused production/gateway/artefact/migration regression: 41 tests passed before the full run.
- CP-L1-D covers NEEDS_REVIEW resolution, approval, publish, replay, manifest history and source
  publication projection.
- CP-L1-E covers published-asset-only handoff, opaque credential reference and invalidation gates.

## Honest limitations

- This environment has not executed fresh/upgrade/backup/restore against a deployment PostgreSQL
  instance, so that evidence remains `PENDING_EXTERNAL`.
- Google Drive live-provider acceptance remains `PENDING_EXTERNAL` and production-gated.
- No Layer 2 extraction, parsing or OCR exists in this change.
- No global publication-complete or CP03-v2 PASS is claimed.
