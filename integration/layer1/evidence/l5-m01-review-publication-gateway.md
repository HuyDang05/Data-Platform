# L5-M01 operational review/publication gateway evidence

Date: 2026-10-16. Status: `PARTIAL / REFERENCE PROFILE`.

Implemented browser-safe routes cover assets, runs, candidates, HITL review, approval decisions,
publication, manifest history, Layer 2 handoff and audit. Backend publication enforces successful
validation/discovery, candidate approval, resolved `NEEDS_REVIEW`, at least one `ELIGIBLE` asset,
expected manifest version and idempotency-key replay. `OUT_OF_SCOPE` assets are excluded.

Verification:

- 9 focused manager/API tests passed, including unauthorized actor, stale candidate, duplicate
  command, structured file, restart persistence and MongoDB/S3 handoff consumer shape.
- Generated OpenAPI client drift check, TypeScript type-check, lint and production build passed.
- Handoff contains manifest/source/config/adapter/data-kind/eligible-reference/read-reference,
  provenance/time/contract/checksum and contains no credential or raw payload.
- Full Python regression executed 346 functional tests successfully; the command remains red because
  aggregate coverage is 81.26%, below the repository-wide 85% gate.

Limitation: `PersistentWaveAManager` is a local reference profile. It must be replaced by the
production M03 facade/outbox/persistence composition before L5-M01 T032 and CP03-v2 can pass.

Rollback: disable the operational navigation/routes and restore the prior generated client. The
legacy UI and PostgreSQL reference workflow remain untouched.
