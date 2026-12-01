<!-- as-built-note -->
> **Ghi chú as-built (2026-12-01).** Nội dung bên dưới là nghiên cứu và phương án được cân nhắc **ở giai đoạn thiết kế**, giữ lại để trình bày lý do lựa chọn. Những điểm hiện thực khác với thiết kế ban đầu:
>
> - Chỉ PDF text-layer, DOCX, TXT; OCR và định dạng khác hoãn lại.
>
> Hành vi hiện tại xem [spec.md](spec.md) và [plan.md](plan.md).

<!-- as-built-note -->-end
# Research Decisions — L2-M03 Document Content Extraction

This Phase 0 artifact resolves all technical unknowns. It does not implement M03 or promote a
checkpoint.

## R-01 — Layer 1 immutable file boundary

**Decision**: Add a separate Layer 1 file-reader v2 and preserve v1 unchanged. The v2 descriptor
requires exact source/config/manifest/reference/asset/adapter binding, provider file ID/version/UTC
modified time, MIME, size, non-null provider MD5, optional etag, observation time and immutable
binding digest. `open_file_v2` and every chunk read re-run authoritative Layer 1 authorization.
M03 accepts only v2.

**Rationale**: Strict v1 omits modified time and permits null checksum. Adding emitted fields or
tightening inputs in place breaks strict consumers. The current Drive reader validates caller
snapshots, not owner-current state.

**Alternatives considered**: Optional/required v1 changes (breaking); untyped provenance (not
authoritative); direct M03 Drive call (wrong ownership); trusting stale command objects (cannot
prove revocation).

## R-02 — Complete materialization before parsing

**Decision**: Read ordered bounded ranges into an M03 immutable spool, verify every range, byte
count and complete SHA-256, then seal `RawFileReceipt` before routing/parsing.

**Rationale**: PDF/DOCX need random access; semantic identity needs final checksum; a spool gives
byte-identical restart even if provider state later changes. The 100 MiB policy bounds disk use.

**Alternatives considered**: Network-stream parsing (ambiguous identity/resume); memory-only file
(process-loss/resource risk); Drive MD5 as M03 checksum (provider-specific and insufficient).

## R-03 — PDF parser

**Decision**: Pin `pypdf==6.21.2`; validate `%PDF-`, structure and encryption; reject encrypted PDF
in MVP; parse one-based page units. M03 owns canonical page/block order bound to the exact parser
config. Do not emit PDF heading/table/cell or byte offsets unless a later policy proves them.

**Rationale**: pypdf is Python 3.12-compatible, BSD-licensed, pure Python and exposes page/encryption
boundaries without OCR. Its extraction order is not semantic truth, so it cannot float across
versions.

**Alternatives considered**: pdfplumber (better layout/table, larger pdfminer/resource footprint);
PyMuPDF (native/licensing complexity); OCR (out of scope).

