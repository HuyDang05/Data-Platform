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

At the 2026-10-16 checkpoint all six thesis-core connectors are `BETA`/VIEW-only pending live
provider evidence. The source wizard therefore remains correctly locked in the default profile.

## Layer 2 operator console

`/layer2` summarizes only current replay lineages. Output totals prefer successful current
attempts, so partial artifacts from failed or cancelled historical attempts are not silently mixed
into the headline metrics. All M01-M08 modules are implemented. The overview deliberately shows
implementation, runtime configuration, worker readiness and production evidence separately;
`NOT_CONFIGURED` means the current process lacks a profile or binding, not that source code is absent.

`/layer2/runs` groups attempts by `root_run_id`. The main row is the current/latest attempt; enable
**Hiển thị lịch sử replay** and expand the row for immutable prior attempts and their partial-output
counts. A cancelled attempt followed by a replay is labelled **Đã đóng để tạo lần chạy lại** only
when the replay relation provides that evidence.

Run detail groups the pipeline by published asset. Expand an asset to see M02/M03 → M04 → M05 in
pipeline order. Counts beside **Outputs** are artifact counts, not record counts. **Tiến độ bước xử
lý** is terminal workflow-step progress and is never record/document progress. MongoDB assets do
not have a MIME type; the console displays **Không áp dụng** instead of `null`.

Asset and output tabs show safe tables first. Full IDs, provider versions, checksums and immutable
lineage are available in technical drawers with copy controls. They never include MongoDB business
documents, document bodies, credentials or secrets. Record/item counts appear only when an owning
module public contract supplies them.

M05 currently runs in conservative singleton mode with auto-link disabled. When the public M05
reader returns canonical snapshots, `/layer2/entities` is an Entity Explorer. Otherwise it is
explicitly labelled **Kết quả xử lý M05** and each row is a batch artifact, not an entity. Missing
pair decisions are shown as **Chưa có pair decision**; the UI never fabricates `UNAVAILABLE` as a
decision. M08 review and publication controls use the v2 quality backend. They remain unavailable
when the quality runtime, authorization context or publication profile is not configured.

**Dừng run** preserves the manifest and committed outputs. **Chạy lại manifest** creates a new run
ID for the same immutable manifest and preserves the prior run for audit. If source data changed,
perform discovery and publish a new manifest in Layer 1 instead of replaying the old manifest.
