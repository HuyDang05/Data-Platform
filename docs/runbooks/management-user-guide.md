# Management application user guide

Updated 2026-12-03. The Control Plane (`src/frontend/management-web-app`, served by Vite on
`http://127.0.0.1:5173`) is the only browser surface of the platform. It talks to the management
gateway (`/api/management/v1`) and never reads a Layer 3 database or the Layer 4 API directly.
Every route the console calls is listed in `src/frontend/management-web-app/src/shared/api/routes.ts`.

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
* Identity: with the launcher (`accounts` mode) every user **signs in** at `/login` with an internal
  account; there is no self-registration and no OIDC. The account owns principal, role and
  organization. What a role may open and run is the administrator's choice (next section). Without
  `accounts` mode the console falls back to the development header set (`X-Organization-ID`,
  `X-Principal-ID`, `X-Roles`, edited in **Settings**).

## Sign-in and role permissions

* Accounts (one per role: `admin`, `operator`, `steward`, `approver`, `reviewer`, `auditor`) are
  provisioned once with `src/scripts/seed_management_accounts.py --apply`, which prints the passwords
  once. Five failed sign-ins lock the account for 60 seconds; sessions last 8 hours.
* **Access Control** (`/administration/access-control`, administrator only) holds a matrix of
  features × roles: every sidebar screen (`screen.*`) and every command (`action.*`). Platform Admin
  always holds everything. Defaults reproduce the gateway's former role checks (e.g. publish/approve
  → Approver/Data Steward, stage start and run control → Operator, M08 review → Reviewer/Data
  Steward, Audit Log → Auditor).
* After **Save**, the gateway applies the change on the next request: a command not granted is
  refused with `403 FEATURE_LOCKED`, a granted one runs even if the handler's former role check
  would not have allowed it. The console re-reads the profile every 15 s (and at once after a
  `FEATURE_LOCKED`): locked sidebar items show a padlock and cannot be opened, a locked screen opened
  by URL shows "… is locked", locked buttons are disabled.
* The **Accounts** tab changes a role, enables/disables an account and resets a password (all
  sessions of that account end). The administrator cannot demote or disable themself, and one
  enabled administrator always remains. Settings shows each user their own permissions.
* Reads shared by several screens stay readable when one of those screens is locked; the gateway
  additionally guards the screen-specific endpoints of Audit Log, Policies and Lineage.

## Starting

```powershell
.venv\Scripts\python.exe src/scripts/dev_management.py
```

The console opens on the sign-in page. After the API starts it warms its read caches in the background (about 2 minutes on the very first
start, about 20 seconds afterwards). Open heavy screens (360° Profile, Stage Orchestration) after the
warm-up; before that the first call pays the cost once. Progress figures can lag up to ~3 s behind
the workers, source names up to 15 s.

## End-to-end flow

| # | Screen | Route | Action |
| --- | --- | --- | --- |
| 1 | Sources → Create source | `/sources`, `/sources/new` | register MongoDB Atlas / Google Drive; the secret goes to the vault, only `credential_ref` is kept |
| 2 | Source details | `/sources/:sourceId` | **Validate**, then **Discover**; follow progress in place or in Validation & Discovery (`/sources/runs`) |
| 3 | Approvals & Publishing | `/sources/approvals` | confirm or exclude `NEEDS_REVIEW` assets, approve the candidate, **Publish manifest** |
| 4 | Processing Runs / Processing run details | `/pipeline/runs`, `/pipeline/runs/:runId` | Layer 2 starts automatically: M01 runs M02 (MongoDB) or M03 (Drive) and M04 for every asset, then stops before M05 |
| 5 | Stage Orchestration | `/pipeline/stages` | open the manual gates in order: ① M05 (at least 2 sources with M04 complete) → ② M06 → ③ M07 (documents only) + **Build index** → ④ M08 (MongoDB run first, then the file run) |
| 6 | Outputs | `/outputs/entities`, `/outputs/semantics`, `/outputs/chunks` | entities and cross-source links, semantic results, chunks and the demonstration search |
| 7 | Quality Dashboard / Báo cáo | `/quality`, `/quality/reports/:reportId` | gate (PASS / REVIEW_REQUIRED / FAIL), rule matrix, per-unit results |
| 8 | Review Workspace | `/quality/review` | decide M05 pairs and M08 items (keys J/K move, A accept, R reject, E evidence); a decision is final |
| 9 | Stage Orchestration ④ | `/pipeline/stages` | re-run M08: decided items are published only in the **next manifest version** |
| 10 | Data Catalog / Manifest / Lineage | `/catalog`, `/catalog/manifests/:id`, `/catalog/lineage` | published scopes and versions, routing to Layer 3 stores, bounded lineage trace |
| 11 | Knowledge Store Sync | `/catalog/storage` | store health, queue/integrity figures, resync (VERIFY_ONLY / REPAIR / REBUILD_TEST) |
| 12 | Knowledge Query | `/catalog/query` | governed query through Layer 4: status, policy decision, bound snapshot, results with evidence and citations |
| 13 | Policy Center / Audit | `/governance/policies`, `/audit` | read-only policies with version and checksum; audit events and correlation trace |
| 14 | Access Control *(administrator)* | `/administration/access-control` | grant or lock screens and commands per role; manage accounts |

