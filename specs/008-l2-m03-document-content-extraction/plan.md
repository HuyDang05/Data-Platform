# Implementation Plan: L2-M03 — Document Content Extraction

**Branch**: `008-l2-m03-document-content-extraction` | **Date**: 2026-10-27 | **Spec**: [spec.md](spec.md)

## Summary

Build L2-M03 as the sole owner of deterministic extraction for reviewed Google Drive PDF, DOCX
and TXT files. M03 consumes M01 `EXTRACT_DOCUMENT` commands, reads bytes only through a new Layer
1 file-reader v2 attestation boundary, materializes one checksum-verified immutable raw spool,
routes to a pinned isolated parser, and durably records page/part/block checkpoints. Parser-unit
results remain internal until a terminal transaction seals a `COMPLETE` document version and one
reference-only extraction artifact for M01/M04.

M03 preserves exact text and structural facts; M04 owns normalization and M06 owns semantic
interpretation. No M03 path invokes an LLM, executes document text, writes Layer 3 production
storage, or publishes partial documents in the MVP.

## Constitution check

### Pre-design gate

- [x] One owning module and no feature-first package: behavior/state lives under
  `layer2/document_extraction`; Layer 1 changes remain Layer 1-owned.
- [x] Versioned contract precedes implementation: M03 schemas and Layer 1 file-reader v2 block
  runtime work.
- [x] Domain remains framework-free: parser, SQL, broker, Google and filesystem details remain
  behind ports.
- [x] Cross-module access uses public contracts only: M01 command/status, Layer 1 reader v2 and M03
  reader contracts are the only crossings.
- [x] Data/migration ownership is explicit: `layer2_processing.m03_*`, revision `l2m03_0001` after
  `l2m02_0001`; no cross-module foreign keys/writes.
- [x] Secrets, tenant scope, retries and audit are designed: current authorization per read,
  tenant-first keys, bounded retry/deadline and body-free logs/status/evidence.
- [x] Verification and evidence gates are defined: contract, unit, architecture, integration,
  security, bounded-performance, live Drive and CP-L2-01/02 boundary evidence.

No constitutional exception is required. A Layer 1 ADR records the parallel file-reader v2 and
its compatibility window.

### Post-design gate

- [x] Strict schemas/examples and prohibited-body boundaries precede implementation tasks.
- [x] Unit output stays private until terminal seal; every mutable record/content object has one
  M03 owner.
- [x] Current-reference checks, immutable attestation, fencing, checksums and atomic checkpoints
  appear in contracts and persistence design.
- [x] Parser isolation/bounds cover PDF amplification, DOCX ZIP/XML hazards and TXT encoding.
- [x] Local evidence, live-provider evidence and CP-L2 checkpoint claims remain distinct.

## Technical context

**Runtime/dependencies**: Python `3.12.11`; existing Pydantic `2.13.5`, SQLAlchemy `2.0.52`,
Alembic `1.19.2`, Celery `5.6.3`, Google Drive client `2.187.0`; add pinned `pypdf==6.21.2` and
`python-docx==1.2.0`. Use Python `zipfile` for DOCX preflight and child-process watchdogs for
parser isolation. No charset detector and no LLM dependency.

**Storage/migration namespace**: PostgreSQL `layer2_processing.m03_*`, planned head
`l2m03_0001`; M03-owned content-addressed raw spool/element store behind ports. The local content
adapter is development checkpoint infrastructure, not production Layer 3.

**External systems**: M01 `ProcessingStepCommandV1`/`ProcessingStepStatusV1`; Layer 1
`PublishedFileAssetReaderV2` backed by Google Drive and authoritative publication lookup; M04
consumes sealed pages through `DocumentExtractionBatchReaderV1`.

**Performance budgets**: 100 MiB raw file; 4 MiB Drive ranges; 10,000 PDF pages; 1,000,000
paragraph/blocks and 1,000,000 table cells; 512 MiB DOCX expanded total, 100:1 ratio, 10,000
entries and path depth 16; 64 MiB decoded PDF stream/page; unit/read pages max 500 elements or
8 MiB canonical bytes; 30 seconds per parser unit and M01 deadline as whole-file hard limit.

**Compatibility strategy**: preserve Layer 1 v1 unchanged; add file-specific v2 request,
descriptor, handle, chunk and current-authorizer. M03 accepts only v2. M03 starts strict `1.0`;
identity/checksum, reading order, locator, text, visibility or checkpoint changes require a new
major. Optional provenance additions require a registered minor and shared fixtures.

## Concrete structure

