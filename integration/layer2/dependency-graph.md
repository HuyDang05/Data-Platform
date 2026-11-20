# Layer 2 dependency graph

Updated: 2026-11-20. This graph states runtime data dependencies, not permission to import another
module's internals. Every edge crosses a versioned `public` contract. For the end-to-end picture see
[docs/architecture/system-overview.md](../../docs/architecture/system-overview.md).

```text
Layer 1 published source manifest (EventEnvelopeV1)
  │
L2-M01 Processing Workflow ── dispatches every step, owns runs/steps/snapshots/gates
  │
  ├─ records:   L2-M02 Ingestion ──┐
  └─ documents: L2-M03 Extraction ─┴─▶ L2-M04 Normalization ─▶ L2-M05 Entity Resolution
                                                │                     │
                                                └──────────┬──────────┘
                                                           ▼
                                               L2-M06 Semantic Enrichment
                                                           │ (accepted results, documents only)
                                                           ▼
                                               L2-M07 Chunking & Embedding
                                                           │
                    M04 + M05 + M06 + M07 outputs of the run ▼
                                               L2-M08 Quality, Review & Publication ─▶ manifest
```

Workflow nodes per asset: `:read` (M02 or M03) → `:normalize` (M04) → `:entities` (M05) →
`:semantics` (M06, depends on `:normalize` and `:entities`) → `:embedding` (M07, depends on
`:normalize` and `:semantics`; `DISABLED` for record assets). One run-level `run:quality` node (M08)
depends on every active M05-M07 node (on M04 nodes when nothing later is active).

## Edges

| Consumer | Reads | Public contract |
| --- | --- | --- |
| M02 | Layer 1 MongoDB asset reader | `StructuredAssetReadRequestV2` / `StructuredBatchV2` (`layer1.contracts`) |
| M03 | Layer 1 Google Drive file reader | file reader v2 (`layer1.contracts`) |
| M04 | M02 committed raw batches; M03 sealed extractions | `RawEnvelopeBatchReaderV1`; M03 `public/v1/reader` |
| M05 | M04 normalized outputs | M04 `public/v1` normalized pages; evidence resolve |
| M06 | M04 outputs and evidence; M05 batches, entities, relations | M04 `public/v1` + `public/v2/evidence`; M05 `public/v2/reader` |
| M07 | M04 ordered elements; M06 accepted results (`SEMANTIC_TEXT`) | M04 `ChunkingInputPageV2`; M06 `SemanticBatchReader` (`ACCEPTED_ONLY`) |
| M08 | M01 run/steps; M04 (elements and record pages); M05 V2 batches and exact look-ups; M06 (view ALL, bodies, payloads); M07 results | through `layer2/quality_inputs.py`, public readers only |
| M06 ← M08 | human review outcomes | `ApplySemanticReviewRequestV2` (M06 `public/v2/review`), applied by `ApplySemanticReviewOutcome` |
| M01 ← all | step status, outputs | `ProcessingStepStatusV1/V2`, output references |

M01 never reads business content. M05 reads one organization-wide blocking index, so the record
and document cohorts link to each other (a PDF mention of a customer code links to the MongoDB
customer). M05 review decisions are taken on the M05 page and stay inside M05; M08 only checks that
no published M06 result depends on an open M05 review.

## Policies and gates

Workflow policy `thesis-m01-m08-v1` (selected by `bootstrap.py` when M06-M08 are ready): M02/M03
and M04 run automatically; M05 is always `MANUAL` and is opened for a cohort of at least two
distinct sources (`StartEntityResolution`); M06, M07 and M08 are `MANUAL` and opened by an operator
action that extends the finished run by REPLAY (earlier effects reused). M06 uses `M04_AND_M05`; M07 uses `SEMANTIC_TEXT`
and `DOCUMENTS_ONLY`; completion is `FINAL_PUBLISH`. Re-running a stage invalidates its dependants.

## Outbound

The M08 manifest (`m08_manifests` + head per scope, exact owner references and omissions) is the
published view of a run. The shared V3 publication port (`layer2/publication`) exists but is not
called by the thesis workflow. Layer 3 (designed, not implemented) pulls the M08 manifest through
`quality_review/public/v2/manifests.py`.

## Historical notes

Earlier revisions of this file described M05/M06/M07 as parallel consumers of M04, M07
`DOCUMENT_TEXT`/`RECORD_TEXT` as defaults and the V3 port as M08's publication path. Those
describe the 2026-11-06 design; see the dated files under `evidence/` for that state.
