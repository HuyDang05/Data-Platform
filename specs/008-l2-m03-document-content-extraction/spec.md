# Module Specification: L2-M03 — Document Content Extraction

**Status**: DRAFT  
**Owner**: L2-M03 Document Content Extraction  
**Boundary**: Layer 2 / module M03  
**Date**: 2026-10-27

> Architecture correction (2026-10-29): published Google Drive uploaded
> PDF/DOCX/strict UTF-8 TXT are the current executable wave, not M03's complete boundary.

## Long-term boundary and current capability status

M03 owns text-layer, mixed and scanned PDFs; conditional OCR; image regions;
reading order; headings/lists/paragraphs; tables/cells; forms/key-value structure;
stable page/span/cell/bounding-box citations; and parser/OCR provenance. These are
capability increments inside M03, not separate modules.

Current 'IMPLEMENTED' capabilities are published Drive uploaded PDF with
extractable text, DOCX, and strict UTF-8 TXT. Scanned/image-only PDF and mixed OCR
are 'PLANNED_NOT_IMPLEMENTED' and fail closed with 'L2-M03-OCR-NOT-AVAILABLE'.
Image extraction, Google-native documents, CSV, SharePoint, and S3 are planned and
are not acceptance claims for this wave.

- **L2-M03-BR30**: A valid PDF with pages but no extractable text MUST be classified
  as requiring OCR and MUST NOT produce a successful empty extraction.
- **L2-M03-BR31**: Public capability metadata MUST distinguish the long-term M03
  boundary from currently executable provider/format combinations.
- **L2-M03-AC21**: A scanned/image-only PDF returns 'L2-M03-OCR-NOT-AVAILABLE',
  produces no complete artifact, and performs no LLM or tool call.
- **L2-M03-AC22**: Current PDF/DOCX/TXT fixtures retain deterministic versions,
  citations, checksums and parser provenance.
- **L2-M03-NFR11**: Detection and routing are deterministic and fail closed.

## Purpose and outcomes

L2-M03 owns deterministic extraction of structural document content from immutable, published
Google Drive assets. The MVP accepts only PDF, DOCX and TXT files dispatched by L2-M01, verifies
that the bytes still match the exact Layer 1 manifest binding, and emits immutable
`DocumentVersionV1`, ordered `DocumentElementV1` records and `CitationLocatorV1` locators with
complete parser provenance.

The observable outcome is a replayable, citation-stable document representation that L2-M04 can
normalize and that downstream consumers, including L2-M06, can trace back to the exact source
file version and parser policy. M03 extracts structure and text only. It does not infer entities,
relations, intent, sentiment, business labels or any other business meaning, and it does not call
an LLM.

## User scenarios and testing

### US-01 — Verify and extract one published file (Priority P1)

An authorized processing run receives an `EXTRACT_DOCUMENT` command for a published Google Drive
PDF, DOCX or TXT asset. M03 validates the complete handoff, proves immutable file identity, routes
the file to the deterministic parser selected by validated MIME/signature evidence, and publishes
one immutable document version plus ordered elements and citations.

**Independent test**: Use one golden fixture per supported format and assert exact source binding,
document identity, element order, citation locations, raw checksum and parser provenance without
accessing Layer 1 private state.

**Acceptance scenarios**:

1. **Given** a valid published PDF whose current metadata and bytes match the manifest, **when**
   M03 processes it, **then** every extracted text/table element has stable page-aware citation
   data when the parser observes a page.
2. **Given** a valid published DOCX, **when** M03 processes it, **then** paragraph, heading,
   table/cell and package-part locations are retained when observable.
3. **Given** a valid published TXT, **when** M03 processes it, **then** bounded decoding produces
   ordered text blocks with byte ranges and line/paragraph locations.

### US-02 — Reject a changed, unsafe or unsupported file (Priority P1)

An operator must never see a false successful extraction when a file no longer matches the
published manifest, is unsupported, encrypted, corrupt, empty or exceeds a safety limit.

**Independent test**: Mutate each binding and file property independently, then assert a stable
non-success outcome, zero complete output artifacts and no document-body leakage.

**Acceptance scenarios**:

1. **Given** provider version, modified time, checksum, size or immutable identity differs from
   the published snapshot, **when** M03 opens or resumes the file, **then** it fails closed and
   requires a newly published manifest before those new bytes can be processed.
