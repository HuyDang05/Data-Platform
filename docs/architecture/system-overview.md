# System overview (current state)

Updated: 2026-12-03. This page describes what the code does today; when it disagrees with the code,
the code wins. "Implemented" below means code that runs in the development composition; it does not
mean a formal acceptance was passed (see section 8). Versioned public contracts (JSON Schema,
OpenAPI, examples) live under `specs/<module>/contracts/`, next to the module's as-built documents.

## 1. Layers and owners

| Layer | Package | Responsibility | State |
| --- | --- | --- | --- |
| Foundation / shared | `foundation`, `shared` | configuration, health, migrations, audit, value types | executable |
| Layer 1 — Integration & Connector | `layer1_integration` | source registry, connector adapters, validation and metadata discovery, candidate review, source manifest publication | implemented, capability-gated; MongoDB Atlas and Google Drive executable |
| Layer 2 — Processing | `layer2_processing` | M01-M08: orchestration, ingestion, extraction, normalization, entity resolution, semantic enrichment, chunking/embedding, quality gate and publication manifest | implemented; development runtime runs M01-M08 end to end |
| Layer 3 — Storage | `layer3_storage` | four stores of the outputs published by M08: L3-M01 Curated, L3-M02 Vector, L3-M03 Knowledge Graph, L3-M04 Metadata/Evidence/Lineage | all four implemented; each opt-in by setting; real development runs |
| Layer 4 — Knowledge Access | `layer4_access` | M01 unified access, M02 retrieval planner, M03-M06 retrievers, M07 context/evidence composer, M08 access policy, `wiring/` | implemented; opt-in; REST `/api/knowledge/v1`; real lanes run |
| Layer 5 — Management | `layer5_management`, `src/frontend/management-web-app` | browser-safe management gateway (FastAPI) and React Control Plane for Layers 1-4 | implemented (development), sign-in + 31 screens, per-role feature locks |

The runtime is a modular monolith: one API process, Celery workers on Redis, one PostgreSQL
operational database (Supabase in the development setup) and an encrypted object store for content.
`src/data_platform/bootstrap.py` is the single composition root.

## 2. Where data lives

| What | Where |
| --- | --- |
| Source registry, connector config (credentials encrypted, referenced by id), runs, candidates, source manifests | PostgreSQL schema `layer1_integration` (`m01_*`, `m02_*`, `m03_*` of Layer 1) |
| Layer 2 metadata: runs, steps, checkpoints, batch/output references, checksums, lineage, review requirements, M08 reports and manifests | PostgreSQL schema `layer2_processing` (`m01_*` … `m08_*`, shared `w4_*`/lineage tables) |
| Layer 2 content: M02 raw envelopes, M03 extracted documents, M04 normalized values/elements, M05 batches | encrypted object store — development: local disk under `DATA_PLATFORM_LAYER2_CONTENT_ROOT` (`.runtime/layer2`); production profile: S3-compatible store (local storage is rejected) |
| M06 semantic artifacts and payloads, M07 chunks, term tables and vectors | PostgreSQL (M06/M07 tables) |
| Gemini answers (M06 model assist) | PostgreSQL cache (`m06_invocations`) |
| Commands and task status | Redis (Celery broker) |

Layer 1 never reads business records or file bytes for processing. Layer 2 reads them through the
Layer 1 public asset readers (`StructuredAssetReadRequestV2` for MongoDB, file reader v2 for Google
Drive) at the moment a step runs.

## 3. End-to-end flow

```text
Layer 1                                Layer 2
source → validate → discover →         M01 manifest intake → snapshot (DAG per asset)
candidate review → publish manifest ─▶   ├─ records:   M02 → M04 → M05 → M06 ───────────┐
(EventEnvelopeV1 / SourceManifestV1)     └─ documents: M03 → M04 → M05 → M06 → M07 ────┤
                                                                                       ▼
                                                     M08 run:quality → report + manifest
                                                     (exact owner references) → Layer 3 → Layer 4
```

M01 builds an immutable workflow snapshot per run: per asset `:read` (M02 or M03), `:normalize`
(M04), `:entities` (M05), `:semantics` (M06), `:embedding` (M07), plus one run-level `run:quality`
node (M08). Each step is a Celery command; the owning module writes its outputs and reports a
status; M01 dispatches the next ready steps.

### Record flow (MongoDB, 10 collections in the thesis dataset)

1. **M02** reads the collection page by page (≤ 500 records per batch) through Layer 1, stores each
   record as an encrypted, checksum-bound `RawEnvelopeV1`, records checkpoints and schema drift.
2. **M04** applies the checksum-pinned commerce mapping for the collection (e.g. `orders`,
   `tickets`, `channel_customers`): every field gets a state (`VALID`, `MISSING`, `EXPLICIT_NULL`,
   `EMPTY`, `UNKNOWN`, `INVALID`, `REDACTED`) and a normalized value (identifiers, money, instants,
   phone, e-mail, enums); nothing is imputed. Lineage edges and transformation events are recorded.