```text
src/data_platform/layer1/
├── contracts/v2/file_asset_read.py
└── connector_adapters/infrastructure/{asset_readers,current_asset_authorization}.py

src/data_platform/layer2/document_extraction/
├── domain/{bindings,canonicalization,citations,documents,errors,identifiers,policy,sessions,checkpoints}.py
├── application/
│   ├── commands/{consume_step,materialize_file,extract_next_unit,seal_document,recover_extraction}.py
│   ├── queries/read_extraction_page.py
│   └── {authorization,models,status}.py
├── ports/{file_reader,parsers,persistence,content,messaging,runtime,audit}.py
├── public/v1/{documents,citations,checkpoints,reader,registry}.py
├── infrastructure/
│   ├── parsers/{pdf,docx,text,process_runner}.py
│   ├── content/local.py
│   ├── db/{models,repositories,unit_of_work}.py
│   ├── messaging/
│   └── {layer1_reader,policy_catalog,recovery}.py
├── workers/
└── composition.py

migrations/layer2/versions/l2m03_0001_document_extraction.py
tests/layer1/contract/                             # file-reader v2 owner compatibility
tests/layer2/{contract,unit,integration,security,performance}/document_extraction/
tests/layer2/e2e/checkpoints/                     # CP-L2-01 M03 + CP-L2-02 boundary
specs/008-l2-m03-document-content-extraction/
integration/layer2/evidence/
```

Layer 1 paths are an owner-contract prerequisite, not M03-owned runtime code.

## Design artifacts

- [research.md](research.md): parser, contract, canonicalization, isolation and visibility choices.
- [data-model.md](data-model.md): aggregates, tables, states, commit and retention rules.
- [contracts/](contracts/): strict Draft 2020-12 M03 schemas/examples.
- [quickstart.md](quickstart.md): reproducible local/live validation.
- [traceability.md](traceability.md): requirement → planned code → test → evidence.

## Delivery sequence

1. Layer 1 ADR and file-reader v2 owner contract/current authorization, Drive `modifiedTime`,
   mandatory MD5 and v1 regression.
2. M03 schemas/runtime contract parity and shared M01/M04 fixtures.
3. Framework-free policy, bindings, canonical identities, locators, sessions and checkpoints.
4. Command dedupe, materialization, unit extraction, terminal seal, complete-only reader, recovery
   and status ports/use cases.
5. Forward `l2m03_0001`, tenant-first repositories, immutable content staging and atomic
   unit-checkpoint/root-outbox transactions.
6. Layer 1 v2, strict TXT, DOCX preflight/parser, PDF, isolated runner, messaging and recovery
   adapters.
7. Explicit worker/composition registration; production activation remains evidence-gated.
8. Contract/unit/migration/crash/security/resource/architecture/local/live/boundary verification.
9. Exact evidence and honest CP-L2-01/02 registry updates.

Mandatory order: Contract → Domain → Application/Ports → Infrastructure/Adapters → Worker/Surface
→ Tests → Evidence.

## Key implementation decisions

### Immutable materialization

Download ordered 4 MiB ranges to a bounded spool, revalidate descriptor on every call and compute
full SHA-256. Only a sealed `RawFileReceipt` may route to a parser. The spool supports random
access/restart but is not a Layer 3 artifact.

### Parser routing and isolation

- PDF: `%PDF-`, structure and encryption checks; `pypdf==6.21.2`; page units; no OCR or invented
  table/heading semantics.
- DOCX: ZIP plus required OOXML parts; entry/path/ratio/XML/relationship preflight;
  `python-docx==1.2.0`; main body only; document-order blocks and row-major cells.
- TXT: NUL/control guard and strict UTF-8/BOM; original byte/line/paragraph positions; no guess.

Each runs in a child process without network/tool/shell capability. The parent accepts only a
bounded complete frame, terminates timeout/crash workers and atomically commits receipt/checkpoint.

### Canonicalization and visibility

`L2-M03-CANONICAL-JSON-V1` uses UTF-8, sorted keys, compact separators, significant arrays, exact
Unicode/text/whitespace, canonical UTC `Z`, omitted unobserved fields and fixed-point coordinates.
Timestamps, attempts and workers do not enter semantic identity.

Durable units remain M03-private. The M04 reader requires a sealed `DocumentVersionV1`, committed
root and exact artifact checksum; otherwise it returns non-disclosing not-found.

## Risks and rollback

| Risk | Mitigation / blocking gate |
| --- | --- |
| v1 lacks modified time/current authorization | Add parallel file-reader v2 first; M03 refuses v1/missing authorizer |
| Parser upgrade changes output | Exact pin/config, golden diff and new policy/version before activation |
| Malicious PDF expands streams | File/page decoded bounds, watchdog, bounded frames and telemetry |
| DOCX ZIP/XML attack | Preflight entries/paths/ratios/relationships/DTD; never extract to arbitrary paths |
| Crash exposes partial output | Private unit receipts; terminal seal/root gates public read |
| Duplicate/checkpoint race | Tenant semantic keys, fence/revision CAS and atomic transactions |
| File changes during read/resume | Current authorizer and immutable digest on every read |
| Body/credential leak | Body-free status/evidence/index, content-only payload store and canaries |
| Local store mistaken for production | Production composition forbids it; evidence names scope |

Rollback disables M03 consumption/new reads, drains or expires leases, preserves sealed history
and uses forward corrective migrations. Never drop state, reset checkpoints, overwrite document
versions, fall back to reader v1 or silently change parser defaults.
