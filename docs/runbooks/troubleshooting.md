# Foundation troubleshooting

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
| Management UI starts but an action is locked | Confirm catalog `runtime_status` and `allowed_actions`. MongoDB is enabled; S3, Google Drive and the remaining core connectors stay VIEW-only until their own executable evidence passes. |
| Frontend install reports `EBADENGINE` | Use Node 20.19+, 22.13+, or 24+ as pinned in the version matrix; Node 23 is not a release-sign-off runtime. |
| Browser E2E cannot reach port 4173 | Build first with `npm run build`; the E2E harness binds Vite preview explicitly to `127.0.0.1`. |

Useful commands:

```bash
uv run python scripts/dev.py doctor
uv run python scripts/dev.py migration-check
uv run python scripts/dev.py up
uv run python scripts/dev.py down
```
