# Troubleshooting

Recovery must preserve operational data unless the owner explicitly authorizes a reset
(`src/scripts/reset_operational_data.py`, see [fresh-run.md](fresh-run.md)).

| Symptom | Safe diagnosis and recovery |
| --- | --- |
| Doctor reports a missing tool/version | Install the pinned version from the version matrix; rerun doctor. |
| Operational database unavailable | Check the PostgreSQL host/port in `.env` and the password file; rerun `uv run python -m data_platform.bootstrap migration-status`. |
| Broker unavailable | Check the Redis settings in `.env`; workers retry a refused broker connection on their own. |
| Migration incompatible | Preserve data and apply the forward migrations (`bootstrap migrate`, `bootstrap migrate-layer3`). Never stamp or downgrade automatically. |
| Worker unavailable | The launcher restarts a crashed worker; read `.runtime/logs/<process>.log`. Never mark a run successful manually. |
| Missing secret file | Create the file named by the `*_FILE` setting under `DATA_PLATFORM_SECRET_ROOT` (README section 5.4). Never place values in `.env`. |
| Management UI starts but an action is locked | Confirm catalog `runtime_status` and `allowed_actions`. MongoDB Atlas is executable; Google Drive is executable in development/test (explicit activation elsewhere); the remaining connectors are BETA/view-only or catalog-only. |
| Frontend install reports `EBADENGINE` | Use Node 20.19+, 22.13+, or 24+ as pinned in the version matrix; Node 23 is not supported. |

## Control Plane and Layer 3/4 (development runtime)

| Symptom | Safe diagnosis and recovery |
| --- | --- |
| Screens are slow just after the API starts | The read caches are warming in the background (about 2 minutes the first time, about 20 seconds later). |
| A source detail shows no handoff, the API answers 409 `M03-REFERENCE-UNAVAILABLE` | The published read reference expired; publish a new manifest or publication event to renew it. |
| Lineage is always PARTIAL, Layer 3 lag shows "—" | Expected today: Layer 1 source references are unresolved and Layer 3 computes no lag. |
| `L4_RUNTIME_DISABLED` on Knowledge Query | `DATA_PLATFORM_ENABLE_LAYER4_UNIFIED_ACCESS_RUNTIME` is off, or the L3-M04 catalog / L3-M01 store is not composed. |

## Layer 2 (development runtime)

| Symptom | Safe diagnosis and recovery |
| --- | --- |
| A run stops after M04 | Expected: M05 is a manual cohort gate. Start it on "Stage Orchestration" (`/pipeline/stages`) with at least two normalized sources. |
| A screen says a runtime is not configured, or new code is not visible | Restart `src/scripts/dev_management.py` (Ctrl+C stops the whole process tree; data is kept). Check `GET /api/management/v1/layer2/capabilities` for the reason. |
| M06 runs rules only | Gemini is not configured; run `src/scripts/m06_model_check.py`. Repeated 503s from a model trip the circuit breaker and M06 continues with rules. |
| M07 dense profile (B) unavailable | The `bge-m3` files under `.runtime/models/BAAI--bge-m3/<revision>/` are missing or do not match the pinned checksums (README §5.5). Profile A still runs. |
| Cross-source links missing after M05 | M05 must have exactly one worker (`DATA_PLATFORM_ENTITY_RESOLUTION_WORKER_PROCESSES=1`); re-run M05 + M06 from `/pipeline/stages` (tab ②). |
| M08 file run publishes PDF results as `CROSS_SOURCE_PENDING` | Judge the MongoDB run first, then re-run M08 for the file run. |
| Launcher refuses to start (Redis budget / process count) | Lower `DATA_PLATFORM_<GROUP>_WORKER_PROCESSES` (at most 16 processes) or set `DATA_PLATFORM_BROKER_MAX_CLIENTS` to the broker plan. |
| Port 8000 or 5173 already in use | A previous runtime is still running; stop it before starting a new one. |
| Launcher: `management API did not become ready` | The API did not answer `/api/management/v1/auth/config` within about a minute; read `.runtime/logs/api.log` (an answer such as 401 counts as ready). |
| Sign-in: `ACCOUNTS_NOT_PROVISIONED` | Run `src/scripts/seed_management_accounts.py --apply`, then restart the launcher. |
| Sign-in fails / `ACCOUNT_TEMPORARILY_LOCKED` | Wrong password; five failures lock the account for 60 s. The administrator resets passwords in Access Control. |
| A menu item has a padlock, a button is disabled or the API answers `FEATURE_LOCKED` | The administrator has not granted that screen or command to your role (Access Control). |

Useful commands:

```bash
uv run python src/scripts/dev.py doctor
uv run python src/scripts/dev.py migration-check
uv run python -m data_platform.bootstrap migration-status
```
