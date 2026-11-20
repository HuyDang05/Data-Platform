# Current module status

Updated: 2026-11-20. For the end-to-end design see
[architecture/system-overview.md](architecture/system-overview.md). This is the human-readable status index. The machine-readable source of
truth is `GET /api/management/v1/layer2/capabilities` (`status_schema_version: 2.0`).

Status words are intentionally separate:

- **Implementation**: executable source and public contracts exist.
- **Runtime**: the current API/worker process is configured and ready.
- **Verification**: automated evidence has passed locally.
- **Production**: owner-supplied live acceptance evidence has been recorded.

| Module | Implementation | Default runtime | Verification | Production |
| --- | --- | --- | --- | --- |
| L1-M01 Source Registry | Implemented | Capability-gated | Local automated | Live acceptance pending |
| L1-M02 Connector Adapters | Implemented; availability varies by connector | Capability-gated | Local automated | Provider evidence varies |
| L1-M03 Validation & Discovery | Implemented | Capability-gated | Local automated | Live acceptance pending |
| L2-M01 Processing Workflow | Implemented; snapshots, manual gates (M05 cohort, M06-M08), REPLAY extension, controls | Available in management composition | Local automated + real runs | Live acceptance pending |
| L2-M02 Database/API/MCP Ingestion | Implemented; MongoDB route active, PostgreSQL/REST/MCP routes planned | Development runtime | Local automated + real runs (10 collections, 57 360 records) | Live acceptance pending |
| L2-M03 Document Extraction | Implemented; PDF/DOCX/TXT routes active, OCR and additional formats planned | Development runtime | Local automated + real runs (120 PDFs) | Live acceptance pending |
| L2-M04 Cleaning & Normalization | Implemented; commerce mapping policies per collection, document elements | Development runtime | Local automated + real runs | Live acceptance pending |
| L2-M05 Entity Resolution | Implemented; deterministic auto-link, score auto-link disabled, cross-source mentions, review queue | Development runtime (manual cohort gate, one worker) | Local automated + real runs | Live acceptance pending |
| L2-M06 Semantic Extraction | Implemented; records and documents; optional Gemini assist (SINGLE_AGENT) when configured | Development runtime (manual gate) | Local automated + real runs | Live acceptance pending |
| L2-M07 Chunking & Embedding | Implemented; documents only; lexical (A) + dense bge-m3 (B) | Development runtime (manual gate); dense profile needs a pinned model | Local automated + real runs (120 documents) | Live acceptance pending |
| L2-M08 Quality, Review & Publication | Implemented; 18-rule thesis bundle over document runs and record runs, review of M06 results, manifest of exact owner references | Development runtime (manual gate) | Local automated + real runs (MongoDB COMPLETE, files PARTIAL with 332 results in review) | Live acceptance pending |

`NOT_CONFIGURED`, `DISABLED`, or a non-ready worker never means that the module source code is
missing. Connector/format sub-capabilities may still legitimately be
`PLANNED_NOT_IMPLEMENTED`; those route-level states must not be promoted to module-level status.

Layer 3 (Storage) status on 2026-11-20:

- **L3-M01 Curated Data Store: DRAFT / CP03 BLOCKED.** Contracts, domain/application services,
  owned SQL schema/migration, local adapters, worker and synthetic tests exist. Real PostgreSQL
  migration/grant evidence, L3-M04 integration, immutable evidence commit and the 85% full-repo
  coverage gate are outstanding.
- **L3-M02 Vector, L3-M03 Knowledge Graph and L3-M04 Metadata/Evidence/Lineage: not implemented.**

Layer 3 stores only outputs published by M08, never a copy of raw source data. Layer 4 (serving APIs)
has no implementation yet. Checked tasks or local SQLite tests do not promote a module/checkpoint.
