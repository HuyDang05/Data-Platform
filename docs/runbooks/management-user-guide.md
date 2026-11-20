# Management application user guide

The React application exposes the Layer 1 management surfaces and a distinct Layer 2 operator
console. Settings remains unavailable. Layer 1 validation/discovery runs stay under
`/operations/runs`; Layer 2 processing attempts stay under `/layer2/runs` and must not be treated
as the same workflow.

Connector visibility does not imply availability. A source can be created only when the backend
returns `CREATE_SOURCE` in `allowed_actions`. Validation, discovery, review and publication are
explicit actions; refreshing a page never starts provider work.

`NEEDS_REVIEW` assets must be confirmed or marked `OUT_OF_SCOPE` with an actor, reason and audit
event. Only approved candidates containing eligible assets can be published. A successful publish
shows a receipt, manifest version and Layer 2 handoff state. Raw credentials, records and file
content are never displayed.

MongoDB Atlas and Google Drive are executable in the development profile (Google Drive stays
disabled by default outside development/test); the other connectors are BETA/view-only or
catalog-only and do not offer `CREATE_SOURCE`.

## Layer 2 operator console

Updated 2026-11-20. Layer 2 starts automatically when Layer 1 publishes a source manifest: M01
creates a run and executes M02 (MongoDB) or M03 (Google Drive) and M04 for every asset. Every later
stage is opened explicitly, in this order:

| Step | Page | Action | Condition |
| --- | --- | --- | --- |
| 1 | **Layer 2 / Entity Resolution** (`/layer2/entity-resolution`) | select at least two normalized sources → **Bắt đầu Entity Resolution** | every M04 step of each run succeeded |
| 2 | **Kết quả M06** (`/layer2/m06`) | start M06; or re-run M06, or re-run M05 + M06 | the runs' M05 steps succeeded |
| 3 | **Kết quả M07** (`/layer2/m07`) | start M07 (documents only), then **build the index** | accepted M06 results exist |
| 4 | **Kết quả M08** (`/layer2/m08`) | start the quality review; judge the MongoDB run first, then the file run | every M05-M07 step of the run succeeded |

Starting a stage never recomputes upstream work (REPLAY reuses recorded effects); re-running a stage
invalidates the stages after it.

### Pages

* **Tổng quan** (`/layer2`) — current replay lineages, output totals of successful attempts, and the
  implementation / runtime / worker / production status of each module shown separately.
  `NOT_CONFIGURED` means the current process lacks a profile or binding, not that code is missing.
* **Processing Runs** (`/layer2/runs`) — attempts grouped by `root_run_id`; enable **Hiển thị lịch
  sử replay** to see prior attempts. Run detail groups steps by asset in pipeline order; counts are
  artifact counts, step progress is workflow-step progress. Actions: cancel, retry (replay reusing
  committed outputs), restart from scratch, delete the process lineage. If the source changed,
  rediscover and publish a new manifest in Layer 1 instead of replaying the old one.
* **Normalization** (`/layer2/normalization`) and **Output M04** (`/layer2/m04-outputs`) — M04
  policies, assignments, observations, duplicate groups, and normalized records/elements with their
  field states.
* **Entity Resolution** (`/layer2/entity-resolution`) — start M05 for a cohort, progress, policies,
  gold fixtures, evaluations and promotions. Score-based auto-link stays disabled until a segment is
  promoted; only deterministic identifier matches link automatically.
* **Kết quả M05** (`/layer2/entities`) — entity explorer: canonical customers, orders, tickets and
  document mentions, their members, relation graph and the pairs waiting for review. Approve or
  reject an M05 pair here; a re-run honours the decision.
* **Kết quả M06** (`/layer2/m06`) — readiness and progress, results by kind and disposition
  (accepted, review required, rejected), and **Hồ sơ đã làm giàu** (enriched profile of a customer,
  order, ticket or document). A banner shows whether Gemini assist is configured or M06 runs rules
  only.
* **Kết quả M07** (`/layer2/m07`) — progress, chunk sets per document (chunks, excluded lines,
  citations, M06 header), profile A (lexical) / B (dense `bge-m3`) status and a demonstration search.
* **Kết quả M08** (`/layer2/m08`) — runs ready for review with a live progress bar while M08 runs;
  quality reports per run (gate, score, rule results per document or record collection, results by
  RULE/MODEL provenance); the published manifest (references and omissions); and the review queue.
  Each review row is **one M06 result** (e.g. "Chủ đề: Đối soát tiền thu hộ (COD)") with "Rút ra từ:
  <file>"; **Xem bằng chứng** opens the full value, the model quote, keyword matches, the evidence
  lines from M04 and the reason for review. **Chấp nhận / Bác bỏ kết quả này** needs a reason and
  affects only that result, never the file or other results. Re-run M08 to publish decided items in
  the next manifest version.
* **Platform Health** (`/layer2/platform-health`) — readiness of runtimes, workers and storage.
* **Semantics**, **Chunks & Embeddings**, **Review Queue**, **Publication** — earlier generic views
  over the v2 quality backend (`api_v2`). The thesis workflow uses the "Kết quả M05-M08" pages above.

Raw credentials, MongoDB business documents beyond the displayed normalized values, vectors and
secrets are never sent to the browser.
