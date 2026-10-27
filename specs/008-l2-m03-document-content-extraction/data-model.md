# Data Model — L2-M03 Document Content Extraction

## Principles

- Every record/content object is tenant-bound and M03-owned.
- Semantic IDs are deterministic; execution receipts retain first-origin run data.
- Source/raw/parser bindings are immutable after acceptance.
- Durable unit output remains private until the document root seals.
- Raw/extracted bodies live in the content store; SQL indexes/messages carry safe metadata only.
- No cross-module foreign key/write exists.

## Canonical identities

All hashes use length-delimited, domain-separated SHA-256 over
`L2-M03-CANONICAL-JSON-V1`.

| Identity | Canonical material |
| --- | --- |
| `source_binding_digest` | contract major; organization/source/config/manifest/version/reference/asset; adapter key/version/checksum |
| `raw_file_identity_digest` | source binding; provider ID/version/modified time/size/checksum/etag; raw SHA-256 |
| `parser_policy_digest` | parser name/version/config; policy; route/order/citation/canonicalization versions and limits |
| `document_version_id` | raw-file identity + parser-policy digest |
| `citation_locator_id` | document version + locator discriminator/version + structural location |
| `element_id` | document version + kind + locator + parent + reading-order ordinal |
| `element_checksum` | exact element text/structure/locator |
| `unit_batch_id` | document version + format position + ordered element IDs/checksums |
| `output_checksum` | semantic document header + ordered element checksums |
| `root_checksum` | sealed root + ordered unit checksums + output checksum |

Attempts, workers, delivery counts and execution timestamps never enter semantic identity.

## Public value objects

### SourceBinding

Organization, source, config version, manifest/version, reference, asset and exact adapter pin.
It must match M01 handoff and the Layer 1 v2 attestation.

### RawFileIdentity

Provider file ID/version/UTC modified time, validated MIME/format, size, provider checksum
algorithm/value, optional etag, observation time, Layer 1 binding digest, M03 SHA-256 and spool key.

### ParserProvenance

Parser name/exact version, route/config checksum, policy ID/version, canonicalization/order/citation
versions, included DOCX parts, text/table policy and every safety/time bound.

### CitationLocatorV1

Common fields: locator ID, document version, element ID, raw SHA-256, provider version and locator
format version. Exactly one location is valid:

| Format | Required position | Optional observed position |
| --- | --- | --- |
| PDF | one-based page + block ordinal | fixed-point box; proven raw byte range |
| DOCX | normalized OOXML part + one structural branch | heading level or paragraph/table/row/cell ordinals |
| TXT | `[byte_start, byte_end)`, one-based line range, block/paragraph ordinal | none in v1 |

### DocumentElementV1

Document version, ID/kind, optional parent, total reading order, format-local ordinal, exact text
when applicable, strict locator, checksum and canonicalization version. Kinds are `TEXT_BLOCK`,
`HEADING`, `PARAGRAPH`, `TABLE`, `TABLE_ROW`, `TABLE_CELL`.

### DocumentVersionV1

Stable version with complete source/raw/parser provenance, `completeness=COMPLETE`, structural
counts, canonical output size/checksum, root receipt and immutable first-origin correlation. V1 has
no `PARTIAL` value.

## Persisted entities

### CommandInboxRecord — `m03_command_inbox`

Tenant/command composite ID; command digest; run/step/snapshot; semantic effect; fence/attempt;
delivery count; immutable first outcome/safe reason; session; first/last received UTC. Same ID with
another digest conflicts.

### ExtractionSession — `m03_extraction_sessions`

Tenant/session ID; run/step/effect; exact source binding/digest; verified provider metadata;
parser/policy versions; state; monotonic fence/revision/checkpoint sequence; deadline/lifecycle.
Unique `(organization_id, semantic_effect_key, source_binding_digest)` prevents duplicate sessions.

### RawFileReceipt — `m03_raw_file_receipts`

Tenant/session/raw-file digest; v2 metadata; raw SHA-256/size/range count; spool key/checksum; state
`STAGED|SEALED|QUARANTINED`; seal time. Same attestation with another final SHA-256 quarantines.

### UnitBatchReceipt — `m03_unit_batch_receipts`

Tenant/unit ID; session/sequence; discriminated format position; semantic unit key; content key/
checksum; counts/canonical bytes; unit/prior checksum; `STAGED|COMMITTED|QUARANTINED`; commit time.
Maximum 500 elements/8 MiB. Committed units remain private until parent seal.

### ElementIndex — `m03_element_index`

Tenant/unit/ordinal; document/element/checksum; kind/parent/reading order/locator ID/type; content
offset/length. Unique `(organization_id, document_version_id, element_id)`. No text in this row.

