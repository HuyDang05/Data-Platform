# Data model — L2-M07 Chunking & Embedding

This model describes M07-owned durable state and public artifact semantics. SQL names/indexes are
planned, not executable migrations. Cross-module references are immutable public refs, never foreign
keys or writes into another owner's tables.

## Common value objects

### ExactReference

| Field | Rule |
| --- | --- |
| `organization_id` | 1–64 chars; participates in every lookup/key |
| `owner_module`, `artifact_kind` | Closed codes; public owner boundary |
| `artifact_id`, `version`, `schema_version` | Exact immutable identity; no latest resolution |
| `checksum` | Lowercase SHA-256 over producer-defined canonical payload |
| `access_policy_ref` | Exact policy version/checksum; current revoke still rechecked |

### ArtifactBase

`organization_id`, immutable `artifact_id`, `logical_id`, `version>=1`, `artifact_kind`, `input_root`,
`policy_root`, `provenance_ref`, `access_policy_ref`, `content_checksum`, optional predecessor and
UTC `created_at`. Logical ID, artifact ID, version and checksum remain distinct.

## Policy and profile aggregates

### ChunkPolicy

**Fields**: `policy_id`, `version`, checksum/root, `input_mode`, exact tokenizer reference,
`min_tokens=200`, `target_tokens=500`, `hard_max_tokens=700`, `overlap_tokens<=64`, boundary/
dependency/low-value rules, table-linearization version, optional record serialization reference,
render/masking/access refs, max prepared-input and two-pass repack rule.

**Validation**:

- `0 < min <= target <= hard_max`; overlap is non-negative and ≤64.
- Tokenizer provides exact count plus token↔Unicode-code-point offset map.
- `RECORD_TEXT` requires a published field assignment; `SEMANTIC_TEXT` requires accepted-only M06
  input capability; absence fails preflight.
- Published policy is immutable; changes create a new version/root and new chunk set.

### EmbeddingProfile

**Fields**: profile ID/version/root, provider ID, execution kind `REAL_MODEL|TEST_FAKE`, model ID,
immutable revision or digest, tokenizer artifact/digest, dimension, model/item/batch/token/byte limits,
pooling, normalization=`L2`, metric=`COSINE`, dtype=`FLOAT32_LE`, prefixes, languages,
preprocessing version, inference runtime/device/determinism refs, timeout (baseline 60s), access ref.

**Validation**:

- Dimension and limits are positive; profile contains immutable model and tokenizer binding.
- Missing fields are not inferred from model name. `TEST_FAKE` cannot satisfy real/final gate.
- Effective batch/item limits use the minimum across profile and provider capabilities.
- Published profile is immutable; profile root includes all settings affecting input/vector.

## Chunking aggregates

### ChunkSession

**Purpose**: durable execution aggregate for one exact input/policy/profile/generation.

**Fields**: session UUID, organization/run/step/generation, workflow snapshot ref, input bundle/root,
policy/profile/access roots, effect key, fence token, state `NEW|RUNNING|SEALED|FAILED|CANCELLED`, current
partition cursor, counts, checkpoint ref, created/updated/sealed timestamps and stable error code.

**Rules**: unique `(organization_id,effect_key)`; retry reuses exact roots; policy/profile changes
require replay/new generation; stale fence cannot mutate state.

### ChunkSet

**Fields**: set ID/version, session ref, source roots, policy/profile roots, ordered page root/count,
counts by content/embedding state, coverage summary ref, exclusions root/count, supersession map ref,
state `DRAFT|READY|COMMITTED|SUPERSEDED`, predecessor/successor refs, checkpoint and artifact receipt.

**Rules**:

- `READY` means every chunk has a terminal content state and citations/coverage validate.
- `COMMITTED` requires every required eligible embedding to be `EMBEDDED` and staging receipt valid.
- `READY/COMMITTED` are intermediate. M07 has no `PUBLISHED` transition.
- Ordered chunk refs are paginated and root/count checked, not an unbounded row/blob.

### DocumentChunk

**Fields**: `ArtifactBase`, chunk set ref, `chunk_key`, ordinal, input mode, exact source-version refs,
ordered span refs, section path, policy/tokenizer/render refs, encrypted text ref/checksum, token and
context-token counts, citation-map ref, access/sensitivity, oversized flag/reason, under-min or
low-value reason, semantic dependency refs, incomplete-context flag, content state and embedding state.

