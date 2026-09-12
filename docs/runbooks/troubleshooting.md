# Local development troubleshooting

Use the first structured error code as the diagnosis key. Recovery must preserve the exact
Compose project and its volumes unless the owner explicitly approves destructive reset.

| Symptom / code | Diagnose | Data-preserving recovery |
| --- | --- | --- |
| `PORT_OCCUPIED` | Doctor reports the selected host port; it does not terminate its owner. | Re-run doctor/bootstrap with an unused `--api-port`, or explicitly stop the known owning process yourself. Keep the manifest's port consistent on later commands. |
| `TOOL_MISSING`, `VERSION_MISMATCH`, invalid or missing config | Compare the named field/tool with `docs/version-matrix.md`. A precondition failure occurs before Compose mutation. | Install the pinned tool, restore the reviewed config, or rerun explicit bootstrap to regenerate missing local secret files. Never insert a hard-coded secret fallback. |
| Operational database unavailable | Health is `unhealthy`; inspect bounded API and database logs. | Start `operational-db`, wait for its Compose healthcheck, check migration status, then recheck health. Do not drop the volume. |
| Broker unavailable | Health is `degraded`; a submit can remain durable with unconfirmed dispatch. | Start the `broker` role, recheck health, then retry the same idempotency key. Do not create a replacement logical run. |
| `MIGRATION_REVISION_MISMATCH` / incompatible revision | Compare sanitized `current_revision` and `expected_revision` from migration status. | Preserve the volume and checkout. Move to a release that supports the current head or apply a reviewed forward migration. Never stamp, downgrade, auto-reset, or delete data. |
| Worker stopped or crashed | Health may remain healthy because worker execution is outside its declared scope. Inspect the durable smoke state and worker logs. | Start/restart only `worker`; poll the existing task. Bounded retry or timeout owns the terminal result. Never manually mark success. |
| Existing old volume | Bootstrap detects the manifest/resources and migration head instead of silently recreating them. | Back up/preserve it, run only supported forward migration, or stop with an actionable mismatch. |
| Missing local secret file | Bootstrap/config validation names the missing path without printing a value. | Run explicit bootstrap for the same profile/project to create a missing runtime file. Do not copy credentials into `.env`, source, logs, or shell history. |

Useful commands are listed in the [local development runbook](local-development.md). Prefer
role-scoped logs first. If recovery still fails, capture the error code, source revision,
profile, Compose project, timestamps, and sanitized artifact path—not environment dumps.
