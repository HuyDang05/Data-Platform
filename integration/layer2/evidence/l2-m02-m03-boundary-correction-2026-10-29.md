# L2-M02/M03 Boundary Correction Evidence — 2026-10-29

## Baseline

- Branch: `main`
- Local HEAD and `origin/main`: `4efd2d5b4ec4f1a43cd464135a5fca1d6a88ca21`
- Source of truth reviewed: `KLTN_Data platform`, tabs `Thiết kế chi tiết Layer 2` and
  `Quy trình phát triển layer 2`.

## Correction and migration decision

- Canonical spec moved from `007-l2-m02-nosql-ingestion` to
  `007-l2-m02-database-api-mcp-ingestion`.
- Canonical code moved from `layer2.nosql_ingestion` to
  `layer2.database_api_mcp_ingestion`; all in-repository consumers moved in one change.
- Provider-specific operation `INGEST_MONGODB` became `INGEST_RECORDS`.
- Contracts are DRAFT/internal with no evidenced persisted external consumer, so no permanent
  compatibility package was added.
- Historical migration revision/file/table identifiers and prior checkpoint evidence were not
  renamed. Migration imports alone were updated to the canonical package.

## Implemented capability

- MongoDB Atlas remains the only executable M02 route and retains typed/lossless BSON,
  deterministic checksum/identity, cursor/checkpoint, drift and provenance behavior.
- Published Google Drive uploaded text PDF, DOCX and strict UTF-8 TXT remain the executable M03
  paths.
- Explicit M01 route matrix and M02 defense-in-depth capability gate are active.
- M02 and M03 capability registries plus an L5-safe API projection and Vietnamese reason
  localization are present.

## Planned/unsupported capability

- PostgreSQL, REST/OpenAPI and MCP: `PLANNED_NOT_IMPLEMENTED`, reason
  `L2-M02-INGESTION-ROUTE-NOT-IMPLEMENTED` before session or provider I/O.
- Scanned/image-only or mixed PDF requiring OCR: `PLANNED_NOT_IMPLEMENTED`, reason
  `L2-M03-OCR-NOT-AVAILABLE`, no complete/empty-success artifact.
- Image extraction, Google-native documents, CSV, SharePoint and S3 remain planned. Unknown
  binary input is unsupported.

## Verification

- `python scripts/verify_contracts.py` — PASS.
- `python scripts/check_architecture.py` — PASS.
- Layer 2 suite with isolated base temp — `271 passed, 3 skipped`.
- Complete repository Python suite — `768 passed, 3 skipped`.
- New capability/routing/OCR/projection target — `13 passed`.
- Management Web App targeted localization test — PASS.
- Management Web App lint — PASS.
- Management Web App production build — PASS (existing bundle-size advisory only).
- Full Management Web App suite — 21 passed, 5 failed on the final run: one pre-existing
  dependency-pin assertion and four unrelated 5-second UI timeouts. The newly added localization test,
  lint and typechecked production build pass; no failure points to the Layer 2 correction.
- Active import/reference scan across `src`, `tests`, `specs`, `scripts`, `integration` and
  `migrations` — zero canonical references to the old package/spec/operation, excluding preserved
  historical evidence and migration filename/revision identity.

## Downstream regression

- The complete Layer 2 run includes M01, M02, M03, M04 and M05 contract/unit/integration paths and
  passed. M04 imports the renamed public M02 package and still consumes BSON and M03 document
  artifacts. M05 behavior is unchanged and passes through the same full run.

## Remaining risks

- The global Layer 2 runtime remains intentionally capability-gated/unmounted as before; this
  correction does not claim production readiness.
- Future payload kinds are contract descriptors only. M04 must reject them until a versioned
  normalization policy and real provider reader are delivered.
- No live PostgreSQL/REST/MCP/OCR acceptance evidence exists, by design.
- The repository's configured `.tmp` pytest directory is permission-restricted in this workspace;
  verification used an explicit isolated `--basetemp`.
