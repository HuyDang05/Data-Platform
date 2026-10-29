# L2-M02 / L2-M03 Boundary Correction Plan

## Audit baseline

- **FACT** — Repository: `https://github.com/HuyDang05/Data-Platform.git`.
- **FACT** — Audited branch: `main`.
- **FACT** — Local and `origin/main` commit at audit start: `4efd2d5b4ec4f1a43cd464135a5fca1d6a88ca21`.
- **FACT** — The only pre-correction worktree change was generated frontend build metadata: `frontend/management-web-app/tsconfig.app.tsbuildinfo`.
- **FACT** — Canonical design source: Google Doc `KLTN_Data platform`, tabs `Thiết kế chi tiết Layer 2` and `Quy trình phát triển layer 2`, document id `1rdn0h4DvEFpGz8LaisSaM_M2Ry1ietCNhWIXQPpkswo`.

## Source-of-truth findings

- **FACT** — The design names L2-M02 **Database, API & MCP Ingestion** and assigns PostgreSQL, MongoDB, REST/OpenAPI, and read-only MCP ingestion to it.
- **FACT** — The design routes structured/API/MCP sources to M02 and object/Drive/document MIME sources to M03.
- **FACT** — The design names L2-M03 **Document Content Extraction** and includes long-term text, mixed, and scanned PDF handling, conditional OCR, images, tables, forms/key-value structure, stable citations, and parser/OCR provenance.
- **FACT** — M02 produces `RawEnvelope`; M03 produces `ExtractedDocument`/`DocumentElement`; both converge at M04. Neither module assigns business meaning.
- **FACT** — The current repository has a single canonical M02 spec at `specs/007-l2-m02-nosql-ingestion` and a single implementation package at `src/data_platform/layer2/nosql_ingestion` whose names and command operation are MongoDB-specific.
- **FACT** — The current M02 implementation supports MongoDB only. PostgreSQL, REST/OpenAPI, and MCP readers are not implemented.
- **FACT** — The current M03 implementation supports published Google Drive assets for PDF, DOCX, and strict UTF-8 TXT only. OCR and other long-term branches are not implemented.
- **FACT** — M02 and M03 public contracts are repository-internal/DRAFT and all known consumers are in this repository. Existing database migration revision/table names and historical evidence are already published identifiers and must remain unchanged.

## Pre-change occurrence and impact inventory

- **FACT** — A `git grep` against baseline SHA found 84 tracked files containing at least one of
  `nosql_ingestion`, `NoSqlIngestion`, `NoSQL Ingestion`, `INGEST_MONGODB`, or the old spec path.
- **FACT** — Canonical/spec occurrences covered `.specify/memory/constitution.md`, `specs/README.md`,
  every active artifact under spec 007, M01 command schema/example, M04 plan/tasks, Layer 2 dependency
  graph and traceability.
- **FACT** — Runtime/import occurrences covered the complete M02 package, Layer 2 composition, M01
  snapshots/step contract, M04 upstream ports/readers, migration environment/revision imports, worker
  registration/tasks, architecture and contract-verification scripts.
- **FACT** — Test occurrences covered architecture fixtures/checks and M02 contract, unit, integration,
  security, performance, E2E checkpoint, shared fixture and M01 compatibility tests.
- **FACT** — The historical evidence occurrence is
  `integration/layer2/evidence/cp-l2-01-m02-nosql-ingestion-2026-10-26.md`; it is retained verbatim.
- **FACT** — M05 has no direct import of the M02 package. Its impact is behavioral through M04's
  normalized public artifacts, so M05 regression is required but no M05 semantic change is planned.
- **FACT** — Database objects use stable `m02_*` names and revision
  `l2m02_0001_nosql_ingestion`; those persisted identifiers are excluded from cosmetic renaming.

## Decisions

- **PROPOSED CHANGE** — Rename the single canonical M02 spec directory to `specs/007-l2-m02-database-api-mcp-ingestion` and the single code package to `src/data_platform/layer2/database_api_mcp_ingestion`; update active tests/imports/docs without creating a second implementation or compatibility package.
- **PROPOSED CHANGE** — Use provider-neutral M01 operation `INGEST_RECORDS`. Route by an explicit, deterministic source-data-family/provider capability matrix. Unknown or unimplemented routes fail closed; no default/`else` route may send data to M03.
- **PROPOSED CHANGE** — Introduce an explicit M02 capability registry with MongoDB `IMPLEMENTED`; PostgreSQL, REST/OpenAPI, and MCP `PLANNED_NOT_IMPLEMENTED`; return stable code `L2-M02-INGESTION-ROUTE-NOT-IMPLEMENTED` before credential resolution or provider I/O.
- **PROPOSED CHANGE** — Generalize `RawEnvelopeV1` with an explicit payload discriminator while preserving BSON losslessly and defining non-executable extension variants for future SQL row, REST item, and MCP result payloads.
- **PROPOSED CHANGE** — Introduce an explicit M03 capability registry that distinguishes the long-term module boundary from current executable support. Scanned/image-only PDF requiring OCR fails closed with `L2-M03-OCR-NOT-AVAILABLE`; it must not produce a successful empty extraction.
- **PROPOSED CHANGE** — Expose safe capability projections/reason messages for Layer 5 without mounting new provider runtimes or adding unsupported UI controls.
- **PROPOSED CHANGE** — Update M04/M05 consumers and regression tests so the corrected upstream contracts remain deterministic and traceable.
- **INFERENCE** — Because the affected contracts are DRAFT, internal, and fully discoverable in this repository, a direct canonical rename is safer than a permanent compatibility shim. Database revisions/table names and historical evidence remain intact and are annotated rather than renamed.

## Ordered execution

1. Capture baseline and source-of-truth evidence (complete).
2. Inventory every active and historical reference; classify identifiers that must remain stable.
3. Rename the canonical spec, package, and active test directories with history-preserving moves.
4. Correct M01 routing and public command examples with an explicit route matrix.
5. Add M02 capability model, neutral operation handling, fail-closed gate, and generalized raw payload contract.
6. Add M03 long-term/current capability model and OCR-required fail-closed behavior.
7. Update M04/M05 consumers, Layer 5 safe projections/localization, architecture checks, contract verification, and active documentation.
8. Add/adjust contract, unit, integration, architecture, security, and downstream regression tests.
9. Run targeted tests, full contract/architecture verification, Layer 2 suite, frontend lint/test/build where changed, and record reproducible evidence.

## Stable historical identifiers

- **FACT** — Keep migration revision identifiers, migration table names, and the historical evidence filename `cp-l2-01-m02-nosql-ingestion-2026-10-26.md` unchanged.
- **FACT** — Historical evidence may retain the old label as an observation of what was executed; add a correction note instead of rewriting history.

## Blockers

- **BLOCKER** — No persisted external consumer or production message stream is evidenced in the repository. If one is discovered during implementation, stop the breaking-contract action and replace the direct transition with an explicit versioned migration/compatibility decision.
- **BLOCKER** — PostgreSQL, REST/OpenAPI, MCP, OCR, image extraction, native Google documents, CSV, SharePoint, and S3 require new provider implementations and are deliberately not authorized by this correction. They remain capability entries marked not implemented.
