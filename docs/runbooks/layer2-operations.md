# P7 operations and recovery runbook

This runbook is for M06-M08 validation and demonstration. It deliberately separates local fixture
evidence, live provider/model evidence, and production-like durability evidence. A successful local
fixture run is not evidence that a model, source, broker, object store, or browser journey is live.

## 1. Prerequisites and version pins

- Python 3.12 (P7 used 3.12.11) and the repository `.venv`.
- `uv` matching the lock workflow (P7 used 0.12.7).
- Node matching `frontend/management-web-app/package.json`: `^20.19`, `^22.13`, or `>=24`.
- Docker Engine plus Compose for an isolated durability environment. The CLI alone is insufficient.
- An isolated test tenant, PostgreSQL database whose name contains `test`, broker namespace, and
  object-store bucket. Never fault-inject the normal developer or production environment.

Initial checks:

```powershell
.venv\Scripts\python.exe scripts\dev.py doctor --profile test
.venv\Scripts\python.exe scripts\dev.py migration-check
uv --cache-dir .p7-uv-cache sync --frozen --check
.venv\Scripts\python.exe scripts\preflight_layer2_models.py
```

`preflight_layer2_models.py` exit 3 means the model configuration is absent; it is not a successful
live-model check.

## 2. Configuration contract (names only)

Do not put secret values in commands, reports, JSON profiles, or source control.

| Scope | Required configuration |
| --- | --- |
| local trusted management | `DATA_PLATFORM_DEV_TOKEN_FILE` and the existing file-backed local-access settings |
| isolated PostgreSQL gate | `L2_P1_POSTGRES_TEST_URL` (database name must contain `test`) |
| PostgreSQL identity | `DATA_PLATFORM_OPERATIONAL_IDENTITY__HOST`, `DATA_PLATFORM_OPERATIONAL_IDENTITY__PORT`, `DATA_PLATFORM_OPERATIONAL_IDENTITY__DATABASE`, `DATA_PLATFORM_OPERATIONAL_USER`, `DATA_PLATFORM_OPERATIONAL_PASSWORD_FILE` |
| broker | `DATA_PLATFORM_BROKER_URL`, or the complete managed set `DATA_PLATFORM_BROKER_HOST`, `DATA_PLATFORM_BROKER_PORT`, `DATA_PLATFORM_BROKER_DATABASE`, `DATA_PLATFORM_BROKER_USER`, `DATA_PLATFORM_BROKER_PASSWORD_FILE`, `DATA_PLATFORM_BROKER_TLS` |
| production-like artifact store | `DATA_PLATFORM_LAYER2_ARTIFACT_STORE_ENDPOINT`, `DATA_PLATFORM_LAYER2_ARTIFACT_STORE_BUCKET`, `DATA_PLATFORM_LAYER2_ARTIFACT_STORE_REGION`, `DATA_PLATFORM_LAYER2_ARTIFACT_STORE_ACCESS_KEY_ID`, `DATA_PLATFORM_LAYER2_ARTIFACT_STORE_SECRET_KEY_FILE`, `DATA_PLATFORM_LAYER2_ENCRYPTION_MASTER_KEY_FILE`, `DATA_PLATFORM_LAYER2_ENCRYPTION_KEY_VERSION` |
| Layer 2 runtime activation | `DATA_PLATFORM_ENABLE_LAYER2_RUNTIME`; production-like durable switches in `.env.example` must be enabled only with their adapters configured |
| M06 live model | `M06_REAL_MODEL_PROFILE`, `M06_REAL_MODEL_PROFILE_SHA256` |
| M07 live embedding | `M07_REAL_EMBEDDING_PROFILE`, `M07_REAL_EMBEDDING_PROFILE_SHA256` |

Use the templates in `docs/runbooks/config-examples/`. The profile files reference secret
files below their allowed secret root; they must not contain tokens. See [layer2-model-profiles.md](layer2-model-profiles.md) for exact
profile validation and real-model smoke commands.

## 3. Mode A - local fixture demonstration

This mode proves deterministic contracts, review/publication state transitions, pagination,
authorization, and recovery logic using local fixtures/adapters. It does not prove a live provider,
real embedding, PostgreSQL concurrency, broker redelivery, or external object storage.

```powershell
.venv\Scripts\python.exe scripts\check_architecture.py
.venv\Scripts\python.exe scripts\verify_contracts.py
.venv\Scripts\python.exe -m pytest -q --no-cov --import-mode=importlib `
  tests/layer2/e2e/checkpoints/test_cp_l2_04_quality_publication.py `
  tests/layer2/integration/quality_review `
  tests/layer2/integration/publication `
  tests/layer2/security/quality_review
```

Start the existing management stack only when its external database/broker configuration is known
to be a safe development environment:

```powershell
.venv\Scripts\python.exe scripts\dev_management.py
```

Open `http://127.0.0.1:5173`. The useful M06-M08 screens are `/pipeline/stages`,
`/outputs/semantics`, `/outputs/chunks`, `/quality`, `/quality/review` and `/catalog`.
The UI must display backend readiness/blockers and must not synthesize semantic, chunk, or receipt
data when a reader is unavailable.