3. **M05** builds canonical entities (`CUSTOMER`, `ORDER`, `TICKET_COMPLAINT`) and typed relations
   (`PLACED`, `RAISED_BY`, `CONCERNS_ORDER`).
4. **M06** derives deterministic results: relation projections, relation counts
   (`customer.order_count`…), derived values (`ticket.first_response_minutes`) and assessments
   (`ticket.first_response_sla`). All are machine-accepted (score 10000).
5. M07 is `DISABLED` for record assets (records are queried, not embedded).

### Document flow (Google Drive, 120 PDFs in the thesis dataset)

1. **M03** reads the published file through Layer 1, verifies size, MD5 and SHA-256, routes by MIME
   plus signature (PDF `pypdf`, DOCX `python-docx`, UTF-8 TXT), parses in a spawned subprocess with
   time and size limits, and seals a document version with ordered elements and citations.
2. **M04** normalizes the elements (text normalization, reading order, roles, heading path) and keeps
   the citation back to the M03 element and raw file.
3. **M05** extracts `DOCUMENT_MENTION` entities (customer, order and ticket codes, e-mail, phone,
   policy references) and links them. Codes are trusted identifiers and link deterministically to
   the MongoDB entities (**cross-source linkage**); e-mail/phone matches go to the M05 review queue.
4. **M06** produces document type, topics, claims, policy references, mentions and a summary. Keyword
   rules run first; when Gemini is configured (`SINGLE_AGENT`) the model reads the documents the
   rules cannot settle, every model answer must quote text that is really on the cited line, and the
   result tier decides the disposition (`CORROBORATED` → accepted; `MODEL_ONLY`, `CONFLICT` and the
   summary → review).
5. **M07** chunks the normalized text (with a header built from accepted M06 results), keeps a
   code-point citation map, and builds a lexical BM25 profile (A) and, when the pinned model is
   present, a dense `BAAI/bge-m3` profile (B).

### Quality gate and publication (M08)

M08 runs once per run behind a manual gate. It reads every module's public output for the run
(`layer2_processing/wiring/quality_inputs.py`), evaluates 18 deterministic rules per unit (one document or one record
collection), sends M06 results that need a person to the review queue, and publishes an immutable
manifest of exact owner references (`COMPLETE` or `PARTIAL` with omission reasons). Human decisions
(APPROVE/REJECT) are applied by M06 as new versions; re-running M08 publishes them in the next
manifest version. Details: `src/data_platform/layer2_processing/m08_quality_review/README.md`.

## 4. Manual gates and run modes

The development composition selects the workflow policy from the runtimes that are ready:

| Policy | When | Behaviour |
| --- | --- | --- |
| `thesis-m01-m08-v1` | M06, M07 and M08 runtimes ready (normal development setup) | M06/M07/M08 `MANUAL`; M07 `SEMANTIC_TEXT`, documents only; M08 judges every run; completion `FINAL_PUBLISH` |
| `thesis-m01-m07-v1` | M08 not ready | as above without M08; `INTERMEDIATE_ONLY` |
| `thesis-m01-m06-v1` | M07/M08 not ready | M06 manual only |

M02/M03 and M04 run automatically when Layer 1 publishes a manifest; **every run then stops after
M04**, because the `:entities` node is always `MANUAL`. The operator opens each later stage from the
console:

All four gates are opened on the Control Plane screen **Stage Orchestration** (`/pipeline/stages`):

1. Start M05 on a **cohort of at least two distinct sources** whose M04 steps have all succeeded
   (`L2-M05-MULTI-SOURCE-REQUIRED`, `L2-M05-NORMALIZATION-INCOMPLETE`), e.g. the MongoDB run and the
   Google Drive run together, so cross-source links are found in one ordered pass.
2. Start M06 for runs whose M05 steps succeeded; or re-run M06, or M05 + M06.
3. Start M07 (documents) and build the corpus index.
4. Start the M08 quality review (judge the MongoDB run first, then the file run).

M05 opens the gate on the existing run. M06, M07 and M08 extend a finished run by **REPLAY** on a
successor snapshot that reuses every earlier effect, so nothing upstream is recomputed. Re-running a
stage invalidates the stages after it.

Run controls (screen "Processing Runs", `/pipeline/runs`): cancel; retry (REPLAY of the same immutable manifest that
reuses committed effects); restart (REPLAY from scratch, `L2-M01-OPERATOR-FRESH-RESTART`); and delete
a process lineage. A replay gets a new run id and the prior run stays for audit. M01 itself also
supports PAUSE/RESUME through its control contract, but the console does not expose them.

## 5. Processes (development)

