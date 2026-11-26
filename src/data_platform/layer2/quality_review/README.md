# L2-M08 Quality Validation, Review & Publication

M08 judges the exact outputs of a finished Layer 2 run, publishes the accepted view as an immutable
manifest of exact owner references, and routes human review decisions back to their owner (M06).

Two code paths live in this package:

* **Thesis workflow (active in the development runtime)** — `application/thesis_rules.py`,
  `application/thesis_quality.py`, composed by `build_thesis_quality_runtime` and driven by the M01
  adapter `QualityReviewStepExecutor` (`layer2/runtime_executors.py`). Described below.
* **Generic spec foundation** — domain state machines (tasks, leases, decisions, effects, manifests,
  receipts), `DurableReviewService`, `DurablePublicationService` with the V3 publication bridge, and the
  management v2 API. The thesis workflow re-uses the domain objects and SQL repositories; the V3
  publication bridge (`staging_catalog_id`, `w4_*` catalog) is **not** used (see "Out of scope").

## Thesis workflow

Policy `thesis-m01-m08-v1` (bootstrap): M06, M07 and M08 behind manual gates, `SEMANTIC_TEXT`,
M07 documents-only (`m07_asset_scope = DOCUMENTS_ONLY`), completion `FINAL_PUBLISH`. **M08 judges every
run**: a document cohort (File, M03 -> M04 -> M05 -> M06 -> M07) and a record cohort (MongoDB,
M02 -> M04 -> M05 -> M06; no M07). A run is judged per *unit*: one document or one record collection.

1. **Start** — Layer 5 "Điều phối giai đoạn" (`/pipeline/stages`, tab ④) → `StartQualityReview` (M01). A finished run (M01-M06
   record run or M01-M07 document run) is extended by REPLAY on a successor snapshot that adds one
   MANUAL `run:quality` node (every earlier effect is reused); a run that already has the node re-runs
   M08 only. Re-running M06 or M07 invalidates the quality step (it waits for its gate again).
2. **Bounded exact input** — the quality node depends on every active M05-M07 node (≈360 outputs for
   120 PDFs). A step command carries at most 64 artifacts, so M01 hands M08 one `RUN_OUTPUT_SET`
   reference whose checksum is the digest of every predecessor output
   (`processing_workflow.public.v1.run_outputs.run_output_set`). M08 re-derives it from the run (QR-002).
3. **Read** — `layer2/quality_inputs.py` (composition level, outside every module) reads only public
   readers: M01 run/steps; M04 `ChunkingInputPageV2` (documents) and the V1 normalized pages (records,
   VALID scalar field values); M05 V2 batches of every unit first (own objects, member -> M04 lineage,
   open review targets), then exact look-ups of cited objects produced *outside* the run (a PDF mention
   linked to a Mongo customer); M06 `SemanticBatchReader` (view ALL, bodies and payloads in bulk:
   derived values, formula, conclusion, facts, RULE/MODEL provenance); M07 results (documents only).
   Reads are retried on transient errors; a failed read becomes a failed rule.
4. **Review intake** — every M06 `REVIEW_REQUIRED` artifact becomes one review requirement
   (`m08_review_requirements`, with its RULE/MODEL provenance) and one `ReviewTask`. M06 sends every
   model-only result (`MODEL_ONLY_REQUIRES_REVIEW`) and every heuristic result to review; record-run
   results are deterministic and machine-accepted. M05 keeps its own review queue (441 ACTIVE
   requirements on 2026-11-19) and page: an unresolved candidate link creates no relation, so no M06
   result should depend on it (QR-005 checks the open review targets).
5. **Rules** (`thesis-m08-rules-v1`, 18 rules, pure functions, deterministic). Per unit: QR-001 schema,
   002 binding, 003 evidence (chunk lines, element and record evidence), 004 support, 005 M05
   references (evidence *and* subjects; not under open M05 review), 006 temporal (NOT_APPLICABLE with
   proof), 007 PII (chunk text / published derived values), 008 coverage (documents: lines in chunks;
   records: not rejected), 009 vectors (NOT_APPLICABLE for records), 010 lineage (M05 members bind M04
   outputs of the run), 013 confidence (+ results by RULE/MODEL), 014 values, 015 review effects,
   **017 cross-source** (an M05 object made by another run must be in that run's current manifest; a
   timing dependency, never lowers the score), **018 derived values recomputed** (minutes between two
   record fields, relation counts vs. the cited relations, SLA conclusion vs. minutes and threshold).
   Per run: QR-002, 011, 012; QR-016 after the manifest is composed. Scores use QUALITY-1.
6. **Gates** — per unit `decide_gate` (blocking `NEVER` failure or score < 8000 → FAIL; pending M06
   reviews → REVIEW_REQUIRED; else PASS). Run: FAIL on a run-level hard failure or when no unit passes;
   otherwise the run publishes.
