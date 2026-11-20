# System overview (current state)

Updated: 2026-11-20. This page describes what the code does today. Specifications under `specs/`
and dated reports under `integration/*/evidence/` record the design or state at the time they were
written; when they disagree with this page, the code and this page win.

## 1. Layers and owners

| Layer | Package | Responsibility | State |
| --- | --- | --- | --- |
| Foundation / shared | `foundation`, `shared` | configuration, health, migrations, audit, value types | executable |
| Layer 1 — Integration & Connector | `layer1` | source registry, connector adapters, validation and metadata discovery, candidate review, source manifest publication | implemented, capability-gated; MongoDB Atlas and Google Drive executable |
| Layer 2 — Processing | `layer2` | M01-M08: orchestration, ingestion, extraction, normalization, entity resolution, semantic enrichment, chunking/embedding, quality gate and publication manifest | implemented; development runtime runs M01-M08 end to end |
| Layer 3 — Serving stores | — | customer-facing stores (catalog, search, vector, graph) fed by the M08 manifest | not started (no package) |
| Layer 4 — Serving / APIs | — | business serving on top of Layer 3 | not started |
| Layer 5 — Management | `layer5`, `frontend/management-web-app` | browser-safe management gateway (FastAPI) and React console for Layers 1-2 | implemented (development) |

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
                                                     (exact owner references) → Layer 3 (next)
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
(`layer2/quality_inputs.py`), evaluates 18 deterministic rules per unit (one document or one record
collection), sends M06 results that need a person to the review queue, and publishes an immutable
manifest of exact owner references (`COMPLETE` or `PARTIAL` with omission reasons). Human decisions
(APPROVE/REJECT) are applied by M06 as new versions; re-running M08 publishes them in the next
manifest version. Details: `src/data_platform/layer2/quality_review/README.md`.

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

1. "Layer 2 / Entity Resolution" — start M05 on a **cohort of at least two distinct sources** whose
   M04 steps have all succeeded (`L2-M05-MULTI-SOURCE-REQUIRED`, `L2-M05-NORMALIZATION-INCOMPLETE`),
   e.g. the MongoDB run and the Google Drive run together, so cross-source links are found in one
   ordered pass.
2. "Kết quả M06" — start M06 for runs whose M05 steps succeeded; or re-run M06, or M05 + M06.
3. "Kết quả M07" — start M07 (documents) and build the corpus index.
4. "Kết quả M08" — start the quality review (judge the MongoDB run first, then the file run).

M05 opens the gate on the existing run. M06, M07 and M08 extend a finished run by **REPLAY** on a
successor snapshot that reuses every earlier effect, so nothing upstream is recomputed. Re-running a
stage invalidates the stages after it.

Run controls (console "Processing Runs"): cancel; retry (REPLAY of the same immutable manifest that
reuses committed effects); restart (REPLAY from scratch, `L2-M01-OPERATOR-FRESH-RESTART`); and delete
a process lineage. A replay gets a new run id and the prior run stays for audit. M01 itself also
supports PAUSE/RESUME through its control contract, but the console does not expose them.

## 5. Processes (development)

`scripts/dev_management.py` migrates, then starts the API (`127.0.0.1:8000`), a recovery scheduler,
the Vite frontend (`127.0.0.1:5173`) and 8 solo Celery workers (Windows-safe, at most 9):

| Group | Queues |
| --- | --- |
| control (1) | Layer 1 validation/discovery runs, M01 workflow and status |
| nosql_ingestion (1) | M02 |
| document_extraction (2) | M03 |
| m04 (1) | M04 normalization and recovery |
| entity_resolution (1) | M05 — must stay one worker (organization-wide blocking index) |
| downstream (1) | M06, M07, M08 |
| maintenance (1) | maintenance and recovery |

The launcher checks the Redis client budget (Redis Cloud: 256 connections) and supervises and
restarts crashed children.

## 6. Layer 3 handoff (next step)

Two outbound boundaries exist in Layer 2:

* **M08 manifest** (used by the thesis workflow): `m08_manifests` + head per scope; each entry is an
  exact owner reference (owner module, kind, id, version, checksum) plus omissions. The content is
  read from the owner (M04/M05 object store, M06/M07 tables) through public readers.
* **V3 publication port** (`layer2/publication/ports/layer3_publication_v3.py`, `w4_*` catalog,
  push with prepare/commit/receipt). It predates the thesis M08 workflow, which does not call it.

No Layer 3 code exists yet; the choice between consuming the M08 manifest directly or wiring the V3
port is the first Layer 3 design decision.

## 7. Known gaps

* Live production acceptance (owner-supplied evidence) is pending for every module.
* Only the MongoDB route of M02 and PDF/DOCX/TXT in M03 are implemented; OCR and other providers are
  planned.
* M05 score-based auto-link is disabled (`auto_link_enabled = false`, thresholds 9000/7000); only the
  deterministic tiers link automatically.
* M08: EDIT/REWORK review actions, revoke, legal hold and retention are out of scope.
* Repository gate at 2026-11-20: 3 known failing tests (`test_configuration_topology`, 2 git tests
  in `test_process_shells`), branch coverage 79 % (< 85 %), mypy findings in `entity_resolution/*`
  and `layer2_capabilities.py`.
