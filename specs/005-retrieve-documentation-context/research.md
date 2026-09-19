# Research — F004 Retrieve Documentation Context

**Feature**: [F004 specification](./spec.md)

**Date**: 2026-09-19

**Status**: Complete — no unresolved technical clarifications

## 1. Existing Layer 1 Baseline

### Decision

Keep Source Registry, File/Document `PDF_DOCUMENT` assets, canonical DataAsset/AssetVersion,
async `OperationRun`, object-store content references, tenant/principal, audit and queue
reference-only messages. Add M06-owned index/retrieval aggregates in `layer1_catalog`. Do not
create a second source, file, run or asset catalog.

Public HTTP for this feature is **`/api/v4`**. `/api/v1`, `/api/v2` and `/api/v3` stay
byte/shape compatible. Queue **`Layer1OperationTaskV1`** stays unchanged for
`connection_test`/`discovery`. Indexing uses a sibling **`Layer1OperationTaskV2`**.

### Rationale

v3 operation enums are closed to `connection_test` and `discovery`, and v3 results are closed
to connection-test and discovery snapshots. Indexing and ContextPackage cannot be expressed
without breaking F003 contracts. F002 already stores content checksum, MIME, object reference
and validation status; F004 must read those assets, not re-register files.

### Alternatives Considered

- **Reuse `discovery` for indexing**: rejected; it would mix catalog publication with document
  parse/index and break F001–F003 snapshot semantics.
- **Mutate v3 enums in place**: rejected by existing exact-contract tests.
- **M06 tables in a new service or Layer 3 store for P1**: rejected; constitution wants
  modular monolith and smallest slice. Layer 3 vector platform is out of scope for F004 P1.

## 2. Delivery Sequence

### Decision

One feature, three implementation slices:

1. Shared v4 contracts, M06 domain entities, migration, ports.
2. **F004A Index Document**: parse P1 formats, structure-aware chunking, lexical index,
   atomic snapshot publication.
3. **F004B Retrieve Context**: asset-derived query, controlled expansion, hybrid-capable
   ranking with lexical default, ContextPackage/citation, ACL filter.

Each subflow has an independent gold fixture path. Both share DocumentVersion, chunk identity,
IndexSnapshot and citation contracts.

### Rationale

Index is the producer; retrieve is the consumer. Shipping F004A first yields a demoable
`INDEXED` document. F004B can be tested against frozen snapshots. Splitting into two git
features would duplicate contracts.

### Alternatives Considered

- **Retrieve first with fake chunks**: rejected; citations would not be real.
- **Hybrid embedding before lexical**: rejected; exact identifiers (`ma_nv`, FQN) are the
  primary demo and do not need embeddings.

## 3. Parser Stack (P1)

### Decision

Pin parsers in infrastructure adapters behind a `DocumentParser` port:

| Format | Adapter | Pin |
| --- | --- | --- |
| PDF text | existing `pypdf==6.18.1` extract_text per page | already in F002 |
| DOCX | `python-docx==1.2.0` paragraphs, tables, heading styles | new runtime dep |
| Markdown/TXT | first-party structure walker (ATX headings, lists, fenced blocks, paragraphs) | no extra library |

Parser profile IDs (never `latest`):

- `parser.pdf-text-pypdf.v1`
- `parser.docx-python-docx.v1`
- `parser.markdown-txt.v1`

Encrypted PDF maps to existing F002 `ValidationStatus.ENCRYPTED` → `PARSE_BLOCKED`.
No password attempts. Scanned/OCR, CSV/JSON/YAML/OpenAPI parsers are P2 ports only.

### Rationale

`pypdf` is already used for F002 inspection; extending it to page-level text keeps one PDF
stack. `python-docx` 1.2.0 supports Python 3.12 and exposes heading styles and tables needed
for citations. Markdown does not need a full CommonMark implementation for gold fixtures.

### Alternatives Considered

- **Docling/Tika/unstructured**: rejected for P1 (heavy native deps, harder pinning, not
  needed for three gold files).
- **OCR (Tesseract)**: spec P2; would block speed-focused delivery.
- **Replace pypdf with pdfminer/pymupdf**: extra dependency without F002 reuse.

## 4. Chunking

### Decision

Domain `StructureAwareChunker` owned by Layer 1, profile
`chunker.structure-f004.v1`:

- Prefer heading/section, then paragraph/list, then table, then page, then size limit.
- Target 400–800 tokens; default overlap 80 tokens (policy fields, not hardcoded call sites).
- Token estimate: whitespace/punctuation split; good enough for policy budgets, not a
  vendor tokenizer.
- Tables keep header text on every continuation chunk; citation carries table path + row
  range.
- PDF citations use 1-based page numbers from `pypdf` page index + 1.
- DOCX/Markdown citations use heading path + block ordinal; never synthesize page numbers.
- Chunk fingerprint: SHA-256 over canonical JSON of
  `[document_version_id, location, text_checksum, chunker_profile, overlap_policy]`.

### Rationale