### ExtractionCheckpoint — `m03_extraction_checkpoints`

Tenant/session/sequence; public reference; predecessor; source/raw/parser digests; phase and strict
next position; preceding unit receipt when applicable; terminal flag/time/checksum. Phases are
`MATERIALIZING`, `PARSING`, `TERMINAL`. It never points beyond durable input/output.

### DocumentVersion — `m03_document_versions`

Insert-only `DocumentVersionV1` header, binding digests, ordered unit-root checksum, counts, output
size/checksum, root receipt, first-origin context and seal time. One row per tenant/document ID.

### ExtractionBatchReceipt — `m03_extraction_batch_receipts`

Root artifact/reference, document version, ordered unit chain, counts/bytes, output/root checksum,
terminal checkpoint, root-manifest key and `COMMITTED`. Always `completeness=COMPLETE`.

### StatusOutboxRecord — `m03_status_outbox`

Tenant/status/command/session; validated body-free status digest; checkpoint/artifact/evidence refs;
`PENDING|PUBLISHED|ACKNOWLEDGED|ABANDONED`; publish scheduling/timestamps.

### ContentStagingRecord — `m03_content_staging`

Tenant, class `RAW_SPOOL|UNIT_BATCH|ROOT_MANIFEST`, key/checksum/size, stage time, optional receipt,
cleanup eligibility/attempts. Metadata only.

## Session transitions

```text
RECEIVED -> VERIFYING
VERIFYING -> MATERIALIZING | QUARANTINED | FAILED | REFERENCE_INACTIVE
MATERIALIZING -> ROUTING | RETRY_WAIT | QUARANTINED | FAILED | REFERENCE_INACTIVE
ROUTING -> PARSING | QUARANTINED | FAILED
PARSING -> PARSING | SEALING | RETRY_WAIT | QUARANTINED | FAILED | REFERENCE_INACTIVE
SEALING -> SUCCEEDED | RETRY_WAIT | QUARANTINED | FAILED
RETRY_WAIT -> VERIFYING | MATERIALIZING | PARSING | FAILED | REFERENCE_INACTIVE
SUCCEEDED | FAILED | QUARANTINED | REFERENCE_INACTIVE -> terminal
```

Guards:

- Only current fence/expected revision mutates a session.
- Materialization reauthorizes every range; routing requires a sealed raw receipt.
- Parsing requires identical raw/parser digests and last checkpoint.
- Sealing requires EOF, committed units, limits/counts and output checksum.
- Success requires document/root/terminal checkpoint/status outbox in one transaction.
- Terminal redelivery returns prior receipt without provider/parser work.

## Commit and visibility protocol

### Raw-file seal

Reauthorize → read/verify/stage one 4 MiB range → commit next-byte checkpoint after durability → at
EOF verify total/provider metadata/SHA-256 → atomically seal raw receipt and enter routing.

### Parser unit

Reauthorize/fence → open spool read-only → run exact next position in isolated process → validate
bounded complete frame → stage canonical unit → transactionally insert receipt/index/successor
checkpoint and advance session → commit unit privately.

### Terminal seal/public read

Verify EOF/unit chain/counts/output checksum → stage root → transactionally insert `DocumentVersion
COMPLETE`, root receipt, terminal checkpoint and success outbox. Public reads require tenant,
`consumer_module=L2-M04`, exact sealed artifact/checksum and expected manifest/asset/document;
otherwise return non-disclosing not-found.

Crash before terminal seal leaves resumable private work and zero public document. Crash after
commit reuses root/status identity.

## Relationships

```text
CommandInboxRecord        * -- 1 ExtractionSession
ExtractionSession        1 -- 1 RawFileReceipt
ExtractionSession        1 -- * UnitBatchReceipt
UnitBatchReceipt         1 -- * ElementIndex
UnitBatchReceipt         1 -- 1 ExtractionCheckpoint
ExtractionSession        1 -- 0..1 DocumentVersion
DocumentVersion          1 -- 1 ExtractionBatchReceipt
ExtractionSession        1 -- * StatusOutboxRecord
RawFile/Unit/RootReceipt 1 -- 1 immutable content object
```

## Migration, retention and rollback

- All indexes start with `organization_id`; recovery indexes include state/time/fence.
- `l2m03_0001` follows `l2m02_0001`, creates only `m03_*`, and must pass empty/prior/repeated
  upgrade verification.
- Dedupe/document/checkpoint tombstones outlive replay/audit retention.
- Content deletion requires expired retention, no active/replay/public reference and preserved
  checksum evidence. Orphan cleanup touches only unreferenced staged content older than its window.
- Rollback disables consumption, drains leases and preserves state/content. Correction is
  forward-only; no destructive downgrade or checkpoint reset.
