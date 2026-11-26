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
| Browser E2E cannot reach the app | Run `npm run build` first; `npm run test:e2e` then starts the preview gateway (`scripts/run_management_gateway_preview.py`) and `vite preview` itself (`playwright.config.ts`), reusing anything already on ports 8000/4173. |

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
| A run stops after M04 | Expected: M05 is a manual cohort gate. Start it on "Điều phối giai đoạn" (`/pipeline/stages`) with at least two normalized sources. |
| A screen says a runtime is not configured, or new code is not visible | Restart `scripts/dev_management.py` (Ctrl+C stops the whole process tree; data is kept). Check `GET /api/management/v1/layer2/capabilities` for the reason. |
| M06 runs rules only | Gemini is not configured; run `scripts/m06_model_check.py`. Repeated 503s from a model trip the circuit breaker and M06 continues with rules. |
| M07 dense profile (B) unavailable | Run `scripts/preflight_layer2_models.py`; files must match the pinned checksums. Profile A still runs. |
| Cross-source links missing after M05 | M05 must have exactly one worker (`DATA_PLATFORM_ENTITY_RESOLUTION_WORKER_PROCESSES=1`); re-run M05 + M06 from `/pipeline/stages` (tab ②). |
| M08 file run publishes PDF results as `CROSS_SOURCE_PENDING` | Judge the MongoDB run first, then re-run M08 for the file run. |
| Launcher refuses to start (Redis budget / process count) | Lower `DATA_PLATFORM_<GROUP>_WORKER_PROCESSES` (at most 16 processes) or set `DATA_PLATFORM_BROKER_MAX_CLIENTS` to the broker plan. |
| Port 8000 or 5173 already in use | A previous runtime is still running; stop it before starting a new one. |

Useful commands:

```bash
uv run python scripts/dev.py doctor
uv run python scripts/dev.py migration-check
uv run python scripts/dev.py up
uv run python scripts/dev.py down
```
