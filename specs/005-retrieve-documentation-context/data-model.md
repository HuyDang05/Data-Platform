# Data Model — F004 Retrieve Documentation Context

**Owner**: `data_platform.layer1` (module L1-M06)

**Operational schema**: `layer1_catalog`

**Migration namespace**: `public.alembic_version_layer1`, new head
`f004_0004_documentation_context`, revises `f003_0003_rest_mcp_capabilities`

**External systems**: Document bytes remain in the existing object store. F004 stores
references, checksums, parsed structure, chunks and index snapshots only.

F004 does not add RegisteredSource types, does not create FILE/DOCUMENT assets, and does not
replace F001–F003 canonical assets. Target assets for retrieval stay TABLE/VIEW/
API_OPERATION (and later MCP) rows already in the catalog.

## 1. Aggregate Overview

```text
Existing:
  RegisteredSource (PDF_COLLECTION, …)
  DataAsset (PDF_DOCUMENT) ── MetadataVersion (checksum, MIME, object ref, ACL/tenant)
  DataAsset (TABLE | API_OPERATION | …)     # retrieval target
  OperationRun (INDEX_DOCUMENT)

M06:
  IndexingPolicy
  DocumentIndex ── DocumentVersion ── ParsedDocument ── ParsedBlock[]
                 └── IndexSnapshot ── DocumentChunk[] (ACTIVE | SUPERSEDED | TOMBSTONED)
  RetrievalPolicy
  RetrievalRun ── ContextPackage ── EvidenceReference[]
  AccessDecision (ephemeral, audited as counts)
```

## 2. Shared OperationRun Extension

Existing identity, state machine, dispatch, deadline, correlation and tenant constraints
remain. Closed operation-type check expands:

| Field | F004 rule |
| --- | --- |
| `operation_type` | Existing `connection_test`, `discovery` plus `index_document` |
| `source_id` | File/PDF source that owns the document asset |
| `configuration_version` | Pinned source configuration used to resolve content access |
| `scope_version` | Null for index (not a discovery scope) |
| `request_fingerprint` | Hash of document asset id/version, content checksum, indexing policy version |

Index result (when succeeded) is an `INDEX_DOCUMENT` result document, not a discovery
snapshot. Failed/cancelled/timed-out index runs MUST NOT publish a current IndexSnapshot.

Retrieval is **not** stored as `OperationRun`.

## 3. IndexingPolicy

Versioned, immutable JSON document.

```text
policy_id
policy_version = "indexing-policy-f004-v1"
parser_profiles_allowed[] = parser.pdf-text-pypdf.v1 | parser.docx-python-docx.v1
                             | parser.markdown-txt.v1
chunker_profile = chunker.structure-f004.v1
target_chunk_tokens = 400–800
overlap_tokens = 80
max_file_bytes, max_pages, max_parse_seconds   # finite PoC budgets, configurable
lexical_index = POSTGRES_FTS_SIMPLE
semantic_index = DISABLED                      # P1
```

Same content checksum + same effective policy → reuse DocumentVersion and chunks.

## 4. RetrievalPolicy

```text
policy_version = "retrieval-policy-f004-v1"
fusion_profile = retrieval.fusion-f004.v1
default_top_k = 8
max_top_k = 20
min_score = 0.45
max_chunks_per_document = 3
max_expansion_terms = 20
role_boosts:
  structure_query → DATA_DICTIONARY, ERD
  process_query → SRS, SOP
  api_query → API_SPEC
allow_llm_expansion = false
```

## 5. DocumentIndex

One row per Document Asset (existing `PDF_DOCUMENT` / file asset) per tenant.

| Field | Rule |
| --- | --- |
| `tenant_id`, `source_id`, `document_asset_id` | Must match existing asset |
| `document_role` | Controlled enum; default `OTHER` |
| `state` | `REGISTERED` → `PARSING` → `INDEXING` → `INDEXED` \| `PARTIAL` \| `FAILED`; later `SUPERSEDED` / `ARCHIVED` |
| `current_document_version_id` | Pointer only after successful publish |
| `current_index_snapshot_id` | Pointer only after successful publish |
| `last_index_run_id` | Last effective INDEX_DOCUMENT run |