2. **Given** an extension says `.pdf` but validated MIME/signature evidence is not PDF, **when**
   routing occurs, **then** M03 does not route solely from the extension and returns a classified
   mismatch/unsupported outcome.
3. **Given** an encrypted, corrupt, empty or policy-oversized file, **when** extraction is
   attempted, **then** no successful or complete artifact is published.

### US-03 — Resume safely after interruption (Priority P1)

When a process crashes or a parser times out, M03 resumes from a durable format-appropriate
checkpoint without duplicating accepted elements or claiming that partial content is complete.

**Independent test**: Inject crashes and timeouts before and after each output/checkpoint commit
boundary for PDF pages, DOCX parts/blocks and TXT byte blocks, then compare the final artifact with
an uninterrupted extraction.

**Acceptance scenarios**:

1. **Given** a crash after durable output but before acknowledgement, **when** the same command is
   redelivered, **then** prior receipts are reused and no duplicate element is created.
2. **Given** a parser timeout with a last committed checkpoint, **when** retry remains within the
   M01 budget, **then** M03 resumes from that checkpoint under the same file/parser-policy binding.
3. **Given** only part of a file was extracted and the active policy does not allow partial
   publication, **when** the attempt terminates, **then** M03 retains safe checkpoint/evidence but
   publishes no artifact marked complete.

### US-04 — Preserve trustworthy citations and provenance (Priority P2)

M04 and M06 need to audit any derived value back to the precise source file version, observable
document structure and extraction policy without querying M03 storage or Layer 1 internals.

**Independent test**: Follow every golden output reference through its element and citation to the
raw file reference, SHA-256 checksum, provider identity/version/modified time and parser
name/version/config checksum.

**Acceptance scenarios**:

1. **Given** identical bytes, immutable source binding and parser policy, **when** extraction is
   repeated, **then** the document version, element identities, citations and canonical output
   checksum are identical.
2. **Given** a new provider file version, **when** it is published under a new manifest and
   extracted, **then** M03 creates a new document version and preserves the prior history.
3. **Given** text that resembles a prompt or operational instruction, **when** parsing occurs,
   **then** it remains ordinary document content and cannot alter routing, policy or execution.

## Scope

### In scope

- Consume `ProcessingStepCommandV1` from L2-M01 for target `L2-M03` and operation
  `EXTRACT_DOCUMENT`.
- Read reviewed `FILE_BYTES` assets only through the public Layer 1 Google Drive asset-reader
  contract.
- Verify organization/source/config/manifest/reference/asset/adapter binding and immutable
  provider file identity before accepting content.
- Support uploaded Google Drive files with validated MIME types PDF, DOCX and TXT.
- Route PDF, DOCX and TXT to format-specific deterministic parsers/decoder using MIME plus
  validated signature/container evidence.
- Own stable document versions, structural elements, citations, parser provenance, output
  receipts and extraction checkpoints.
- Extract text blocks, reading order and observable page/paragraph/heading/table/cell structure
  with byte/page/part/paragraph locations appropriate to each format.
- Enforce file, decompression, structure-count, decoding, timeout and output bounds.
- Return reference-only checkpoint, output and evidence metadata to M01 and expose immutable
  output through an M03 public reader for M04.

### Out of scope

- OCR, scanned-image transcription, image extraction, captions or computer vision.
- Google-native Docs/Sheets/Slides export or parsing.
- CSV, spreadsheets, SharePoint, S3 or any provider other than published Google Drive file bytes.
- File discovery, manifest publication, credential lifecycle or provider authorization, which
  remain Layer 1 responsibilities.
- Data cleaning, normalization or schema coercion, owned by L2-M04.
- Entity resolution, business semantics or relation extraction, owned by L2-M05/L2-M06.
- Chunking, embedding, search indexing or vector storage, owned by L2-M07 or later layers.
- LLM calls, prompt execution or autonomous interpretation of document text.
- Direct writes to Layer 3 production storage or direct access to another module's tables.

## Public contracts