Starting a stage never recomputes upstream work (REPLAY reuses recorded effects); re-running a stage
invalidates the stages after it. If a source changed, rediscover and publish a new manifest in
Layer 1 instead of replaying an old one.

## Screens

| Group | Screens |
| --- | --- |
| Overview | Overview `/` (data-flow map, KPIs, attention list, platform health, recent activity) |
| Sources (L5-M02) | Sources `/sources` · Create source `/sources/new` · Source details `/sources/:id` · Connectors `/sources/connectors` (detail drawer at `/sources/connectors/:key`) · Asset Explorer `/sources/assets` · Approvals & Publishing `/sources/approvals` · Validation & Discovery `/sources/runs` |
| Processing (L5-M03) | Processing Overview `/pipeline` · Processing Runs `/pipeline/runs` · Processing run details `/pipeline/runs/:id` (step grid, DAG, assets, outputs and the M04 normalization summary) · Stage Orchestration `/pipeline/stages` |
| Outputs | Entities `/outputs/entities` · 360° Profile `/outputs/entities/:id`, `/outputs/documents/:assetId` · Semantics `/outputs/semantics` · Chunks & Search `/outputs/chunks` |
| Quality (L5-M05) | Quality Dashboard `/quality` · Report `/quality/reports/:id` · Review Workspace `/quality/review` |
| Catalog & Query (L5-M04) | Data Catalog `/catalog` · Manifest `/catalog/manifests/:id` · Lineage `/catalog/lineage` · Knowledge Store Sync `/catalog/storage` · Knowledge Query `/catalog/query` |
| Monitoring | System Health `/monitoring/health` · Alerts & Errors `/monitoring/alerts` |
| Administration | Policies `/governance/policies` (L5-M06) · Audit Log `/audit` (L5-M07) · Access Control `/administration/access-control` (administrator only) · Settings `/settings` |
| Outside the shell | Sign-in `/login` |

Old addresses (`/dashboard`, `/connectors`, `/assets`, `/operations/runs`, `/approvals`,
`/layer2/*`) redirect to the screens above. `/pipeline/normalization` and `/pipeline/m04-outputs`
(the former M04 JSON editor and per-record output page) were retired: M04 policies are read-only in
Policies (`/governance/policies?policy=m04`) and the normalization summary is in Processing run details.

## Known limits shown honestly in the UI

* Layer 3 lag figures (publish → receipt / current) are not computed by Layer 3 and show "—".
* Lineage is PARTIAL until the periodic `layer3.m04.resolve-sources.v1` task (every 5 minutes) has
  resolved the Layer 1 source references; the trace has no Layer 1 manifest or Layer 2 run nodes, and
  document evidence carries no page locator.
* Audit covers Layer 1, Layer 2 review decisions and Layer 4 queries (a 500-event ring reloaded after
  a restart from the append-only journal `.runtime/audit/layer4-knowledge-access.jsonl`); Layer 3
  publishes no audit, Layer 2 decisions carry no correlation ID, and Access Control changes are
  recorded only as "last changed by" on the access-control file.
* There is no API for the workflow-policy catalogue, worker heartbeats / Celery queue depth, or a
  stored alert feed: Alerts and the notification centre are aggregated in the browser by polling.
* Browser-only conveniences (theme, density, polling cadence, Knowledge Query history, today's
  review counter, hidden alerts) are stored in this browser and never sent to the gateway.
