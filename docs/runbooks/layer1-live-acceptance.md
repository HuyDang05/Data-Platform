# Layer 1 live acceptance and evidence runbook

This runbook is executed by the project owner because it requires owner-controlled MongoDB Atlas
and Google Drive credentials. Until every row below has evidence, record `PENDING_EXTERNAL`; do not
set `LAYER1_IMPLEMENTED`, CP03-v2 PASS or enable Google Drive by default in production.

## Evidence header

Record the commit SHA, UTC timestamp, OS/Python/Node versions, environment name, PostgreSQL and
Redis service identifiers (never secrets), migration heads and sanitized source/run/candidate IDs.
Capture browser screenshots and redacted API responses. Never capture a connection URI,
service-account JSON, private key, access token or provider content.

## MongoDB Atlas journey

1. Start PostgreSQL, Redis, API, worker and management web app; confirm migration heads
   `f000_0001` and `l1m03_0002`.
2. Through the UI create an Atlas source using a least-privilege metadata user.
3. Validate, then explicitly discover. Expected: terminal `SUCCEEDED`; tree is
   database → collection → index; no document/sample content appears.
4. Refresh the browser, restart API and worker, and revisit the source. Expected: source, run,
   candidate and assets persist with unchanged stable identities/checksum.
5. Record collection/index projection, sanitized network log and absence of document read calls.

## Google Drive journey

Use `google-drive-setup.md`, then:

1. Create the source through the UI, validate and discover the nested acceptance folder.
2. Verify PDF/DOCX/TXT, unsupported file, shortcut and native/image/CSV cases match MIME policy v1.
3. If the dataset spans pages, verify checkpoint/resume produces deterministic order/checksum.
4. Resolve every `NEEDS_REVIEW` item with actor/reason, approve the candidate and publish once.
5. Verify idempotent replay does not create a second manifest and stale version is rejected.
6. Inspect the Layer 2 handoff: only eligible asset references, checksum/provenance and an active,
   expiring read reference are present; no content or credential is present.
7. Refresh and restart API/worker. Expected: candidate, reviews, manifest, audit and assets persist.
8. Capture a browser network log proving no `download`, `export` or `alt=media` provider call.

## Recovery and failure injection

Perform each controlled check and record expected/actual result:

| Check | Expected result |
| --- | --- |
| API restart after discovery | Durable source/run/candidate/assets reload unchanged |
| Worker restart between Drive pages | Lease/checkpoint resumes; no duplicate candidate |
| Celery redelivery | Idempotent no-op or same terminal result |
| One transient provider failure | Bounded retry; safe terminal code; explicit retry action only when allowed |
| Cancel queued/running discovery | Terminal `CANCELLED`; no candidate written |
| PostgreSQL temporarily unavailable | Safe Problem Details/unavailable state; no fabricated metrics |
| Redis temporarily unavailable | Health is degraded/unavailable; durable state remains in PostgreSQL |
| Stale candidate/version | `M03-STALE-CANDIDATE`; current manifest unchanged |
| Read-reference expiry/revoke | Handoff fails closed without exposing credential/content |
| Source disable/archive | No new provider operation; audit/revoke lifecycle retained |
| Frontend reconnect | GET/polling recovers and never creates a command |
| Artefact backup/restore | Restored checksum equals original and candidate remains readable |

## Required evidence package

Attach sanitized screenshots, management API/network log, provider-side read-only audit where
available, restart timestamps, migration output, backup/restore checksum, full quality-gate output
and a signed CP-L1-A…F decision. Any missing item keeps the corresponding checkpoint pending.

