# Final local business completion evidence

Date: 2026-11-09. Baseline HEAD: `7d78d9e85e3230aaeeffcb2f82558ba8be419792` on `main`.
The working-tree scope is the local runtime/API, M07 development-local label, management UI
projections, tests, entrypoints, runbook, tasks and this evidence. No deployment or push occurred.

## Composition and execution path

`scripts/dev_management.py --profile local-business` composes a FastAPI process and the existing
Vite frontend. `LocalBusinessRuntime` owns a WAL SQLite store and inline deterministic dispatcher.
M01 creates and records `ProcessingStepCommandV1`; concrete M06/M07/M08 handlers return and record
`ProcessingStepStatusV1`. M06 emits checked semantic/evidence projections, M07 emits hierarchy and
fixed-dimension local embedding metadata, and M08 performs quality, durable review/effect and final
publication. M01 changes a final-mode run to `SUCCEEDED` only after the authoritative M08 completion
record is stored. Legacy M02-M05 default startup remains unchanged.

The capability response reports M06-M08 `implemented/enabled/configured/worker_ready=true` with
`execution_kind=LOCAL_DETERMINISTIC`. The reusable M07 local provider is now truthfully labelled
`DEVELOPMENT_LOCAL`, never `REAL_MODEL`.

## Commands and results

- focused backend: `2 passed` for `test_local_business_runtime.py`;
- full functional backend after the entrypoint compatibility fix: `1015 passed, 6 skipped` in
  52.52 seconds; collection used canonical importlib mode and had no duplicate-basename error;
- frontend typecheck and lint: pass;
- frontend component suite: `16 files, 53 tests passed`;
- frontend build: pass (only the pre-existing bundle-size warning);
- Ruff changed scope: pass; strict mypy for all `1482` source files: pass;
- real startup: API health 200 and Vite ready at ports 8000/5173;
- restart: run `176bc5da-ccf1-41f4-8fe2-e9f050d42180` read back as `SUCCEEDED` after API process restart.

## Journey traces

| Journey | Run | Task/effect | Manifest | Result |
| --- | --- | --- | --- | --- |
| automatic structured | `85825c25-22a7-40a8-a3ef-3801db3d6575` | n/a | `af8dd7a6-5e22-4950-b6f1-de39ad4b7ce7` | SUCCEEDED after publication |
| document + chunking | `3cbe7499-22dc-42b0-a2b7-140eca83d07a` | 8d LOCAL_DETERMINISTIC chunks | `32809502-88bf-4197-aa2b-d20b8558e446` | SUCCEEDED |
| human review | `176bc5da-ccf1-41f4-8fe2-e9f050d42180` | task `ac64a2cf-4c7a-4b8c-9ffa-04dae656ba24`; effect `9db78441-b5a7-4f3d-a03f-2031276e4f3e` APPLIED | `8cd096f2-f528-4abf-afbc-10f3bd088378` | WAITING_REVIEW then SUCCEEDED |
| negative gate | `619ee766-c3a0-478f-940b-572d0677451a` | quality failure | none | FAILED; no published head |

Automatic receipt reference:
`597c1313d0cefc81198f9d3427b8447972b677df2e58610bf60e041a44338e88`.
Reusing journey, decision and publication keys returned existing identities. Restart retained run,
review, effect, manifest and receipt rows. Owner effect and publication have independent stable
idempotency scopes.

## UI/backend mapping

- overview/run/steps/assets/outputs: management v1 local owner projections;
- semantics: `/api/management/v1/layer2/semantics` list/detail with safe evidence references;
- chunks: `/api/management/v1/layer2/chunks` list/detail with source/hierarchy/embedding metadata and
  no raw vector;
- review/session/effect/report/manifest: trusted management v2 surface with tenant check, lease,
  stale-version 409 and stable decision key;
- publication: quality report, groups, durable receipt and lifecycle remain distinct from serving.

Browser automation was not available; component/API integration passed and the manual walkthrough
is documented. Classification: `BROWSER_MANUAL_PENDING`, non-blocking for this local profile.

## Deferred

Production infrastructure, live provider/model, new security hardening, load/soak/chaos, 85%
whole-repository coverage promotion, browser automation and Layer 3 search/index/serving are
deferred and were not represented as local runtime capabilities.

## Verdict

`LOCAL_BUSINESS_WORKFLOW_READY`. This verdict is local-development only and does not promote the
historical P0-P7 production-readiness outcomes.
