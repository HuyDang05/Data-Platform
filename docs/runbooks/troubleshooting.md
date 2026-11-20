# Troubleshooting

Recovery must preserve the exact Compose project and its volumes unless the owner explicitly
authorizes destructive action.

| Symptom | Safe diagnosis and recovery |
| --- | --- |
| Doctor reports a missing tool/version | Install the pinned version from the version matrix; rerun doctor. |
| Docker daemon unavailable | Static gates can run. Start Docker before image, migration, health and smoke gates. |
| Operational database unavailable | Start only `operational-db`, inspect sanitized logs, then rerun migration status. |
| Broker unavailable | Start only `redis`; retry the same idempotency key after health recovers. |
| Migration incompatible | Preserve data and checkout/apply a reviewed forward-compatible release. Never stamp or downgrade automatically. |
| Worker unavailable | Restart only `worker`; never mark a run successful manually. |
| Missing secret file | Run `scripts/dev.py up` for the same scoped project. Never place values in `.env`. |
| Management UI starts but an action is locked | Confirm catalog `runtime_status` and `allowed_actions`. MongoDB Atlas is executable; Google Drive is executable in development/test (explicit activation elsewhere); the remaining connectors are BETA/view-only or catalog-only. |
| Frontend install reports `EBADENGINE` | Use Node 20.19+, 22.13+, or 24+ as pinned in the version matrix; Node 23 is not a release-sign-off runtime. |
| Browser E2E cannot reach port 4173 | Build first with `npm run build`; the E2E harness binds Vite preview explicitly to `127.0.0.1`. |

## Layer 2 (development runtime)

| Symptom | Safe diagnosis and recovery |
| --- | --- |
| A run stops after M04 | Expected: M05 is a manual cohort gate. Start it from "Layer 2 / Entity Resolution" with at least two normalized sources. |
| A Kết quả M06/M07/M08 page says the runtime is not configured, or new code is not visible | Restart `scripts/dev_management.py` (Ctrl+C stops the whole process tree; data is kept). Check `GET /api/management/v1/layer2/capabilities` for the reason. |
| M06 runs rules only | Gemini is not configured; run `scripts/m06_model_check.py`. Repeated 503s from a model trip the circuit breaker and M06 continues with rules. |
| M07 dense profile (B) unavailable | Run `scripts/preflight_layer2_models.py`; files must match the pinned checksums. Profile A still runs. |
| Cross-source links missing after M05 | M05 must have exactly one worker (`DATA_PLATFORM_ENTITY_RESOLUTION_WORKER_PROCESSES=1`); re-run M05 + M06 from the M06 page. |
| M08 file run publishes PDF results as `CROSS_SOURCE_PENDING` | Judge the MongoDB run first, then re-run M08 for the file run. |
| Launcher refuses to start (Redis budget / process count) | Lower `DATA_PLATFORM_<GROUP>_WORKER_PROCESSES` (at most 9 processes) or set `DATA_PLATFORM_BROKER_MAX_CLIENTS` to the broker plan. |
| Port 8000 or 5173 already in use | A previous runtime is still running; stop it before starting a new one. |

Useful commands:

```bash
uv run python scripts/dev.py doctor
uv run python scripts/dev.py migration-check
uv run python scripts/dev.py up
uv run python scripts/dev.py down
```