**Content state**: `GENERATED|VALIDATED|SKIPPED_LOW_VALUE|FAILED`.

**Embedding state**: `NOT_REQUESTED|QUEUED|EMBEDDED|NOT_EMBEDDED_POLICY|FAILED`.

**Identity**:

- `chunk_key` hashes org, logical source, policy/render roots, ordered stable local anchors, primary/
  context spans and access partition.
- `artifact_id` hashes chunk key, exact source-version roots, citation-map checksum, text checksum and
  access root.
- Ordinal is unique within set but not part of reusable key. Duplicate paragraphs retain occurrence.

### ChunkSpan

**Fields**: span ID, chunk ref, normalized-element or record-field ref, `[start_cp,end_cp_exclusive)`,
role `PRIMARY|OVERLAP|HEADER_CONTEXT|DEPENDENCY_CONTEXT`, evidence ref, source checksum, ordering.

**Rules**: Unicode code-point bounds must fit exact normalized text; source checksum/excerpt match;
overlap stays in same section/access partition; generated text is not represented as a source span.

### ChunkCitationMap and CitationSegment

Map fields: ID/version, chunk ref, exact rendered-text checksum/length, ordered segment count/root,
coverage basis points and access root.

Segment fields: rendered `[start_cp,end_cp_exclusive)`, kind `SOURCE|GENERATED_SEPARATOR|
GENERATED_LABEL|MASK_TOKEN`, optional source-span/evidence/transform ref.

Rules: segments are ordered/non-overlapping and cover rendered text according to render policy;
`SOURCE` requires resolvable evidence; generated kinds cannot support evidence; `MASK_TOKEN` binds a
protected source span but resolver applies authorization and never grants unmask.

### ChunkLink

**Fields**: link ID, from/to exact chunk refs, kind `NEXT|PREVIOUS|SAME_SECTION|
CONDITION_DEPENDENCY|TABLE_CONTINUATION`, justification ref/checksum and access root.

**Rules**: sequence links cannot cross asset/access; dependency links are not business relations;
condition fragments split above hard max carry dependency link and `incomplete_context=true`.

### ExcludedSourceSegment

**Fields**: source span/evidence ref, versioned low-value rule ref, stable reason code, token/character
counts, audit ref. It prevents excluded content from disappearing silently and feeds coverage metrics.

## Embedding aggregates

### EmbeddingJob

**Fields**: job UUID, session/set/chunk refs, stable item ID, exact profile/input/access/masking roots,
prepared-input hash/ref, request/effect keys, state `PLANNED|QUEUED|RUNNING|STAGED|EMBEDDED|
NOT_EMBEDDED_POLICY|FAILED|UNCERTAIN`, attempts, deadline/budget, invocation ref, result/error fields.

**Rules**: unique `(organization_id,embedding_job_id,item_id)` and logical effect; request retry keeps
same item/input/profile; external call occurs outside transaction; current deny blocks dispatch.

### EmbeddingDescriptor

**Fields**: `ArtifactBase`, exact chunk/profile refs, provider/model/revision/digest, revision
assurance, tokenizer/preprocessing/linearization/masking refs, languages, input hash, vector ref,
vector/row/shard checksums, dimension, dtype, metric, normalization, generated time, invocation and
cache-origin refs, execution kind.

**Rules**: only created for a validated finite non-zero vector of exact dimension/profile. The
descriptor is metadata; vector floats never appear in event/status/API metadata response.

### EmbeddingResult

Closed union:

- `EMBEDDED`: exact descriptor ref.
- `SKIPPED`: reason and policy refs, including `OVERSIZE_MODEL_LIMIT`.
- `FAILED`: stable code, retryable flag and optional invocation ref.

Missing provider item is not a result and never becomes zero vector. Required missing items block
set commit.

### EmbeddingCacheEntry

**Fields**: cache key, organization/access/masking/input/profile roots, descriptor/vector refs,
payload/row checksums, dimension/fingerprint, state `ACTIVE|QUARANTINED|EVICTED`, created/last-used,
quarantine reason and retention pins.

