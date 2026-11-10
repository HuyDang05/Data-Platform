# Local business runtime runbook

## Start and stop

Prerequisites are Python 3.12 with the repository `.venv`, Node supported by the frontend
`package.json`, and installed frontend dependencies. Docker, cloud services, PostgreSQL, Redis and
paid models are not used by this profile.

```powershell
.venv\Scripts\python.exe scripts/dev_management.py --profile local-business
```

Open `http://127.0.0.1:5173/layer2`. For review/publication pages enter the development-only token
printed by the startup command (`local-business-token`). Stop the stack with Ctrl+C in the startup
terminal. The store is `.runtime/local-business/local-business.db` and survives process restart.

## Run the journeys

With the stack running, use a second terminal:

```powershell
.venv\Scripts\python.exe scripts/run_local_business_journeys.py
```

Expected results: `automatic` and `document` finish `SUCCEEDED`; document output contains an
8-dimensional `LOCAL_DETERMINISTIC` embedding descriptor; `review` first waits, is claimed and
approved by the script, receives an `APPLIED` owner-effect receipt, then finishes `SUCCEEDED`;
`negative` finishes `FAILED` with no manifest or published head. Re-running the command uses the
same idempotency keys and returns the same runs, effects and publications.

After restart, run the command again or read an earlier `/api/management/v1/layer2/runs/{run_id}`;
SQLite restores authoritative state. The pages `/layer2/semantics`, `/layer2/chunks`,
`/layer2/reviews`, and `/layer2/publication` read backend projections. Raw vectors and raw evidence
are deliberately absent.

To reset only this synthetic profile, stop the process and remove the single
`.runtime/local-business` directory. This discards local demo evidence and cannot affect the
default runtime or production stores.

## Deferred gates

Production infrastructure/topology, live sources and models, security hardening, load/soak/chaos,
the repository-wide 85% coverage promotion, browser automation and Layer 3 serving/index readiness
remain deferred. `PUBLISHED` here proves the local business publication contract, not search/index
availability.