7. **Publish** — one transaction writes report, per-unit rule results, manifest, head CAS, predecessor
   `SUPERSEDED`, outbox, audit and the **published-objects index** (`published-objects:<scope>`: the M05
   objects this manifest publishes, read by other runs for QR-017). Groups: `NORMALIZED_TEXT` /
   `NORMALIZED_RECORDS` (M04), `ENTITY_RESOLUTION` (M05), `SEMANTIC_ARTIFACTS` (accepted M06, machine or
   human reviewed successor), `CHUNK_SETS`, `EMBEDDING_SETS`. Omissions (`completeness = PARTIAL`):
   `REVIEW_PENDING`, `UNIT_QUALITY_FAILED`, `CROSS_SOURCE_PENDING` (the other run has not published the
   object yet), `DEPENDENCY_QUALITY_FAILED` (the object belongs to a failed unit). The same inputs
   re-use the same manifest version. The step output is the manifest as `FINAL_MANIFEST`.
8. **Review** — APPROVE / REJECT with a reason (EDIT / REWORK are not offered): claim + decision under a
   lease (`DurableReviewService`), then M06 `ApplySemanticReviewOutcome` creates version n+1 (ACCEPTED
   `HUMAN_REVIEWED` or REJECTED) and moves the head; the receipt reconciles the effect
   `PENDING → APPLIED`. Re-running M08 moves the item from omissions into the new manifest version.

**Order of the first real run**: judge the Mongo run first, then the file run. PDF results that cite a
Mongo customer / order / ticket are published only once the Mongo manifest exists; if the file run is
judged first they are omitted as `CROSS_SOURCE_PENDING` and enter the manifest when M08 is re-run.

Dry runs (read-only, in-memory M08 store) — file run `01a1ef18` (120 PDFs): all hard rules PASS on
120/120 documents; score min/median/max 9539/9878/10000; 332 M06 items pending review; manifest 1 390
references + 332 omissions. One corrupted vector + one corrupted citation → that document FAILs
(QR-003, QR-009) and is omitted. Mongo run `01a1ea16` (10 record collections, judged first): 57 360 records, 21 150 M06
results (all deterministic, RULE, ACCEPTED); 10/10 units PASS at 10000; QR-018 recomputed 10 500 relation
counts plus the ticket minutes / SLA assessments; manifest v1 COMPLETE (10 M04 + 10 M05 + 21 150 M06
references); published-objects index 33 414 M05 objects. A corrupted minutes value FAILs its unit
(QR-018). File results by provenance: RULE 684 accepted / 6 review, RULE+MODEL 344 accepted, MODEL 326
review. In the current data the M05 step that links a PDF mention to a Mongo customer re-snapshots the
customer in the file run's own batch, so QR-017 finds no pending cross-source dependency; the check
still guards runs where it does not. Reading takes ≈ 8 min (Mongo) and ≈ 4-5 min (file).

**Real runs (2026-11-20).** MongoDB run `01a1f612`: SUCCEEDED in ≈ 5.5 min, gate PASS, manifest v1
`COMPLETE` with 21 170 references. File run `01a1f61e`: SUCCEEDED in ≈ 7.5 min, gate
`REVIEW_REQUIRED`, all hard rules pass on 120/120 documents (10 PASS, 110 waiting for review),
manifest v1 `PARTIAL` with 1 390 references and 332 omissions (`REVIEW_PENDING`).

**Progress.** While M08 runs, `ProgressTracker` writes a `progress:<run_id>` record (phases READ_RUN,
READ_M07, READ_M06, READ_M06_BODIES, READ_M05, READ_M04, INTAKE, EVALUATE, PUBLISH; throttled to one
write per 3 s, best effort); the stage-gates screen polls it every 3 s.

**Layer 5.** `/api/management/v1/layer2/quality-review/{readiness, actions/start, reports,
reports/{id}, reports/{id}/documents/{asset}, manifests/{id}, review-items, review-items/{id},
review-items/{id}/decision, review-items/{id}/reconcile}`. A review item is one M06 result: the list
shows its label, value and RULE/MODEL provenance with the source file as secondary information; the
detail (`review-items/{id}`) adds the full value, model quote, keyword match count, confidence, review
reasons and the cited M04 evidence lines. The review screen is `/quality/review`; reports are on `/quality`.

Thresholds (8000 / 9500 basis points) and dimension weights are the spec's QUALITY-1 values.

## Out of scope for the thesis

Layer 3 serving and the V3 publication bridge into the `w4_*` catalog (publication here = an M08 manifest
of exact owner references); revoke, legal hold, retention pins; EDIT/REWORK successors and rework
cycles; LLM critic; NFR P95/load/chaos testing; production-like profile.