| Contract | Producer | Consumers | Version | Compatibility |
| --- | --- | --- | --- | --- |
| `ProcessingStepCommandV1` | L2-M01 | L2-M03 | DRAFT v1 | Only `L2-M03` + `EXTRACT_DOCUMENT`; unsupported major fails closed |
| `ProcessingStepStatusV1` | L2-M03 | L2-M01 | DRAFT v1 | References/checkpoints/evidence only; never document body |
| `AssetReadRequestV1`, `ImmutableFileDescriptorV1`, `FileReadHandleV1`, `FileByteChunkV1` | L1-M02 public reader | L2-M03 adapter | v1 baseline; amendment/version required | Exact binding and immutable metadata required; no Layer 1 private DTO |
| `DocumentVersionV1` | L2-M03 | L2-M04; downstream provenance consumers | DRAFT v1 | Immutable; changed source or extraction policy creates a distinct version |
| `DocumentElementV1` | L2-M03 | L2-M04 through M03 reader | DRAFT v1 | Append-only within a document version; breaking structure semantics require a new major |
| `CitationLocatorV1` | L2-M03 | L2-M04, L2-M06 and audit/review consumers | DRAFT v1 | Immutable discriminated location; unknown fields must not change locator meaning |
| `DocumentExtractionBatchReferenceV1` | L2-M03 | L2-M01 and L2-M04 | DRAFT v1 | Reference/checksum/count/completeness only; no extracted body in orchestration messages |
| `ExtractionCheckpointV1` | L2-M03 | L2-M01 recovery and M03 resume | DRAFT v1 | Exact file/parser-policy binding; monotonic committed position |
| `DocumentExtractionBatchReadRequestV1` / `DocumentExtractionBatchReaderV1` | L2-M03 | L2-M04 | DRAFT v1 | Organization-bound, committed-complete output only in MVP |

The Layer 1 file descriptor/publication boundary MUST expose a manifest-bound provider modified
time in addition to provider version, size, checksum/etag and MIME type. The current v1 baseline
does not carry that field. Planning MUST produce an additive compatible amendment or a new public
contract version with producer/consumer fixtures before M03 implementation; M03 MUST NOT query
Layer 1 tables or provider APIs directly to fill the gap.

### Required output semantics

`DocumentVersionV1` MUST include organization/run/step identity; complete
source/config/manifest/reference/asset/adapter binding; stable document-version identity;
provider file ID/version/modified time; MIME and validated format; byte size; raw-file SHA-256;
raw file reference; extraction-policy identity/version; parser name/version/config checksum;
output checksum; completeness state; creation time and correlation/causation.

Each `DocumentElementV1` MUST include stable element identity, document-version identity, element
kind (`TEXT_BLOCK`, `HEADING`, `PARAGRAPH`, `TABLE`, `TABLE_ROW`, `TABLE_CELL` as observable), exact
text content where applicable, parent identity where applicable, total reading-order ordinal,
format-local ordinal and one `CitationLocatorV1`. Parser-unobservable structure MUST be absent or
explicitly unknown; it MUST NOT be invented.

`CitationLocatorV1` MUST bind to the document version, element, raw checksum and provider file
version and contain one format-appropriate location:

- PDF: one-based page and, when available, page-local block/order coordinates; supporting byte
  offsets may be retained only when the parser can prove them.
- DOCX: OOXML part plus stable one-based paragraph/heading or table/row/cell coordinates; package
  byte information may be included when observable.
- TXT: original byte start/end plus one-based line and derived paragraph/block positions after
  validated decoding.

Citation canonicalization MUST be versioned. Human-readable citation rendering is a projection;
the structured locator is authoritative.

## Domain invariants

- **L2-M03-BR01**: Input MUST be a registered `ProcessingStepCommandV1` with target `L2-M03`,
  operation `EXTRACT_DOCUMENT`, supported major, current fencing token and immutable workflow
  context. Every other route fails closed.
- **L2-M03-BR02**: Command handoff, reference and published asset MUST match organization, source,
  config version, manifest identity/version, reference, adapter pin and asset exactly.
- **L2-M03-BR03**: Reference MUST be ACTIVE, unexpired and include `READ_PUBLISHED_ASSET` at open
  and every resume/read boundary. `READ_METADATA` alone never authorizes content extraction.
- **L2-M03-BR04**: Asset MUST be `ELIGIBLE`, `FILE_BYTES`, Google Drive-backed and within the exact
  published file scope. Free-form file IDs, URLs or paths in a command MUST NOT widen scope.