**Rules**: unique `(organization_id,cache_key)` with CAS winner; reads reauthorize and validate bytes;
ACL/profile/input/masking changes alter key; eviction cannot orphan referenced history.

### VectorShard

**Fields**: shard ID, organization/profile root, encrypted artifact ref, row count≤256, dimension,
dtype=`FLOAT32_LE`, byte size≤4 MiB, matrix checksum, sidecar ref/checksum, staging receipt and state
`BUILDING|STAGED|COMMITTED|QUARANTINED`.

Sidecar rows bind sorted item ID to descriptor, input hash, row index and row checksum. Matrix bytes
are little-endian float32 `[n,dimension]`; no JSON float checksum.

## Operational state

### EmbeddingInvocation

Stores safe request metadata only: invocation/request IDs, adapter/profile fingerprint, ordered item
IDs/input hashes, counts/tokens/bytes, deadline, attempts, response classification, usage/cost where
available, latency, audit/correlation and error code. No prepared text, secret or vector body.

### Checkpoint

Fields: session/effect/fence, partition/page cursor, built chunk/citation refs and roots, embedding job/
result/shard refs, counts, policy/profile/input roots and timestamp. It never stores whole corpus text.

### InboxEffect and OutboxEvent

Inbox dedupes command/event delivery; effect row enforces business identity; outbox stores bounded
immutable refs/checksums for at-least-once delivery. Queue result is not authority.

## Relationships

```text
ChunkPolicy ─────┐
EmbeddingProfile ┼──> ChunkSession ──> ChunkSet ──> DocumentChunk
Exact M04/M06 ───┘                         │             ├──> ChunkSpan
                                           │             ├──> ChunkCitationMap ──> CitationSegment
                                           │             ├──> ChunkLink
                                           │             └──> EmbeddingJob ──> EmbeddingResult
                                           │                                  └──> EmbeddingDescriptor
                                           │                                             └──> VectorShard
                                           └──> ExcludedSourceSegment

EmbeddingCacheEntry ──> EmbeddingDescriptor/VectorShard
Checkpoint/InboxEffect/OutboxEvent ──> ChunkSession and exact immutable refs
```

## State transitions

### Session

`NEW → RUNNING → SEALED`; `NEW|RUNNING → FAILED|CANCELLED`. `SEALED` is immutable. Resume only from
committed checkpoint under a valid fence.

### Chunk/content and embedding

- Content: `GENERATED → VALIDATED|SKIPPED_LOW_VALUE|FAILED`.
- Embedding: `NOT_REQUESTED → QUEUED → EMBEDDED|NOT_EMBEDDED_POLICY|FAILED`.
- Valid chunk may end with any terminal embedding outcome; required-set rules determine commit.

### Set

`DRAFT → READY → COMMITTED → SUPERSEDED`; `READY → SUPERSEDED` is allowed when successor replaces an
uncommitted ready set. There is no M07 `PUBLISHED` state.

### Cache/shard

- Cache: `ACTIVE → QUARANTINED` on integrity failure; `ACTIVE → EVICTED` only without retention pins.
- Shard: `BUILDING → STAGED → COMMITTED`; any integrity failure before/after staging leads to
  `QUARANTINED` and blocks descriptor promotion.

## Planned relational constraints

- Uniques: `(org,effect_key)`, `(org,chunk_set_id,ordinal)`, `(org,chunk_artifact_id)`,
  `(org,cache_key)`, `(org,embedding_job_id,item_id)`.
- All M07 relational references include organization ID; cross-tenant references fail.
- Check constraints cover state-dependent reason/result fields, positive counts/dimensions, exact
  SHA-256 patterns and mutually exclusive result union.
- Large ordered collections use page/root/count tables or encrypted references, not unbounded JSON.
- No foreign key or write crosses into M01/M03/M04/M06/M08/Layer 3 owner tables.

## Retention and cleanup

Active, superseded, review, audit or publication refs pin chunk/citation/vector artifacts. Cleanup
operational intermediates only after all dependencies expire, runs in dry-run/audited mode and never
deletes required citation/manifest/decision history. Current revocation changes access immediately;
it does not rewrite immutable historical checksum.
