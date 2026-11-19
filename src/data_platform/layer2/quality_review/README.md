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

## Thesis workflow (2026-11-19)

Policy `thesis-m01-m08-v1` (bootstrap): M06, M07 and M08 behind manual gates, `SEMANTIC_TEXT`,
`DOCUMENTS_ONLY`, completion `FINAL_PUBLISH`. A cohort without documents gets no quality node and
completes as an intermediate run.

1. **Start** — Layer 5 "Layer 2 / Kết quả M08" → `StartQualityReview` (M01). A finished M01-M07 run is
   extended by REPLAY on a successor snapshot that adds one MANUAL `run:quality` node (every M02-M07
   effect is reused); a run that already has the node re-runs M08 only. Re-running M06 or M07
   invalidates the quality step (it waits for its gate again).
2. **Bounded exact input** — the quality node depends on every active M05-M07 node (≈360 outputs for
   120 PDFs). A step command carries at most 64 artifacts, so M01 hands M08 one `RUN_OUTPUT_SET`
   reference whose checksum is the digest of every predecessor output
   (`processing_workflow.public.v1.run_outputs.run_output_set`). M08 re-derives it from the run (QR-002).
3. **Read** — `layer2/quality_inputs.py` (composition level, outside every module) reads only public
   readers: M01 run/steps, M04 `ChunkingInputPageV2`, M05 V2 batch (+ exact look-ups of cited objects),
   M06 `SemanticBatchReader` (view ALL), M07 results (chunk sets, chunks, current pointers, embedding
   sets, stored vectors). Reads are retried on transient errors; a failed read becomes a failed rule.
4. **Review intake** — every M06 `REVIEW_REQUIRED` artifact becomes one review requirement
   (`m08_review_requirements`) and one `ReviewTask` (`m08_review_tasks`), deduplicated by artifact id.
5. **Rules** (`thesis-m08-rules-v1`, pure functions, deterministic): per document QR-001, 002, 003, 004,
   005, 006 (NOT_APPLICABLE with proof), 007, 008, 009, 010, 013, 014, 015; per run QR-002, 011, 012;
   QR-016 after the manifest is composed. Scores use QUALITY-1 (`domain/scoring.py`).
6. **Gates** — per document `decide_gate` (blocking `NEVER` failure or score < 8000 → FAIL; pending M06
   reviews → REVIEW_REQUIRED; else PASS). Run: FAIL on a run-level hard failure or when no document
   passes; otherwise the run publishes.
7. **Publish** — one transaction writes report (`m08_quality_reports`), per-document rule results
   (`m08_rule_results`), manifest (`m08_manifests`), head CAS (`m08_manifest_heads`), predecessor
   `SUPERSEDED`, outbox and audit. Groups: M04 batches, M05 batches, accepted M06 artifacts (machine or
   human reviewed successor), M07 chunk sets, embedding sets A/B. Pending reviews and failed documents
   are **omissions** (`completeness = PARTIAL`). The same inputs re-use the same manifest version.
   The step output is the manifest as `FINAL_MANIFEST`, which completes the M01 run.
8. **Review** — APPROVE / REJECT with a reason (EDIT / REWORK are not offered): claim + decision under a
   lease (`DurableReviewService`), then M06 `ApplySemanticReviewOutcome` creates version n+1 (ACCEPTED
   `HUMAN_REVIEWED` or REJECTED) and moves the head; the receipt reconciles the effect
   `PENDING → APPLIED`. Re-running M08 moves the item from omissions into the new manifest version.

Real dry run on run `01a1ef18` (120 PDFs, read-only): all hard rules PASS on 120/120 documents; score
min/median/max 9539/9878/10000; 332 M06 items pending review; manifest 1 390 references + 332
omissions (PARTIAL). One corrupted vector + one corrupted citation → that document FAILs (QR-003,
QR-009) and is omitted. Reading the run takes ≈ 3-4 minutes (Supabase round trips).

Thresholds (8000 / 9500 basis points) and dimension weights are the spec's QUALITY-1 values; on the real
corpus they separate clean documents from documents with corrupted evidence or vectors.

## Out of scope for the thesis

Layer 3 serving and the V3 publication bridge into the `w4_*` catalog (publication here = an M08 manifest
of exact owner references); revoke, legal hold, retention pins; EDIT/REWORK successors and rework
cycles; LLM critic; NFR P95/load/chaos testing; production-like profile.