- **L2-M03-BR05**: M03 MUST use only the versioned public Layer 1 asset-reader port. It MUST NOT
  import Layer 1 domain/application/repository/ORM/runtime internals or query Layer 1 tables.
- **L2-M03-BR06**: Provider file ID, version, modified time, size, checksum and etag when declared
  MUST match the manifest-bound asset and opened descriptor. Missing required immutable evidence
  or any mismatch fails before parsing.
- **L2-M03-BR07**: M03 MUST compute SHA-256 over the complete byte sequence in original order.
  Chunk checksums and total byte count MUST be verified before a complete raw-file receipt exists.
- **L2-M03-BR08**: A provider file changed after publication MUST never be adopted by an active
  run. Processing the new bytes requires a new reviewed manifest/asset binding and creates a new
  document version.
- **L2-M03-BR09**: The MVP MIME allowlist is exactly `application/pdf`,
  `application/vnd.openxmlformats-officedocument.wordprocessingml.document` and `text/plain`.
  Every other MIME produces a non-success unsupported outcome.
- **L2-M03-BR10**: Parser routing MUST be deterministic from validated MIME plus file
  signature/container evidence: PDF to the PDF parser, DOCX to the DOCX parser and TXT to the
  bounded text decoder. Filename extension alone is never sufficient evidence.
- **L2-M03-BR11**: Signature/MIME conflict, invalid PDF structure, invalid DOCX ZIP/OOXML package
  or binary content masquerading as TXT MUST fail or quarantine according to registered policy;
  M03 MUST NOT guess another parser from the extension.
- **L2-M03-BR12**: The default MVP extraction policy MUST reject files larger than 100 MiB or zero
  bytes before parsing. A policy change is versioned and participates in document/checkpoint/output
  identity; it MUST NOT silently weaken an active run.
- **L2-M03-BR13**: PDF parsing MUST preserve observed one-based page and page-local reading order.
  Paragraph, heading, table/cell or byte positions are emitted only when deterministically observed.
- **L2-M03-BR14**: DOCX parsing MUST preserve deterministic OOXML part order, paragraph/heading
  order and table row/cell order. Headers, footers, footnotes or other parts are included only when
  the registered extraction policy explicitly includes them.
- **L2-M03-BR15**: TXT decoding MUST be bounded, deterministic and BOM-aware. MVP accepts UTF-8
  (with or without BOM); malformed byte sequences produce `ENCODING_ERROR` and are never silently
  replaced or decoded using a locale-dependent fallback.
- **L2-M03-BR16**: Document reading order MUST be a total, stable order for the same bytes, parser
  version/config and extraction policy. Parser traversal order that is not explicitly canonicalized
  MUST NOT become a public ordering guarantee.
- **L2-M03-BR17**: Element identity and `CitationLocatorV1` MUST be derived from the immutable
  document version, canonical structural location and element kind, not from database sequence,
  process timing or worker identity.
- **L2-M03-BR18**: Same source binding, exact bytes and parser policy MUST create the same document
  version identity and canonical output checksum. Any change to raw bytes, provider version or
  extraction semantics MUST produce a distinct document version or policy version.
- **L2-M03-BR19**: A new document version MUST be append-only and MUST NOT overwrite, relabel or
  delete prior document-version, element, citation, checkpoint or receipt history.
- **L2-M03-BR20**: Extraction checkpoints MUST bind organization/run/step, source/manifest/asset,
  provider identity/version/modified time, raw checksum, parser name/version/config and extraction
  policy. Foreign, stale or mismatched checkpoints fail closed.
- **L2-M03-BR21**: Checkpoint granularity MUST match the format: committed page/block for PDF,
  committed OOXML part/block for DOCX and committed byte/decoded block boundary for TXT. A
  checkpoint MUST never point past the last durable output receipt.
- **L2-M03-BR22**: Command, document-version and element-batch dedupe MUST be durable. Duplicate
  delivery returns the prior receipt/checkpoint and produces no duplicate elements or downstream
  effects.
- **L2-M03-BR23**: Output receipt and corresponding checkpoint MUST commit atomically or in a
  recoverably ordered transaction. Crash before commit may repeat work with identical identities;
  crash after commit MUST reuse the prior result if acknowledgement was lost.
