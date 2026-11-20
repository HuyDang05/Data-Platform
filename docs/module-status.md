# Current module status

Updated: 2026-11-19. This is the human-readable status index. The machine-readable source of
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
| L2-M01 Processing Workflow | Implemented | Available in management composition | Local automated | Live acceptance pending |
| L2-M02 Database/API/MCP Ingestion | Implemented; MongoDB route active, other routes planned | Profile-dependent | Local automated | Live acceptance pending |
| L2-M03 Document Extraction | Implemented; PDF/DOCX/TXT routes active, OCR and additional formats planned | Profile-dependent | Local automated | Live acceptance pending |
| L2-M04 Cleaning & Normalization | Implemented | Profile-dependent | Local automated | Live acceptance pending |
| L2-M05 Entity Resolution | Implemented | Profile-dependent | Local automated | Live acceptance pending |
| L2-M06 Semantic Extraction | Implemented; records and documents; optional Gemini assist (SINGLE_AGENT) when configured | Development runtime (manual gate) | Local automated | Live acceptance pending |
| L2-M07 Chunking & Embedding | Implemented; documents only | Development runtime (manual gate); dense profile needs a pinned model | Local automated | Live acceptance pending |
| L2-M08 Quality, Review & Publication | Implemented; thesis rule bundle over document runs and record runs, manifest of exact owner references | Development runtime (manual gate) | Local automated + read-only dry runs | Live acceptance pending |

`NOT_CONFIGURED`, `DISABLED`, or a non-ready worker never means that the module source code is
missing. Connector/format sub-capabilities may still legitimately be
`PLANNED_NOT_IMPLEMENTED`; those route-level states must not be promoted to module-level status.