Sources: [pypdf package](https://pypi.org/project/pypdf/6.21.2/),
[PageObject documentation](https://pypdf.readthedocs.io/en/stable/modules/PageObject.html).

## R-04 — DOCX parser and preflight

**Decision**: Pin `python-docx==1.2.0` for main-body document-order paragraph/table traversal.
Before open, use Python 3.12 `zipfile` only as a streaming inspector—never `extract`—and reject
encryption, duplicate/absolute/traversing paths, unsupported compression, excessive entry/depth/
expanded bytes/ratio, missing core parts, DTD/entity declarations and external/escaping
relationships. MVP includes only `word/document.xml`; tables are row-major.

**Rationale**: python-docx supplies high-level WordprocessingML traversal while preflight owns
ZIP/XML safety. Disabled entity resolution alone does not protect archive/relationship handling.

**Alternatives considered**: Fully custom OOXML (large correctness surface); unguarded open
(zip-bomb risk); `defusedxml.lxml` patch (deprecated/incompatible with custom element classes).

Sources: [python-docx document API](https://python-docx.readthedocs.io/en/latest/api/document.html),
[Python zipfile](https://docs.python.org/3/library/zipfile.html),
[python-docx parser](https://github.com/python-openxml/python-docx/blob/master/src/docx/oxml/parser.py).

## R-05 — TXT decoding

**Decision**: Support UTF-8 and UTF-8 BOM only with strict errors. Remove only BOM from decoded
content semantics while preserving original byte offsets. Reject NUL and excessive binary-control
ratio. Preserve Unicode, whitespace and line endings exactly.

**Rationale**: Charset guessing is heuristic/version-dependent and destroys stable byte citations.

**Alternatives considered**: Locale fallback, replacement decoding and charset detection—all make
the same bytes environment-dependent.

## R-06 — Parser isolation and timeout

**Decision**: Run adapters in child processes without network/tool/shell capability. The parent
enforces 30-second unit deadlines, accepts bounded complete frames, terminates stuck workers and
alone commits content/receipts/checkpoints.

**Rationale**: Threads cannot force-stop CPU-bound parser code. Process isolation prevents
half-unit commits and limits capability.

**Alternatives considered**: Thread timeout (unenforceable); parser-owned transactions (leaky on
crash); unbounded whole-file result (memory risk).

## R-07 — Canonicalization and semantic identity

**Decision**: Define `L2-M03-CANONICAL-JSON-V1`: UTF-8 JSON, sorted keys, compact separators,
significant arrays, exact strings/no Unicode or whitespace normalization, UTC `Z`, no binary
floats and consistent omission of unobserved fields. Use domain-separated SHA-256 for source,
raw-file, parser-policy, document, locator, element, unit and root identities/checksums.

**Rationale**: Replay must be stable and independent of execution timing; M04 owns normalization.

**Alternatives considered**: Database IDs; hashes of text alone; Unicode/whitespace normalization;
timestamps/attempts in IDs.

## R-08 — Checkpoint granularity

**Decision**: Immutable successor checkpoints bind source/raw/parser digests. Materialization uses
next byte offset; parsing uses next PDF page/block, DOCX part/block or TXT byte/block/line. Each
checkpoint points to exactly one durable preceding receipt.

**Rationale**: Format-aware positions permit deterministic reopen/skip; common binding prevents
reuse across changed files/parsers/policies.

**Alternatives considered**: Parser-memory snapshot (unreliable); file-only checkpoint (too much
replay); mutable cursor row (destroys history).

## R-09 — Complete-only visibility

**Decision**: Unit batches/checkpoints are durable but private. M04 reads only after one terminal
transaction creates `DocumentVersionV1 COMPLETE`, root receipt, terminal checkpoint and body-free
status outbox.

**Rationale**: Recovery needs durable partial work, while MVP forbids partial document publication.

**Alternatives considered**: Publish each unit (violates policy); discard all partial work (poor
recovery); add a partial public mode now (scope/consumer risk).

## R-10 — Persistence and content placement

**Decision**: PostgreSQL `layer2_processing.m03_*` stores metadata, indexes, receipts, checkpoints
and outbox. Raw spool and unit bodies use an M03 content-addressed port; SQL holds only keys,
checksums and offsets. Local filesystem is a development adapter forbidden in production.

**Rationale**: This matches recoverable M02 visibility, keeps bodies out of operational surfaces
and does not impersonate production Layer 3.

**Alternatives considered**: Bodies in messages/SQL metadata; direct Layer 3 writes; memory-only
content.

## R-11 — Fixed MVP bounds

**Decision**: Freeze spec limits plus 4 MiB Drive ranges, 10,000 DOCX entries, package depth 16,
64 MiB decoded PDF content per page, 500 elements/8 MiB per unit/read page and 30 seconds per parser
unit. The M01 deadline remains the whole-file hard limit.

**Rationale**: Count, byte, expansion and time limits must all be explicit for deterministic safety
tests. Any bound change changes parser-policy/config checksum.

**Alternatives considered**: Library defaults, unbounded pages/entries and time-only limits.