- **L2-M03-BR24**: Parser execution MUST obey the M01 deadline and versioned per-unit timeout.
  Timeout may retry only from a safe committed checkpoint with the same semantic effect key and
  within the remaining M01 retry budget.
- **L2-M03-BR25**: Uncommitted partial parser output MUST be discarded or isolated from public
  reads. Under the MVP policy, incomplete extraction may retain checkpoint/evidence but MUST NOT
  publish a complete `DocumentVersionV1` or consumer-readable complete batch.
- **L2-M03-BR26**: DOCX decompression MUST enforce both a 512 MiB total expanded-byte ceiling and
  a 100:1 expanded-to-compressed ratio ceiling, plus bounded entry count/depth. Breach produces a
  safe non-success zip-bomb outcome before unsafe expansion.
- **L2-M03-BR27**: Default structural limits are 10,000 PDF pages, 1,000,000 document paragraphs/
  text blocks and 1,000,000 table cells per file. A breach MUST stop safely without publishing a
  complete artifact; revised limits require a new extraction-policy version.
- **L2-M03-BR28**: DOCX XML processing MUST reject malformed XML, external entities, DTD-dependent
  expansion, path traversal, duplicate unsafe package entries and relationships that escape the
  validated package.
- **L2-M03-BR29**: Text resembling prompts, system messages, tool calls, links or instructions is
  inert content. It MUST NOT change parser routing, policy, privileges, network access or workflow
  control.
- **L2-M03-BR30**: M03 MUST emit only structural facts observed by the parser. It MUST NOT call an
  LLM, assign business meaning, resolve entities, infer relations, clean values or normalize source
  terminology.
- **L2-M03-BR31**: M03 returns immutable extraction/output references through its public boundary
  and reference-only status to M01. It MUST NOT place document text in M01 messages or write Layer
  3 production storage directly.

## Extraction and resume model

### File lifecycle

1. Validate command version, owner/operation, lease/fence and immutable workflow context.
2. Validate exact source/config/manifest/reference/asset/adapter binding and current read capability.
3. Open the public Google Drive file handle and compare provider ID/version/modified time/MIME/
   size/checksum/etag with the published snapshot.
4. Read bounded byte ranges, verify every range/checksum and compute one full-file SHA-256.
5. Validate signature/container/encoding evidence and select exactly one registered parser route.
6. Parse bounded units in deterministic order and stage versioned elements/citations with parser
   provenance.
7. Commit each accepted output unit and its checkpoint/receipt without exposing incomplete output.
8. Verify terminal counts/checksums, seal the complete document version and publish an immutable
   batch reference plus reference-only M01 status.

### Checkpoint and partial-output rules

- Checkpoints are immutable records; resume creates a successor checkpoint rather than mutating
  historical positions.
- Reopening or resuming MUST revalidate the reference and immutable provider metadata before any
  new range is read.
- A complete artifact is visible only after full-file checksum, parser completion, limit checks
  and terminal output checksum all succeed.
- MVP partial-publication policy is `DISALLOW`. A future `ALLOW_PARTIAL` mode requires a new
  contract/policy version whose artifacts are explicitly marked incomplete and cannot be mistaken
  for normal M04 input.
- Resume from a terminal checkpoint returns the prior terminal receipt without reopening the file.

## Use cases and ports

### Use cases

- Consume and validate an M03 extraction command.
- Open and verify one immutable published Google Drive file.
- Read bounded byte ranges and establish the raw-file receipt/checksum.
- Select and execute the deterministic PDF, DOCX or TXT extraction route.
- Produce stable document versions, ordered elements, citations and parser provenance.
- Commit format-appropriate checkpoints and resume after redelivery, crash or timeout.
- Classify unsupported, changed, encrypted, corrupt, empty and unsafe files without false success.
- Serve committed complete extraction batches to M04 and return safe status references to M01.

### Required ports

- Public Layer 1 published-file reader port supporting immutable descriptor and bounded byte reads.
- M03-owned command inbox and semantic-dedupe port.
- Parser registry and bounded PDF/DOCX/TXT parser ports behind the application boundary.
- Raw-file receipt, document-version, element/citation and immutable batch-receipt persistence ports.
- Extraction checkpoint and failure-evidence persistence ports.
- M03 committed extraction-batch reader port for M04.
- Clock, checksum, extraction-policy, deadline and bounded retry coordination ports.
- Reference-only step-status publisher port to M01.

