# Layer 2 dependency graph

This graph states delivery dependencies, not permission to import another module's internals.
Every edge crosses a versioned `public` contract.

```text
L2-M01 Processing Workflow Orchestrator
  +--> L2-M02 NoSQL Ingestion --------+
  +--> L2-M03 Document Extraction ----+--> L2-M04 Cleaning & Normalization
                                                +--> L2-M05 Entity Resolution -----+
                                                +--> L2-M06 Semantic Enrichment ---+--> L2-M08 Quality Validation & Review
                                                +--> L2-M07 Chunking & Embedding ---+
```

Canonical order: **M01 → M02/M03 → M04 → M05/M06/M07 → M08**. The Layer 3 artifact boundary
is an outbound port used to stage and commit immutable results. It is not a ninth Layer 2 module,
does not reverse these dependencies and does not define long-term catalog/search/vector schemas.

M02 receives only `ProcessingStepCommandV1` from M01 and reads MongoDB through Layer 1's public
`StructuredAssetReadRequestV2`/`StructuredBatchV2` boundary. M02 owns `RawEnvelopeV1`, ingestion
checkpoints and the committed-batch reader. M04 may consume those envelopes only through
`RawEnvelopeBatchReaderV1`; it may not import M02 repositories/content adapters. M02 does not call
the Layer 3 artifact port.
