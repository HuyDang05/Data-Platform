# Canonical module specifications

> **Read this first.** The specifications below are design-time documents (spec, plan, research,
> tasks). Implementation has since moved on — for example M05 is a manual cohort gate, M06 uses a
> Gemini assist, M07 runs lexical + dense profiles and M08 runs an 18-rule thesis bundle with its own
> manifest. The current behaviour is described in
> [docs/architecture/system-overview.md](../docs/architecture/system-overview.md), the module
> READMEs under `src/data_platform/layer2/*/README.md` and [docs/module-status.md](../docs/module-status.md).

The feature-first specifications were removed from the active tree and remain recoverable at
`pre-architecture-reset-c6713968`. The reset itself implemented no Layer 1 module; subsequent
module-first cycles have populated the canonical specification directories below.

Canonical identifiers, in dependency order:

1. `001-l1-m01-source-registry`
2. `002-l1-m02-connector-adapters`
3. `003-l1-m03-validation-discovery`
4. `004-l5-m01-management-gateway`
5. `005-l5-m02-management-web-app`
6. `006-l2-m01-processing-orchestrator` — DRAFT; first canonical Layer 2 module specification
7. `007-l2-m02-database-api-mcp-ingestion` — DRAFT; general database/API/MCP boundary, MongoDB-only implemented wave
8. `008-l2-m03-document-content-extraction` — DRAFT; Google Drive PDF/DOCX/TXT extraction specification
9. `009-data-cleaning-normalization` — DRAFT; normalized record/artifact and lineage specification
10. `010-entity-resolution-linkage` — DRAFT; entity resolution and record linkage specification
11. `011-l2-m06-semantic-enrichment` — DRAFT; semantic enrichment, typed claims/relations,
    temporal assessment, evidence/confidence and bounded model modes

12. `012-l2-m07-chunking-embedding` — DRAFT; structure-aware stable chunks, exact citations,
    access-aware embedding descriptors and encrypted vector artifact references

13. `013-l2-m08-quality-review-publication` — DRAFT; deterministic quality gate, durable review
    workflow, accepted-view manifest lifecycle and receipt-verified final publication

Layer 1 operational gaps are listed in `integration/layer1/layer1-operational-gap-report.md`.
Layer 2 specifications keep the DRAFT label: they are not updated after implementation and live
acceptance evidence is still pending.
Do not create provider-, route-, or checkpoint-level specifications. Each Layer 2 directory must
cover exactly one of the eight Constitution modules. Do not infer global activation or checkpoint
completion from
the presence of `spec.md`, `plan.md`, or `tasks.md`.

## Layer 3 and Layer 4 specifications

`014`-`017` (L3-M01 Curated Store, L3-M02 Vector Index, L3-M03 Knowledge Graph, L3-M04 Metadata /
Evidence / Lineage) and `018`-`025` (L4-M01 Unified Access ... L4-M08 Access Policy) are design-time
documents as well. All of those modules now exist under `src/data_platform/layer3` and `layer4`;
their DRAFT/BLOCKED wording records the formal status when written, not the absence of code. The
Layer 5 specifications `004`/`005` predate the current Control Plane, which is described in
[docs/design/layer5/INTEGRATION.md](../docs/design/layer5/INTEGRATION.md). Do not treat any checkbox
or status in `specs/` as the current state.