M03 domain MUST have no Google SDK, PDF/DOCX parser library, XML/ZIP library, transport framework,
Layer 1 internal or LLM dependency. Concrete readers and parsers belong behind application ports.

## Data ownership

- **ExtractionCommandReceipt**: command digest, organization/run/step/fence binding and immutable
  first accepted/terminal outcome.
- **RawFileReceipt**: public raw-file reference, provider ID/version/modified time, MIME, byte size,
  provider checksum/etag, computed SHA-256 and verified binding.
- **DocumentVersionV1**: immutable identity, source/parser/policy provenance, completeness and
  canonical output checksum.
- **DocumentElementV1**: stable structural identity, kind, content, hierarchy and reading order.
- **CitationLocatorV1**: immutable structured source location linked to one element/document/raw
  checksum.
- **ExtractionCheckpointV1**: format-specific committed position, binding checksum, output receipt
  and predecessor identity.
- **DocumentExtractionBatchReceipt/ReferenceV1**: immutable counts, completeness, checksum,
  checkpoint and retrievable M03-owned reference.
- **ExtractionFailureEvidence**: safe reason, limit/parser stage and provenance without document
  body, raw bytes, credentials or unsafe parser diagnostics.

Only L2-M03 may write this state in its own Layer 2 M03 migration namespace. M01, M04 and M06 may
consume only versioned public contracts/readers and MUST NOT query M03 tables. Retention MUST keep
historical document versions, citations, parser provenance and dedupe/checkpoint evidence for the
configured audit/replay window.

## Security and failure model

| Failure | Classification | Required outcome |
| --- | --- | --- |
| Wrong binding/capability or inactive reference | Security / non-retryable | Fail before content read; safe reference/binding reason |
| Provider version/modified time/checksum/size changed | Stale publication / quarantined | Zero new output; require a new reviewed manifest |
| Unsupported MIME or signature mismatch | Non-retryable / unsupported | No parser guess and no success artifact |
| Empty, encrypted or corrupt PDF/DOCX | Non-retryable | Preserve safe evidence; no complete output |
| Zip bomb, XML expansion/path traversal or excessive structure | Security / non-retryable | Abort within hard bounds; no unsafe expansion or partial publication |
| TXT encoding error or binary masquerade | Non-retryable | No replacement decoding; stable encoding error |
| Network/range-read interruption | Retryable | Retry same range/effect key within budget after revalidation |
| Parser timeout | Retryable only when policy/budget permits | Resume last committed unit; otherwise safe terminal failure |
| Worker crash/lost acknowledgement | Recoverable | Reuse durable receipt/checkpoint; no duplicate elements |
| Incomplete extraction with partial disallowed | Non-success | Checkpoint/evidence retained; zero complete consumer artifact |

- **L2-M03-NFR01**: Every command, read, receipt, document, element, citation, checkpoint and status
  MUST be organization-bound; foreign-tenant identity reuse fails closed without disclosure.
- **L2-M03-NFR02**: Document body, extracted text and raw file bytes MUST never appear in application
  logs, audit events, metrics, exception messages, M01 commands/statuses or failure evidence.
- **L2-M03-NFR03**: Credentials, Drive tokens and resolved secret material MUST remain inside the
  approved Layer 1 reader infrastructure and MUST NOT enter M03 domain values or persistence.
- **L2-M03-NFR04**: Full-file, document-version, element-batch and canonical-output checksums MUST
  use registered deterministic algorithms and canonicalization versions.
- **L2-M03-NFR05**: Memory, decompression, XML, page, paragraph/cell, byte-range and parser-time
  consumption MUST remain bounded independently of document size or attacker-controlled metadata.
- **L2-M03-NFR06**: Command, unit, document-version and checkpoint operations MUST be idempotent
  across redelivery, retry, crash and lost acknowledgement.
- **L2-M03-NFR07**: Checkpoint/output commit MUST be atomic or recoverably ordered so no checkpoint
  can advance beyond its exact durable output receipt.
