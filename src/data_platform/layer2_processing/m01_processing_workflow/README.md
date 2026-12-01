# L2-M01 Processing Workflow Orchestrator

M01 turns a Layer 1 published source manifest into a durable processing run and drives every
Layer 2 step. It owns manifest intake and deduplication, immutable workflow snapshots, run and step
state machines, gates, control/replay, leases and recovery. It never reads business content and
implements no M02-M08 algorithm; its public contracts carry identities, exact references and safe
metadata only.

## Run model

* **Intake** (`ConsumeManifest`): one `EventEnvelopeV1` / `SourceManifestV1` → one run with a durable
  inbox entry (duplicates are absorbed).
* **Snapshot** (`domain/snapshots.py`): an immutable DAG per run. Per asset: `:read` (M02 for records,
  M03 for documents; route by `data_kind`) → `:normalize` (M04) → `:entities` (M05) → `:semantics`
  (M06) → `:embedding` (M07); plus the run-level `run:quality` node (M08). Each node has an
  activation mode `ALWAYS`, `CONDITIONAL`, `MANUAL` or `DISABLED`.
* **Policy** (`domain/policy.py`, `WorkflowPolicy`): enables M05-M08, `semantic_dependency_profile`
  (`M04_ONLY` / `M04_AND_M05`), `m07_input_profile` (`DOCUMENT_TEXT` / `RECORD_TEXT` /
  `SEMANTIC_TEXT`), `m07_asset_scope` (`ALL` / `DOCUMENTS_ONLY`), manual activation of M06/M07/M08 and
  `completion_mode` (`INTERMEDIATE_ONLY` / `FINAL_PUBLISH`). The development composition selects
  `thesis-m01-m08-v1` (see `bootstrap.py`).
* **Run states**: `PLANNED → RUNNING → SUCCEEDED | FAILED | CANCELLED | QUARANTINED`, with
  `PAUSE_REQUESTED`/`PAUSED` and `CANCEL_REQUESTED`.
* **Step states**: `PENDING → READY → DISPATCHED → RUNNING → SUCCEEDED`, plus `WAITING_REVIEW`,
  `REWORK_REQUIRED`, `RETRY_WAIT`, `SKIPPED`, `BLOCKED`, `FAILED`, `CANCELLED`, `QUARANTINED`.
* **Dispatch** (`DispatchReadySteps`): a step becomes ready when its predecessors succeeded; the
  command carries exact input references (at most 64 artifacts; M08 receives one `RUN_OUTPUT_SET`
  digest instead, `public/v1/run_outputs.py`). Owners report back through
  `ApplyStepStatus` / `ApplyStepStatusV2`.
* **Leases**: a dispatched command may wait in a solo queue up to the broker visibility window
  (4 h); once `RUNNING`, a 15-minute lease is renewed by heartbeats. `RecoverLeases` (scheduler)
  recovers expired leases within the attempt budget (3 per step).

## Gates and stage starts

M05 is always a manual gate. M06/M07/M08 are manual under the thesis policy.

| Command | Opens | Rule |
| --- | --- | --- |
| `StartEntityResolution` | `:entities` of a cohort | at least two distinct sources, every M04 step succeeded |
| `StartSemanticEnrichment` | `:semantics` | finished run; REPLAY on a successor snapshot (also `RERUN_M06` and refresh of M05+M06) |
| `StartChunkingEmbedding` | `:embedding` (documents) | accepted M06 results exist; REPLAY |
| `StartQualityReview` | `run:quality` | every M05-M07 step succeeded; REPLAY adds the node, or re-runs M08 only |

REPLAY reuses every recorded effect, so upstream work is never recomputed; re-running a stage
invalidates its dependants. `ConsumeM08Completion` / `ApplyM08StatusV2` apply the M08 outcome
(final completion or blockers) to the run.

## Controls

`ControlRun` (`public/v1/controls.py`): `PAUSE`, `RESUME`, `CANCEL`, `REPLAY` (same immutable
manifest, new run id, prior run kept; `L2-M01-OPERATOR-FRESH-RESTART` restarts from scratch).
`DeleteProcess` removes a whole lineage on an authorized operator request. Layer 5 exposes cancel,
retry, restart and delete (`/layer2/runs/{id}/actions/{action}`, `DELETE /layer2/runs/{id}`).

## Boundaries

Public contracts: `public/v1` (intake, steps, controls, projections, run outputs, registry) and
`public/v2` (typed references, review, snapshots, steps). Workers consume
`layer2.processing-workflow.v1` and `layer2.status.v1`. The adapters from M01 step commands to the
owners live in `layer2_processing/wiring/executors/`. Tables: `layer2_processing.m01_*` (migration `l2m01_0001`).
