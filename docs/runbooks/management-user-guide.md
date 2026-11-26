# Management application user guide

Updated 2026-11-26. The Control Plane (`frontend/management-web-app`, served by Vite on
`http://127.0.0.1:5173`) is the only browser surface of the platform. It talks to the management
gateway (`/api/management/v1`) and never reads a Layer 3 database or the Layer 4 API directly.
Screen-by-screen API mapping and every known deviation from the design live in
[docs/design/layer5/INTEGRATION.md](../design/layer5/INTEGRATION.md); the design specification is
[docs/design/layer5/README.md](../design/layer5/README.md).

## Ground rules

* The UI never shows credentials, raw business records, file content or vectors; identifiers,
  versions, checksums and safe error codes are shown instead.
* Connector visibility does not imply availability: a source can be created only when the backend
  returns `CREATE_SOURCE` in `allowed_actions` (MongoDB Atlas and Google Drive in the development
  profile; the others are BETA/view-only or catalog-only).
* Refreshing a page never starts provider or processing work; every write is an explicit action
  with a confirmation and, where the backend takes one, a reason.
* `NOT_CONFIGURED` means the current process lacks a profile, binding or runtime flag — not that code
  is missing. A card that cannot load shows its own state (not configured / forbidden / error with
  correlation ID) without breaking the rest of the page.
* Identity is the development header set `X-Organization-ID`, `X-Principal-ID`, `X-Roles`, edited in
  **Thiết lập** (`/settings`). There is no OIDC yet. Commands need specific roles (table in
  Settings): publish/approve → `DATA_STEWARD`/`APPROVER`, M05 review → `OPERATOR`/`REVIEWER`, M08
  review → `REVIEWER`/`DATA_STEWARD`, Layer 3 resync → `OPERATOR`.

## Starting

```powershell
.venv\Scripts\python.exe scripts/dev_management.py
```

After the API starts it warms its read caches in the background (about 2 minutes on the very first
start, about 20 seconds afterwards). Open heavy screens (Hồ sơ 360, Điều phối giai đoạn) after the
warm-up; before that the first call pays the cost once. Progress figures can lag up to ~3 s behind
the workers, source names up to 15 s.

## End-to-end flow

| # | Screen | Route | Action |
| --- | --- | --- | --- |
| 1 | Nguồn dữ liệu → Tạo nguồn | `/sources`, `/sources/new` | register MongoDB Atlas / Google Drive; the secret goes to the vault, only `credential_ref` is kept |
| 2 | Chi tiết nguồn | `/sources/:sourceId` | **Validate**, then **Discover**; follow progress in place or in Validation & Discovery (`/sources/runs`) |
| 3 | Duyệt & Publish | `/sources/approvals` | confirm or exclude `NEEDS_REVIEW` assets, approve the candidate, **Publish manifest** |
| 4 | Processing Runs / Chi tiết Run | `/pipeline/runs`, `/pipeline/runs/:runId` | Layer 2 starts automatically: M01 runs M02 (MongoDB) or M03 (Drive) and M04 for every asset, then stops before M05 |
| 5 | Điều phối giai đoạn | `/pipeline/stages` | open the manual gates in order: ① M05 (at least 2 sources with M04 complete) → ② M06 → ③ M07 (documents only) + **Xây chỉ mục** → ④ M08 (MongoDB run first, then the file run) |
| 6 | Kết quả xử lý | `/outputs/entities`, `/outputs/semantics`, `/outputs/chunks` | entities and cross-source links, semantic results, chunks and the demonstration search |
| 7 | Quality Dashboard / Báo cáo | `/quality`, `/quality/reports/:reportId` | gate (PASS / REVIEW_REQUIRED / FAIL), rule matrix, per-unit results |
| 8 | Review Workspace | `/quality/review` | decide M05 pairs and M08 items (keys J/K move, A accept, R reject, E evidence); a decision is final |
| 9 | Điều phối giai đoạn ④ | `/pipeline/stages` | re-run M08: decided items are published only in the **next manifest version** |
| 10 | Data Catalog / Manifest / Lineage | `/catalog`, `/catalog/manifests/:id`, `/catalog/lineage` | published scopes and versions, routing to Layer 3 stores, bounded lineage trace |
| 11 | Đồng bộ Layer 3 | `/catalog/storage` | store health, queue/integrity figures, resync (VERIFY_ONLY / REPAIR / REBUILD_TEST) |
| 12 | Knowledge Query | `/catalog/query` | governed query through Layer 4: status, policy decision, bound snapshot, results with evidence and citations |
| 13 | Policy Center / Audit | `/governance/policies`, `/audit` | read-only policies with version and checksum; audit events and correlation trace |