`src/scripts/dev_management.py` migrates, then starts the API (`127.0.0.1:8000`), a recovery scheduler,
the Vite frontend (`127.0.0.1:5173`) and 14 solo Celery workers by default (Windows-safe, at most 16):

| Group | Queues |
| --- | --- |
| control (1) | foundation smoke, Layer 1 validation/discovery runs, M01 workflow and status |
| nosql_ingestion (1) | M02 |
| document_extraction (2) | M03 |
| m04 (1) | M04 normalization and recovery |
| entity_resolution (1) | M05; must stay one worker (organization-wide blocking index) |
| downstream (1) | M06, M07, M08 |
| maintenance (1) | maintenance and recovery |
| layer3_control (2) | L3-M04 coordination (sync, route results, outbox relay, heads) |
| layer3 (4) | L3-M01/M02/M03 materialization routes |

Group sizes are overridden with `DATA_PLATFORM_<GROUP>_WORKER_PROCESSES`. The launcher checks the
Redis client budget (Redis Cloud: 256 connections) and supervises and restarts crashed children. On
Supabase it routes runtime processes to the transaction pooler and gives the API process a larger
client pool (8 + 8).

The API keeps short-lived read caches for the heavy Layer 2 projections (`read_cache.py`,
`run_read_cache.py`, `derived_cache.py` in `layer5_management/m01_management_gateway/caching/`: 3 s fresh, up to 30 s
stale-while-revalidate, cleared by any management write, immutable derived data persisted under
`.runtime/layer2/l5-derived/`) and warms them in a background thread at startup. Rule for new read
views: never call another layer while holding a unit of work, because the layers share one
connection pool.

## 6. Layer 2 → Layer 3

Layer 2 has one outbound boundary, the **M08 manifest**: `m08_manifests` + head per scope; each
entry is an exact owner reference (owner module, kind, id, version, checksum) plus omissions. The
content is read from the owner (M04/M05 object store, M06/M07 tables) through public readers. The
older V3 push publication port and the `/api/management/v2` review API that used it were removed
on 2026-12-01; their `w4_*` tables remain in the migration chain.

Layer 3 **pulls by M08 manifest** and keeps **outputs only** (no raw copy; there is no raw or
object-store module in Layer 3). L3-M04 registers the published manifest, routes its groups, verifies
each store's durable effect, records receipts and lineage and advances the completed head. Routing
(`layer3_storage/m04_metadata_lineage/domain/routing.py`):

| M08 group | Stores |
| --- | --- |
| NORMALIZED_RECORDS, NORMALIZED_TEXT | L3-M01 |
| ENTITY_RESOLUTION | L3-M01 and L3-M03 |
| SEMANTIC_ARTIFACTS | L3-M01 |
| CHUNK_SETS, EMBEDDING_SETS | L3-M02 |

Every group is also registered in L3-M04.

| Module | Stores | Technology | Setting (`DATA_PLATFORM_*`) |
| --- | --- | --- | --- |
| L3-M01 Curated Data Store | normalized records, canonical entities and relations, normalized document text, accepted M06 results | PostgreSQL, schema `layer3_curated` (head `l3m01_0004`) | `ENABLE_LAYER3_CURATED_RUNTIME` |
| L3-M02 Vector Index | chunks, dense `bge-m3` vectors, M07 lexical (BM25) vectors | pgvector, schema `layer3_vector` (head `l3m02_0004`) | `ENABLE_LAYER3_VECTOR_RUNTIME` |
| L3-M03 Knowledge Graph Store | entity and relation graph | Neo4j AuraDB, `src/migrations/layer3/graph` | `ENABLE_LAYER3_GRAPH_RUNTIME` |
| L3-M04 Metadata, Evidence & Lineage | manifest registry, receipts, catalog, evidence pointers, lineage, quality summary | PostgreSQL, schema `layer3_catalog` (head `l3m04_0002`) | `ENABLE_LAYER3_CATALOG_RUNTIME` |

A store that is not composed (disabled, not migrated or missing a dependency) has no Celery task; the
catalog keeps its routes `QUEUED` and nothing is fabricated. `DATA_PLATFORM_LAYER3_SYNC_ORGANIZATION_IDS`
lists the tenants whose manifests are synced (default: the tenant id). Layer 3 computes no publish lag
figures yet (the fields exist and stay null).

## 7. Layer 4 and Layer 5

**Layer 4** serves governed retrieval. `layer4_access/wiring/` composes the L4-M01 ports over the real
M02-M08 modules and Layer 3 reads: a deterministic Vietnamese question reader (no model, no network;
intent ENTITY / RELATIONSHIP / PROVENANCE / TEXT plus at most one identity), the planner, structured,
lexical + dense, graph and lineage retrievers, the evidence composer and the file-based access policy
`src/config/layer4/access-policy.json` (purposes, grants, PII masking obligations, role to store mapping).
It is enabled by `DATA_PLATFORM_ENABLE_LAYER4_UNIFIED_ACCESS_RUNTIME` and needs the L3-M04 catalog
and the L3-M01 store (text and graph questions also need L3-M02 / L3-M03). REST is the only transport
(`/api/knowledge/v1`). Roles and organization of REST principals come from server settings, not from
the browser.