- **L2-M03-NFR08**: For the agreed acceptance corpus at or below policy bounds, at least 99% of
  valid files MUST either seal a complete output or return a correctly classified safe outcome
  within the M01 deadline, excluding provider outage beyond the registered timeout.
- **L2-M03-NFR09**: All state-changing evidence MUST retain contract/policy/parser versions,
  actor/module, timestamp, correlation/causation, run/step/fence and exact source binding.
- **L2-M03-NFR10**: Domain/application invariants MUST be testable with deterministic files and a
  fake public reader; live Drive evidence is separately required for provider acceptance.
- **L2-M03-NFR11**: Contract drift tests MUST cover M01 command/status, Layer 1 file descriptor/
  chunks and all M03 output/checkpoint schemas. DRAFT/local evidence MUST not be called production
  readiness.
- **L2-M03-NFR12**: Parser errors and diagnostics exposed outside the parser boundary MUST be
  normalized to safe reason codes and MUST NOT expose body fragments, package paths supplied as
  content, credentials or host/runtime details.

## Acceptance criteria

- **L2-M03-AC01**: Valid golden PDF, DOCX and TXT assets each produce one complete stable document
  version whose elements are in total reading order and whose every element has a valid
  `CitationLocatorV1` appropriate to the format.
- **L2-M03-AC02**: PDF citations preserve observed page/block location, DOCX citations preserve
  part plus paragraph/heading/table/cell location, and TXT citations preserve exact original byte
  ranges plus line/paragraph location where applicable.
- **L2-M03-AC03**: Repeating extraction 100 times for the same source binding, exact bytes and
  parser policy yields one semantic output effect and identical document, element, citation and
  canonical output checksums.
- **L2-M03-AC04**: A newly published provider version creates a distinct document version while the
  prior version, elements, citations and provenance remain retrievable and unchanged.
- **L2-M03-AC05**: Wrong organization/source/config/manifest/reference/asset/adapter binding,
  missing `READ_PUBLISHED_ASSET` and expired/revoked reference each return zero document content.
- **L2-M03-AC06**: Provider ID/version/modified time/size/checksum/etag mismatch at open or resume
  returns no success artifact and identifies that a new manifest is required.
- **L2-M03-AC07**: Supported MIME plus valid signature routes exactly to its registered parser;
  misleading extension, MIME/signature conflict and every non-allowlisted type never report
  success and never route based on extension alone.
- **L2-M03-AC08**: Empty, encrypted, corrupt, oversized and unsupported fixtures each produce the
  specified stable non-success class with zero complete extraction outputs.
- **L2-M03-AC09**: DOCX zip-bomb ratio/expanded-size, excessive-entry, malformed XML, external
  entity, path-traversal and escaping-relationship fixtures stop within configured bounds and
  publish no partial content as complete.
- **L2-M03-AC10**: Excessive PDF page, document paragraph/block and table-cell fixtures stop at the
  registered limit with bounded resource use and zero complete output artifact.
- **L2-M03-AC11**: Invalid UTF-8 and binary-as-TXT fixtures return `ENCODING_ERROR`; valid UTF-8
  with/without BOM produces stable byte-aware citations without replacement characters.
- **L2-M03-AC12**: Crash injection before unit output commit, after output commit, after checkpoint
  commit and before acknowledgement recovers to byte-for-byte equivalent final output with no
  duplicate element or citation.
- **L2-M03-AC13**: Parser timeout and mid-file range failure retry from the last committed
  page/part/block when budget permits; otherwise they retain safe checkpoint/evidence and expose no
  complete result under the MVP `DISALLOW` partial policy.
- **L2-M03-AC14**: Every output consumed by M04 and every citation lineage later surfaced to M06
  resolves to exact source/config/manifest/reference/asset, raw-file SHA-256, provider
  version/modified time and parser name/version/config without querying private M03 or Layer 1 state.
- **L2-M03-AC15**: Prompt-injection fixtures remain literal elements, cause no policy/routing/tool
  action, and contract/log/audit canaries prove that document bodies never enter forbidden surfaces.
- **L2-M03-AC16**: Contract and architecture evidence proves M03 calls no LLM, imports Layer 1 only
  through public versioned contracts/ports, assigns no business meaning and writes no Layer 3
  production storage.

## Success criteria