Starting a stage never recomputes upstream work (REPLAY reuses recorded effects); re-running a stage
invalidates the stages after it. If a source changed, rediscover and publish a new manifest in
Layer 1 instead of replaying an old one.

## Screens

| Group | Screens |
| --- | --- |
| Tổng quan | Command Center `/` (data-flow map, KPIs, attention list, platform health, recent activity) |
| Nguồn & Connector (L5-M02) | Nguồn dữ liệu `/sources` · Tạo nguồn `/sources/new` · Chi tiết nguồn `/sources/:id` · Connector `/sources/connectors` (detail drawer at `/sources/connectors/:key`) · Asset `/sources/assets` · Duyệt & Publish `/sources/approvals` · Validation & Discovery `/sources/runs` |
| Pipeline (L5-M03) | Tổng quan pipeline `/pipeline` · Processing Runs `/pipeline/runs` · Chi tiết Run `/pipeline/runs/:id` (step grid, DAG, assets, outputs and the M04 normalization summary) · Điều phối giai đoạn `/pipeline/stages` |
| Kết quả xử lý | Thực thể `/outputs/entities` · Hồ sơ 360 `/outputs/entities/:id`, `/outputs/documents/:assetId` · Ngữ nghĩa `/outputs/semantics` · Chunks & Tìm kiếm `/outputs/chunks` |
| Chất lượng & Review (L5-M05) | Quality Dashboard `/quality` · Báo cáo `/quality/reports/:id` · Review Workspace `/quality/review` |
| Catalog & Truy xuất (L5-M04) | Data Catalog `/catalog` · Manifest `/catalog/manifests/:id` · Lineage `/catalog/lineage` · Đồng bộ Layer 3 `/catalog/storage` · Knowledge Query `/catalog/query` |
| Giám sát | Sức khỏe hệ thống `/monitoring/health` · Cảnh báo & Lỗi `/monitoring/alerts` |
| Quản trị | Policy Center `/governance/policies` (L5-M06) · Audit & Activity `/audit` (L5-M07) · Thiết lập `/settings` |

Old addresses (`/dashboard`, `/connectors`, `/assets`, `/operations/runs`, `/approvals`,
`/layer2/*`) redirect to the screens above. `/pipeline/normalization` and `/pipeline/m04-outputs`
(the former M04 JSON editor and per-record output page) were retired: M04 policies are read-only in
Policy Center (`/governance/policies?policy=m04`) and the normalization summary is in Chi tiết Run.

## Known limits shown honestly in the UI

* Layer 3 lag figures (publish → receipt / current) are not computed by Layer 3 and show "—".
* Lineage is PARTIAL while Layer 1 source references are unresolved; the trace has no Layer 1
  manifest or Layer 2 run nodes.
* Audit covers Layer 1, Layer 2 review decisions and an in-process Layer 4 ring (500 events, lost on
  restart); Layer 3 publishes no audit and Layer 2 decisions carry no correlation ID.
* There is no API for the workflow-policy catalogue, worker heartbeats / Celery queue depth, or a
  stored alert feed: Alerts and the notification centre are aggregated in the browser by polling.
* Browser-only conveniences (theme, density, polling cadence, Knowledge Query history, today's
  review counter, hidden alerts) are stored in this browser and never sent to the gateway.