**Layer 5** is the Control Plane: the gateway (`/api/management/v1`) and the React app. The browser
talks only to the gateway; Layer 4 is reached through the gateway's `/knowledge/*` bridge. Screens,
routes and operator flow: [runbooks/management-user-guide.md](../runbooks/management-user-guide.md).
Every route the console calls is listed in `src/frontend/management-web-app/src/shared/api/routes.ts`.
Identity defaults to the
development header set (`X-Organization-ID`, `X-Principal-ID`, `X-Roles`, trusted only because the
API binds to 127.0.0.1); `DATA_PLATFORM_MANAGEMENT_IDENTITY_MODE=local_token` makes it server-owned:
every `/api/management/v1` call needs the local bearer token (entered in Settings), the principal is
replaced and `X-Roles` may only narrow `DATA_PLATFORM_MANAGEMENT_V1_ROLES`.
`DATA_PLATFORM_MANAGEMENT_IDENTITY_MODE=accounts` (selected by `src/scripts/dev_management.py`) adds
sign-in: internal accounts (one per role, provisioned by `src/scripts/seed_management_accounts.py`; no
self-registration) receive an HMAC-signed session token, and the account, not the browser, owns
principal, role and organization. The platform administrator edits a role-to-feature matrix
(sidebar screens and commands) in *Access Control*; the console locks what a role was not granted
(re-reading the profile every 15 s) and the gateway refuses those commands with `FEATURE_LOCKED`.
Reads shared by several screens stay readable, so a locked screen is a UI lock backed by the
gateway only for its own endpoints (audit, access policies, lineage). There is no OIDC.

## 8. Known gaps

* No formal production acceptance has been run: Layer 1 live-provider acceptance and the Layer 3 /
  Layer 4 acceptance checkpoints are not passed, although the code runs end to end in development.
* Only the MongoDB route of M02 and PDF/DOCX/TXT in M03 are implemented; OCR and other providers are
  planned.
* M05 score-based auto-link is disabled (`auto_link_enabled = false`, thresholds 9000/7000); only the
  deterministic tiers link automatically.
* M08: EDIT/REWORK review actions, revoke, legal hold and retention are out of scope.
* The path "approve review items → re-run M08 → manifest v2 → Layer 3 → Layer 4" passed the system
  test TC-SYS-004 on disposable infrastructure (Layer 4 CURRENT answers from v2) but has not been run
  on the development data set; a PINNED query for the superseded v1 is refused with
  `L4_SNAPSHOT_UNAVAILABLE` instead of being served.
* Lineage sources: L3-M04 records source references as UNRESOLVED at planning and the periodic
  `layer3.m04.resolve-sources.v1` task (every 5 min) resolves them through Layer 1's published-asset
  provenance (connector, data kind, source and manifest identity), after which the source nodes are
  VERIFIED. Evidence pointers still carry no page locator for document chunks.
* Audit: there is no Layer 3 source in the audit explorer. The Layer 4 access audit is a log line
  plus an append-only journal of the safe projection (`.runtime/audit/layer4-knowledge-access.jsonl`,
  `DATA_PLATFORM_LAYER4_AUDIT_JOURNAL_FILE`) that reloads the explorer's ring after a restart; it is
  not a tamper-proof store.
* Layer 1 read references expire after 24 h by design; "Send to processing" (source details) on an expired manifest
  issues a fresh reference (`publication_event`), so a late run needs that action, not a new publish.
* Final test report (`tests/reports/final_20261202-210157_c6076c6`, commit `c6076c6`): combined
  coverage 85.4 % (line 89.4 %, branch 67.6 %); 108 of 123 exit conditions met, 3 failed (a 60 s Redis
  outage leaves a queued task unfinished; the secret scan; cross-source entities reach the graph
  without edges between them), 5 partial, 4 waiting for owner-labelled gold data, 3 out of scope.
  ruff, format, mypy, architecture and contract checks pass.
* Console identity: internal accounts in a local file (scrypt hashes, HMAC session tokens, no OIDC /
  SSO); a locked screen is a console lock, and the gateway guards only that screen's own endpoints,
  not reads shared with other screens. Access Control changes are not written to the audit explorer.
* A fresh run needs the Layer 4 policy scopes updated: `src/scripts/sync_layer4_policy_scopes.py --apply`
  writes the scopes Layer 3 serves and raises the revision ([runbooks/fresh-run.md](../runbooks/fresh-run.md));
  the reset script covers Layers 1-3 and the graph.