`INDEXED` is allowed only when `current_index_snapshot_id` points to a published snapshot.

## 6. DocumentVersion

Represents one content+policy interpretation of a document.

| Field | Rule |
| --- | --- |
| `id` | UUID, immutable |
| `document_asset_id`, `asset_version_number` | Existing catalog pointers |
| `content_checksum` | SHA-256 of object bytes |
| `mime_type` | Declared/detected; mismatch fails before parse |
| `indexing_policy_version` | Pinned |
| `parser_profile` | Actual profile used |
| `logical_identity` | Unique `(tenant_id, document_asset_id, content_checksum, indexing_policy_version)` |

Filename change with the same checksum MUST NOT create a new DocumentVersion.

## 7. ParsedDocument / ParsedBlock

Stored as a content-addressed artifact reference plus relational blocks for citation.

**ParsedBlock**

| Field | Rule |
| --- | --- |
| `block_id` | Stable within document version |
| `ordinal` | Document order |
| `kind` | `HEADING` \| `PARAGRAPH` \| `LIST_ITEM` \| `TABLE` \| `CODE` \| `KEY_VALUE` \| `OTHER` |
| `heading_path` | Tuple of heading texts; empty if unknown |
| `page_start`, `page_end` | Required for PDF when known; both null for DOCX/Markdown |
| `structured_path` | Optional; P2 formats |
| `table_id`, `row_start`, `row_end` | Table chunks |
| `text` | Untrusted data |
| `text_checksum` | SHA-256 |
| `noise` | Optional header/footer flag |

Encrypted input produces no ParsedDocument and no blocks.

## 8. DocumentChunk

| Field | Rule |
| --- | --- |
| `chunk_id` | UUID |
| `fingerprint` | SHA-256 canonical identity (see research) |
| `tenant_id` | Inherited |
| `document_version_id`, `source_asset_id`, `source_asset_version` | Provenance |
| `snapshot_id` | Index snapshot membership |
| `position` | Order in snapshot |
| `heading_path`, page range or structured location | Format-specific; no fake pages |
| `text` or `content_ref` | Body used for retrieval |
| `content_checksum` | SHA-256 of chunk text |
| `parser_profile`, `chunker_profile` | Pinned |
| `acl_sensitivity` | Inherited labels |
| `evidence_quality` | `NATIVE_TEXT` in P1 |
| `state` | `ACTIVE` \| `SUPERSEDED` \| `TOMBSTONED` |

Uniqueness: `(document_version_id, fingerprint)` within a snapshot. Rerun reuse MUST NOT
insert duplicates.

Lexical payload: `search_vector` (`tsvector`, config `simple`) plus `exact_terms[]` extracted
from token-like identifiers (keep `.` `_` `-` inside terms).

## 9. IndexSnapshot

| Field | Rule |
| --- | --- |
| `id` | UUID |
| `document_version_id` | One snapshot per successful publish of that version+policy |
| `state` | `BUILDING` → `PUBLISHED` \| `ABANDONED` |
| `chunk_count`, `warning_count` | Counters |
| `lexical_profile` | `lexical.postgres-fts-simple.v1` |
| `semantic_profile` | `embedding.disabled.v1` in P1 |
| `published_at` | Set atomically with DocumentIndex pointer update |

Publication is one transaction: insert chunks, FTS vectors, mark snapshot `PUBLISHED`, point
DocumentIndex current pointers, mark previous snapshot chunks `SUPERSEDED`. If any step
fails, previous current snapshot remains queryable.

## 10. RetrievalQuery / RetrievalRun

**RetrievalQuery** (value object, persisted on the run)

| Field | Rule |
| --- | --- |
| `target_asset_id`, `target_asset_version` | Required; no implicit latest |
| `user_query` | Optional string |
| `derived_terms[]` | From canonical metadata (name, FQN, fields, path, operationId, aliases) |
| `expanded_terms[]` | Each `{term, origin}` |
| `fingerprint` | SHA-256 of canonical query+policy+snapshot set |

Secrets and unmasked credential-like values MUST NOT enter terms.

**RetrievalRun**