## 4. Mode B - live source/model acceptance

1. Provision the M06 and M07 profile files and secret references.
2. Run `scripts/preflight_layer2_models.py`; continue only on exit 0.
3. Run the M06 and M07 smoke tests documented in [layer2-model-profiles.md](layer2-model-profiles.md).
4. Publish a test-only MongoDB asset or Drive PDF/DOCX/TXT through the normal source/public API.
5. Create the run through the management/public entrypoint; do not call owner internals or insert
   outputs directly.
6. Observe M01 step state and the M06/M07/M08 readers. `ACCEPTED`, intermediate `COMMITTED`, final
   `PUBLISHED`, and downstream serving/index-ready are distinct states.
7. Save only safe IDs and checksums: run, source manifest, generation, output/evidence roots,
   outcome, final manifest, and receipt root. Never save raw evidence, bearer tokens, or secrets.

## 5. Mode C - production-like durability and startup order

The current `infra/compose.yml` starts PostgreSQL, Redis, API, and worker, but does not define the
frontend or an S3-compatible object-store service. Supply an isolated encrypted object-store
profile separately before claiming the complete requested topology.

```powershell
.venv\Scripts\python.exe scripts\dev.py doctor --profile test
.venv\Scripts\python.exe scripts\dev.py up --profile test --run-id p7-isolated --api-port 18000
```

The helper starts PostgreSQL/Redis, builds API/worker, applies real migrations, then starts the API
and worker. It never removes volumes. After validation, stop only this project:

```powershell
.venv\Scripts\python.exe scripts\dev.py down --profile test --run-id p7-isolated --api-port 18000
```

Run the guarded PostgreSQL concurrency suite only against the isolated URL:

```powershell
$env:L2_P1_POSTGRES_TEST_URL = '<isolated test database URL>'
.venv\Scripts\python.exe -m pytest -q --no-cov --import-mode=importlib `
  tests/layer2/integration/quality_review/test_postgres_durable_concurrency.py
Remove-Item Env:L2_P1_POSTGRES_TEST_URL
```

Then exercise worker termination and restart at the five P7 transaction boundaries. Verify through
owner public readers, database state, and event/receipt identities: accepted decisions survive,
logical outcomes/artifacts are not duplicated, corrupt receipts fail as integrity errors, and an
unpublished/rejected/revoked generation never becomes serving-visible. Cleanup must be dry-run
first and must retain evidence pinned by an active review or manifest.

## 6. Review and publication operations

The trusted API prefix is `/api/management/v2/layer2`. Authenticate with the bearer token read by
the frontend from the configured local token file; do not print the token. Available operations are:

- `GET /session`, `GET /review-tasks`, `GET /review-tasks/{task_id}` and evidence preview;
- claim, renew, release, then `POST /review-tasks/{task_id}/decisions` with exact task/target version,
  generation, binding hash, lease ID, and a stable idempotency key;
- poll `GET /review-effects/{outcome_id}` after a 202 response;
- inspect `GET /quality-reports/{report_id}` and `GET /manifests/{manifest_id}`;
- reconcile a publication intent or revoke a manifest only with the required trusted role/scope.

A 409 means reload authoritative state. Do not auto-resubmit a changed payload under the same key.
A 202 means accepted for processing, not final publication.

## 7. Restart and recovery checks

1. Record safe state IDs/checksums before stopping the worker.
2. Stop only the isolated worker; leave PostgreSQL, broker, and object storage intact.
3. Restart the worker with the same profile digests and generation.
4. Poll public status/readers until the bounded recovery deadline.
5. Assert one accepted decision, one logical owner effect, one publication key/head, and the exact
   durable receipt set. A provider timeout after a possible charge must remain `UNCERTAIN`, not be
   rewritten as a free retry.
6. Restart API and repeat reads to prove state is durable rather than process-local.

## 8. Common error to action

| Error or observation | Required action |
| --- | --- |
| ports 8000/5173 already in use | stop the previous `dev_management.py` with Ctrl+C; identify the owning process before terminating anything |
| Docker CLI works but daemon pipe is missing | start/repair Docker Engine, rerun `doctor`; do not claim Compose execution |
| model preflight exit 3 | provide both pinned profile paths/checksums and file-backed secrets; do not enable live model mode |
| capability is `NOT_CONFIGURED` or `worker_ready=false` | configure/register the concrete owner worker; UI/API availability is not workflow availability |
| review/publication 409 | reload exact version/lease/generation and decide again; never blind retry |
| checksum/receipt mismatch | quarantine and investigate as integrity failure; never classify as transient network failure |
| coverage below 85% | add tests for the uncovered runtime branches; never lower the threshold or exclude new code |
| browser surface unavailable | report browser smoke BLOCKED and retain component/API evidence separately |

## 9. Non-destructive rollback

Disable M06/M07 model profiles and the M06-M08 worker/feature activation in configuration, then
restart API/workers. Keep database rows, outbox/inbox history, manifests, receipts, encrypted
objects, and audit records. Do not downgrade migrations, delete volumes, rewrite accepted decisions,
or make a previous published head disappear. Re-enable only after preflight and the affected
recovery gates pass with the same immutable profile/policy roots.