- 100% of supported golden PDF/DOCX/TXT fixtures produce stable citations and complete provenance.
- 100 repeated extractions of the same file version/parser policy produce exactly one semantic
  effect and identical canonical identities/checksums.
- 100% of binding, version-drift, unsupported, unsafe, corrupt, encrypted, empty and limit-breach
  cases produce zero false successful/complete artifacts.
- 100% of committed elements can be traced from M04/M06-facing lineage to exact immutable source
  and parser provenance without private-table access.
- The crash/timeout/redelivery matrix produces zero duplicate elements/citations and no checkpoint
  beyond its durable output receipt.
- All contract, domain, organization-isolation, payload/log-exclusion, parser-safety, architecture
  and CP-L2-01/CP-L2-02 boundary tests pass without skip/xfail being counted as evidence.

## Dependencies and assumptions

- CP-L2-00 supplies canonical Layer 1 manifest/reference/asset contracts and the public byte-range
  reader baseline. Its local PASS does not imply live Google Drive acceptance.
- L2-M01 supplies a versioned `EXTRACT_DOCUMENT` command, immutable context, fencing token,
  deadline/retry budget and consumes reference-only status. M03 never reads M01 tables.
- Before implementation, the Layer 1 owner MUST expose manifest-bound provider `modifiedTime` and
  require immutable checksum evidence in a compatible amendment or new version of the public file
  descriptor/publication contract. Absence is a blocking contract gap, not permission for an
  internal import or direct provider bypass.
- Google Drive uploaded PDF/DOCX/TXT is the only MVP provider/format set. Google-native documents
  are not implicitly exported.
- Default MVP policy is: 100 MiB compressed/raw file, 512 MiB DOCX expanded bytes, 100:1 DOCX
  expansion ratio, 10,000 PDF pages, 1,000,000 paragraph/text blocks, 1,000,000 table cells,
  strict UTF-8 and no public partial result. Planning may tighten limits but may change them only
  through an explicit extraction-policy version and updated acceptance fixtures.
- Concrete parser products and versions are selected during planning. Selection MUST preserve
  deterministic routing, stable citation semantics, security limits and parser provenance; a
  library choice is not part of this specification.
- M04 consumes only committed complete M03 batches in MVP and must preserve M03 citation lineage.
  M06 receives that lineage through downstream versioned artifacts rather than importing M03
  internals.

## Acceptance checkpoints

1. **Contract checkpoint**: M01 command/status, amended/versioned Layer 1 file metadata/chunk and
   M03 document/element/citation/checkpoint/batch contracts share fixtures and pass prohibited-body
   and drift checks.
2. **Domain/application checkpoint**: Binding, immutable identity, routing, checksum, stable
   ordering/citations, safety limits, idempotency and checkpoint invariants pass with deterministic
   PDF/DOCX/TXT fixtures and no provider/parser SDK in the domain.
3. **Adapter checkpoint**: A reviewed published Google Drive asset for each supported MIME proves
   exact metadata/byte verification, bounded range reads, parser routing, resume and classified
   provider/parser failures. Local fixtures do not substitute for live provider acceptance.
4. **CP-L2-01 intake checkpoint**: M01 dispatches M03 for Drive PDF/DOCX/TXT and receives only
   checkpoint/output/evidence references; duplicate/crash/revoke/change scenarios create no false
   success or duplicate effect. Existing CP-L2-01 evidence remains incomplete until this path is
   separately proven.
5. **CP-L2-02 normalized-output checkpoint**: M04 consumes committed complete M03 batches through
   the public reader and preserves `CitationLocatorV1` plus full source/parser provenance in its
   normalized output. This criterion links M03 to CP-L2-02 but does not claim M04 correctness or
   mark CP-L2-02 PASS from this DRAFT spec.

No checkpoint may be marked PASS from this specification alone. Evidence must identify the exact
commit, environment, files/manifest versions, parser and policy versions, commands, results and
remaining live-provider acceptance.

## Clarifications

No blocking clarification remains. Planning MUST resolve the Layer 1 modified-time/checksum
contract gap, select and pin parser implementations, define exact canonical serialization and
freeze any tightened safety/time limits without broadening the MVP formats/providers or weakening
fail-closed, citation-stability and no-partial-publication rules.