Chunking is a business rule (structure preservation, stable identity). It must not live in
the parser library. A simple token heuristic avoids tying identity to a model tokenizer.

### Alternatives Considered

- **LangChain / LlamaIndex splitters**: rejected; they pull LLM stacks and unstable defaults.
- **Fixed character windows only**: rejected by FR-CHUNK-001.

## 5. Lexical and Semantic Index

### Decision

**P1 searchable index is PostgreSQL full-text search** in `layer1_catalog` (`simple` config
so identifiers with underscore/dot remain tokens). Each ACTIVE chunk in a published snapshot
has a `tsvector` over chunk text plus an exact-term side table for identifiers
(table/column/FQN/`operationId`/path) using literal equality.

Semantic index is a **port** (`EmbeddingIndex`) with:

- default adapter `embedding.disabled.v1` → retrieval_method `LEXICAL_ONLY`;
- no call to external embedding APIs in P1;
- no pgvector / sentence-transformers dependency in this slice.

Hybrid fusion (`retrieval.fusion-f004.v1`) is implemented so a later local embedding adapter
can contribute a component score without changing ContextPackage shape. Gold semantic query
(“điều kiện đổi trả”) is expected to hit lexical overlap on Fixture B in P1.

### Rationale

Exact technical identifiers are the core demo. External embeddings conflict with
`EMBEDDING_BLOCKED_BY_POLICY` and slow the slice. Constitution lists pgvector for Layer 3,
not as a prerequisite for M06 P1.

### Alternatives Considered

- **pgvector + local MiniLM in Layer 1 P1**: viable later; extra native/model artifacts
  delay product output.
- **OpenAI/remote embeddings**: rejected for P1 (network, cost, sensitive-content policy).
- **Elasticsearch/OpenSearch**: new platform, violates smallest slice.

## 6. Operation and API Shape

### Decision

**F004A Index Document** is an asynchronous `OperationType.INDEX_DOCUMENT` on the existing
operation state machine (queued → starting → running → succeeded/failed/cancelled/…).
`OperationRun.source_id` is the File/PDF source that owns the Document Asset. Queue payload
is `Layer1OperationTaskV2`: IDs, versions, policy version, checksums, deadline — never file
bytes.

**F004B Retrieve Context** is a **synchronous** application use case
`POST /api/v4/context/retrieve` that persists `RetrievalRun` + `ContextPackage` and returns
the package. It is not an `OperationRun` because it is not a long job (spec target: interactive
retrieval on a pre-indexed corpus). Timeout/retry inherit the HTTP/platform defaults; F004
does not add a new retry matrix.

Idempotency:

- Index: `(tenant, document_asset_id, document_asset_version, indexing_policy_version,
  content_checksum, idempotency_key)` → one effective run; same checksum+policy reuses
  artifacts.
- Retrieve: same query fingerprint + snapshot + policy MAY reuse a stored package for
  audit/reproducibility; default POST still records a new retrieval_id with identical
  ranking when inputs are deterministic.

### Rationale

Constitution XI requires long parse/index off the HTTP request. Retrieval after index is a
read+rank of already stored chunks; forcing Celery would add latency without correctness.

### Alternatives Considered

- **Async retrieve**: rejected for P1 UX and for gold Hit@3 loops.
- **Index inside the discovery worker without a new operation type**: rejected (see §1).

## 7. Access Control

### Decision

Reuse existing tenant header + bearer principal. Chunks inherit `tenant_id` and the source
document asset’s visibility. Before assembling ContextPackage, drop chunks whose document
asset is not readable by the principal. Cross-tenant asset IDs return the existing not-found
concealment. No new IAM, residency, or live ACL-propagation engine.

Document role (`DATA_DICTIONARY`, `SOP`, …) is optional metadata on the document asset or
index request; default `OTHER`. It is not LLM-inferred.

### Rationale

Spec asked to shrink security hardening. Filter-before-return and tenant isolation are
product rules, not a new control plane.

### Alternatives Considered

- **Per-chunk ACL documents**: unnecessary while chunks never outlive the parent asset ACL.
- **Skip ACL in P1**: rejected; gold query 6 and US6 require it.

## 8. Untrusted Document Content

### Decision

Parser stores document text as data. No tool execution, no policy mutation from chunk text.
API/HTML rendering of excerpts uses plain text (no Markdown execution). Logs store counts and
IDs, never raw chunk text.

### Alternatives Considered

- **LLM guardrails**: out of scope; F004 does not call an LLM.

## 9. Compatibility and Migration

### Decision

Alembic revision `f004_0004_documentation_context` revises F003 head
`f003_0003_rest_mcp_capabilities`. Expand operation_type checks to include `index_document`.
Add M06 tables. Do not rewrite asset IDs, F002 checksums or F003 fingerprints.

`docs/version-matrix.md` must pin `python-docx==1.2.0`, parser/chunker/index/retrieval
profile IDs, and API schema `4.0`.

### Alternatives Considered

- **JSON blobs only, no tables**: harder to FTS and cite; rejected.
- **Store chunks as new DataAssets**: spec forbids a parallel asset model for indexed files.
