# Fresh end-to-end run (reset and redo)

Updated 2026-12-03. Use this to wipe every run of the development system and redo the whole flow
(Layer 1 → Layer 4) from empty stores, e.g. before recording the thesis demo. Source data in MongoDB
Atlas and Google Drive is never touched.

## 1. What the reset clears and keeps

`src/scripts/reset_operational_data.py` (dry run by default):

| Cleared | Kept |
| --- | --- |
| PostgreSQL schemas `platform_core`, `layer1_integration`, `layer2_processing`, `layer3_catalog`, `layer3_curated`, `layer3_vector` (every table) | Alembic version tables (schemas stay at head, no migration re-runs) |
| Neo4j graph of L3-M03 (all nodes, batched) | Graph migration ledger `L3M03Migration`, constraints and indexes |
| Redis (Celery queues and results) | `.runtime/models` (pinned `bge-m3`, ~2 GB), `.runtime/uv-cache` and `.runtime/management` (console accounts, role permissions, session key) |
| `.runtime/*` (Layer 2 content store, M03 public artifacts, L5 derived cache, logs, handoff) | `.secrets/` (keys, passwords, vault key) |
| Source credentials under `<credential_store_root>/source-credentials` | `config/` files, `.env` |

Options:

* `--keep-model-cache` — keep `layer2_processing.m06_invocations`, the Gemini answers keyed by a
  digest of the document lines. Recommended: M06 then needs no Gemini quota for unchanged documents
  and gives the same answers as before. Without it a run calls Gemini again for every document that
  rules cannot settle (5 requests/minute, 200/day by default; when the budget runs out M06 silently
  falls back to rule-only results for the rest).
* `--keep-sources` — keep the Layer 1 source registry. **Not recommended**: config versions point to
  validation/discovery runs that the reset deletes. Recreate the two sources instead.
* `--skip-graph`, `--skip-local-files` — partial resets; they leave old data behind.

The script refuses `--apply` while other processes are connected to Redis (a running worker would
write into the tables right after the truncate).

## 2. Reset

1. Stop `src/scripts/dev_management.py` (Ctrl+C) and wait until it has stopped every child.
2. Dry run and read the counts:
   `uv run python src/scripts/reset_operational_data.py --keep-model-cache`
   (`other_redis_clients` must be `0`).
3. Apply:
   `uv run python src/scripts/reset_operational_data.py --keep-model-cache --apply --confirm DELETE_OLD_RUNTIME_DATA`
   It must end with `verification=CLEAN`.
4. Start again: `uv run python src/scripts/dev_management.py`. Wait for "Management runtime ready" and
   for the first cache warm-up; `/monitoring/health` must show Migration `compatible`.
   The console opens on the sign-in page; the accounts survive the reset (sign in as `admin`, or
   with the account of the role that owns each step).
   The API needs about 30 s to compose Layers 1–4 before "Waiting for API" ends. The launcher
   turns off Windows QuickEdit for its window and never lets the console block a child, so a
   mouse click in the window can no longer freeze the runtime (complete output is always in
   `.runtime/logs/<process>.log`).

## 3. Redo the flow (Control Plane)

Order matters; screen names are those of the sidebar.

1. **Sources → Create source**: MongoDB Atlas (thesis database) and Google Drive (the PDF
   folder). Validate, discover, review the candidate (**Approvals & Publishing**) and publish manifest v1.
   M02/M03 and M04 start automatically.
   Only M02/M03 read the source through the Layer 1 read reference, which expires 24 h after it is
   issued; they start right after publication, so this is not a constraint in practice. M04-M08
   read Layer 2 outputs only and can be opened any day later. If an M02/M03 retry is needed after
   24 h, use **Send to processing** on the source details page: it issues a fresh reference.
2. **Stage Orchestration**: when both runs have finished M04, start **Entity Resolution (M05)** on
   both sources together (cross-source linking needs one cohort). Then M06, then M07, then M08
   (judge the MongoDB run first, then the file run).
3. **Data Catalog**: wait until both scopes show `Synced` (L3 syncs by itself through the
   `layer3_control` / `layer3` workers).
4. **Update the Layer 4 access policy** — required. The policy grants explicit scope keys and the
   new runs have new ones (`run-lineage:<new root run id>`), so every Knowledge Query is denied until
   this is done:
   * `uv run python src/scripts/sync_layer4_policy_scopes.py` shows the scopes Layer 3 serves now;
     add `--apply` to write them into `src/config/layer4/access-policy.json` (it raises `revision`;
     an organization with no served scope keeps its grant). Manual alternative: copy the two
     `run-lineage:…` keys from Data Catalog into `grants.scopes` and raise `revision`;
   * restart `src/scripts/dev_management.py` (the file is read once at start).
5. **Knowledge Query**: purpose `CUSTOMER_SUPPORT`, mode `STRUCTURED`, kind `CUSTOMER`, a customer
   code, both scopes; then `GRAPH` and a `HYBRID` text question on the file scope.

Optional (never exercised on the real system so far): approve review items in **Review Workspace**,
re-run M08, check that manifest v2 is published, synced by Layer 3 and answered by Layer 4. The scope
keys stay the same (same lineage root), so the policy needs no new edit.

## 4. Checks after the run

* Health: all `up`, migration `compatible`; Layer 3 store `3/3 UP`; Layer 4 `5/5`.
* Quality Dashboard: both runs evaluated; MongoDB `PASS`, files `REVIEW_REQUIRED` with the M06 items
  that need a person.
* Knowledge Query returns `PARTIAL`/`ANSWERED`, not `L4_ACCESS_DENIED`.
* Audit shows the new commands only.

If a screen loses its styling while the Vite dev server runs (it once served a truncated CSS file),
save that CSS file again or restart `dev_management.py`.
