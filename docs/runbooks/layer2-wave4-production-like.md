# Layer 2 Wave 4 production-like runbook

## Status and scope

Wave 4 supplies a production-like durability seam originally scoped to M01-M05. Layer 2 M06,
M07 and M08 are now implemented, but this profile does not configure or provide live acceptance
for them, so every Layer 3 handoff from this profile remains `BLOCKED_INCOMPLETE_LAYER2`. There is
no force-publish operation. Live MongoDB Atlas and Google Drive acceptance are `PENDING` until
dedicated credentials and synthetic datasets are supplied.

This runbook covers the production-like profile only. The development runtime
(`scripts/dev_management.py`) runs M01-M08 end to end and publishes M08 manifests; see
[system-overview.md](../architecture/system-overview.md).

| Capability | Status |
| --- | --- |
| Typed fail-fast configuration | Implemented; locally tested |
| PostgreSQL catalog/outbox/ack/anomaly/backup metadata | Implemented; SQLite integration fixture tested; live PostgreSQL pending |
| S3-compatible SigV4 adapter | Implemented; live MinIO/S3 acceptance pending |
| AES-256-GCM envelope encryption | Implemented; round-trip and tamper tested |
| PostgreSQL M05 blocking index and organization HMAC tokens | Implemented; local tests; production-like composition rejects local index |
| Reconciliation and retention candidate selection | Implemented; deterministic fixture tested |
| Backup manifest and decrypt/read restore drill | Implemented; deterministic fixture tested; no external backup drill evidence |
| Layer 3 contract/outbox/ack | V2 candidate seam only; no real Layer 3 consumer |
| Metrics/traces/alerts | Operational snapshot implemented; external collector/dashboard/alert delivery pending |
| Load/soak/chaos | Deterministic recovery cases only; thesis-scale and soak evidence pending |

## Configuration

Keep credentials and keys in files outside the repository. Set `DATA_PLATFORM_PROFILE` to
`production_like` and configure the PostgreSQL, Redis, S3-compatible endpoint/bucket/region/access
key, secret-key file, base64-encoded 32-byte master-key file and key version shown in
`.env.example`. Durable publication, persistent index, recovery worker/scheduler, observability and
the Layer 2 runtime gates must all be enabled.

Bootstrap fails instead of falling back to local filesystem, in-memory index or a test consumer.
Run migrations to `l2w4_0001` before starting API and workers. The health endpoint is
`GET /api/management/v1/layer2/platform-health`.

## Artifact lifecycle and publication

The lifecycle is `STAGING -> STAGED -> VERIFIED -> COMMITTED -> WAITING_PUBLICATION`, with explicit
quarantine/failure/expiry/deletion transitions. Readers reject uncommitted content. Upload is
encrypted before the catalog row is committed. Catalog commit and reference-only outbox insertion
share one database transaction; retries use deterministic catalog/handoff IDs and a unique
organization-scoped idempotency key. A conflicting checksum is rejected.

The outbox contains only immutable identity, version, checksum, lineage and completeness state.
M01-M05 output is intermediate. Until M06-M08 bindings and final-publication evidence are active,
acknowledgement cannot turn it into a final Layer 3-visible artifact.

## Reconciliation, retention and recovery

The console shows the result on "Sức khỏe hệ thống" (`/monitoring/health`) but has no buttons for
these operations: call the gateway (`POST /api/management/v1/layer2/operations/reconciliation`,
`/operations/backups`, `/operations/backups/{backup_id}/restore-drill`) with the identity headers, an
`Idempotency-Key` where required and role `OPERATOR`. Start with a reconciliation dry-run.
The bounded scan detects missing objects, ciphertext checksum mismatch, orphan objects and stuck
publication. The confirmed operation records sanitized anomaly codes; it does not delete content.

Retention classes are `TRANSIENT` (7 days), `STANDARD` (90 days), `EVIDENCE` (365 days) and
`LEGAL_HOLD` (no automatic candidate). Candidate selection and deletion are separate. Only an
artifact already transitioned to `EXPIRED` can be deleted. Direct deletion is not exposed in the
management API.

## Backup and restore drill

The backup endpoint creates an organization-scoped manifest with artifact count and SHA-256
checksum. The restore-drill endpoint requires an operator, `Idempotency-Key` and `confirm=true`; it
decrypts and reads every catalog artifact and verifies its plaintext checksum before marking the
manifest verified. This is a verification drill, not a provider-level database/object-store
disaster-recovery replacement.

## Observability and alerts

The platform-health projection exposes environment profile, DB/store readiness, encryption mode
and key version, module/index/recovery state, lifecycle counts, outbox depth, anomaly codes, latest
backup, contract status, live-provider evidence state and final-publication blockers. It never
returns keys, credentials or payloads. Configure external alerts for non-zero anomaly count,
growing outbox depth, backup verification age and dependency health; external alert delivery and
trace backend remain pending.

## Live provider evidence procedure

Use dedicated synthetic Atlas and Drive sources. Supply secrets only through configured secret
files/environment. Run the provider acceptance suites plus the M01-M05 workflow, inspect encrypted
object metadata, checkpoint/replay counts and UI. Record commit, profile, contract/policy versions,
timestamps, counts and checksums; never record raw data or secrets. If secrets are missing, record
`SKIPPED_MISSING_CREDENTIAL`, never `PASS`.

## Known limitations

- M06-M08 code exists; production runtime profiles, live evidence and a real Layer 3 consumer are missing.
- S3/MinIO, live PostgreSQL, Atlas and Drive have no Wave 4 live evidence in this workspace.
- Object reconciliation reads each bounded ciphertext to verify its checksum; tune the limit for
  large artifacts.
- M03 parser raw-reference lookup is process-local and needs a durable reference index before
  multi-process use.
- No thesis-scale load/soak result or full fault-injection matrix has been captured.
- V2 publication contracts remain `CANDIDATE`; provider-dependent and final handoff contracts are
  not promoted to `STABLE`.