| Field | Rule |
| --- | --- |
| `retrieval_id` | UUID |
| `tenant_id`, `principal_id` | Authorized actor |
| `target_asset_id`, `target_asset_version` | |
| `retrieval_policy_version` | |
| `index_snapshot_set` | Snapshots considered (published, tenant-visible) |
| `retrieval_method` | `HYBRID` \| `LEXICAL_ONLY` |
| `status` | `SUCCEEDED` \| `NO_RESULT` \| `PARTIAL` \| `ACCESS_FILTERED` \| `FAILED` |
| `access_filtered_count` | Integer; no hidden titles |
| `context_package_id` | |

## 11. ContextPackage / EvidenceReference

Handoff contract to F005. Schema version `4.0`. MUST NOT contain classification proposal
fields.

**ContextPackage**

| Field | Rule |
| --- | --- |
| `context_package_id` | UUID |
| `schema_version` | `4.0` |
| `producer` | `data-platform-api` |
| `tenant_id` | |
| `retrieval_id` | |
| `target_asset_id`, `target_asset_version` | |
| `query_fingerprint` | |
| `original_terms`, `derived_terms`, `expanded_terms` | |
| `retrieval_policy_version` | |
| `retrieval_method` | Actual method |
| `result_status` | Same as run status |
| `evidence[]` | Ranked |
| `scores` | `{fused, lexical, semantic?}` |
| `access_filtered_count` | |
| `warnings[]` | e.g. semantic unavailable |
| `created_at` | timezone-aware UTC |

**EvidenceReference** (immutable)

| Field | Rule |
| --- | --- |
| `evidence_id`, `chunk_id` | |
| `document_id` (asset id), `document_version_id` | |
| `source_asset_id`, `source_asset_version` | Same document asset |
| `document_title`, `document_role` | Only if authorized |
| `location` | Discriminated: PDF page/range; DOCX/MD heading+block; never fake page |
| `content_checksum` | |
| `excerpt` | Masked/safe, bounded length |
| `retrieval_score`, `retrieval_method` | |
| `evidence_quality` | |
| `index_snapshot_id`, `retrieval_id` | |

`NO_RESULT` packages have `evidence = []`. Unauthorized chunks never appear.

## 12. State Transitions

### DocumentIndex

```text
REGISTERED --start parse--> PARSING --ok--> INDEXING --publish--> INDEXED
PARSING --blocked/fail--> FAILED
INDEXING --partial budget--> PARTIAL          # not searchable as complete
INDEXED --new version published--> SUPERSEDED (old version)
INDEXED --failed reindex--> INDEXED           # pointer unchanged
```

### Chunk

```text
ACTIVE --new snapshot published--> SUPERSEDED
ACTIVE --document archived--> TOMBSTONED
```

Default retrieval reads only `ACTIVE` chunks on `PUBLISHED` snapshots that are current for
their document.

### RetrievalRun

Created in a terminal status in P1 (sync path). `FAILED` is for contract/auth/dependency
errors, not for empty evidence (`NO_RESULT` / `ACCESS_FILTERED`).

## 13. Validation Rules

- Document asset must exist in tenant; MIME in P1 allowlist:
  `application/pdf`,
  `application/vnd.openxmlformats-officedocument.wordprocessingml.document`,
  `text/markdown`, `text/plain`.
- Content checksum must match object bytes before parse.
- PDF page numbers 1-based; omit rather than invent.
- Expansion term count ≤ 20.
- `min_score` inclusive (0.45 counts).
- Score below threshold excluded; never lower threshold to fill top-k.
- Exact identifier terms are preserved even when expansion is applied.
- Prompt-like text is stored and searchable as data only.

## 14. Relationships to Existing Catalog

| Existing entity | F004 use |
| --- | --- |
| `PDF_DOCUMENT` DataAsset | Index input; Evidence document_id |
| File object reference + checksum | Bytes to parse |
| TABLE / VIEW / API_OPERATION DataAsset + MetadataVersion | Retrieval target |
| OperationRun | Index jobs only |
| Source tenant/ACL | Inherited by chunks |

## 15. Persistence Notes

- New tables live in `layer1_catalog` with `tenant_id` on every row.
- GIN index on `search_vector`; btree on exact_terms.
- Do not store full document bytes in PostgreSQL or in queue messages.
- Logs/audit reference IDs and counts only.
