# Planning constraints — L2-M07 Chunking & Embedding

Tệp này lưu các quyết định kỹ thuật đã khóa từ D2 để PLAN không tự chọn giải pháp cạnh tranh. Đây
không phải `plan.md`, task list, executable schema hay migration.

## Status legend

- `EXISTING`: đã quan sát trong checkout hiện tại.
- `REQUIRED_DELTA`: công việc tương lai thuộc owner được nêu.
- `OPERATOR_CONFIGURATION`: giá trị vận hành; thiếu thì fail closed.
- `DEFERRED`: ngoài MVP/wave hiện tại.

## Source anchors

| Source | Locked area |
| --- | --- |
| D1 M07 BR01..13 / AC01..10 | Capability, observable behavior and acceptance |
| D1 section 18.3/18.5/18.8 | MVP sources, module responsibility, CP-L2-04 |
| D2 sections 1–3 | Ownership, exact refs, evidence/access, hashing, retry |
| D2 section 5.1–5.7 | M07 contracts/algorithm/identity/profile/vector/metrics |
| D2 section 6 | M08 review/rework/final publication authority |
| D2 API, 8.1/8.3/8.5 | Surface, fixtures, T07/recovery/NFR gates |
| D2 sections 10–11 | Package map, increments, DoD, handoff matrix |

## Boundary and package

| Decision | Status | Constraint |
| --- | --- | --- |
| Package | EXISTING skeleton | `chunking_embedding/{domain,application,ports,public,infrastructure}`; no alias module |
| Ownership | REQUIRED_DELTA | M07 chunks/citations/embed metadata/cache refs; M08 review/final publish; Layer 3 index/search |
| Contracts | EXISTING pattern | Strict public DTO + schema/examples; domain no DTO/ORM/provider SDK |
| Worker | REQUIRED_DELTA | Worker invokes application; business rules not in root executor |
| Payload | EXISTING principle | Event/status/outbox carry immutable refs/checksums only |
| Sources | EXISTING MVP | MongoDB documents and Drive PDF text-layer/DOCX/TXT via M04 |

## Public contract shapes locked for PLAN

- `DocumentChunkV1`: artifact base, set/key/ordinal/mode, exact source versions, ordered spans,
  section path, policy/tokenizer/render refs, text ref/checksum/counts, citation/access/sensitivity,
  oversize/low-value/semantic dependencies and separate content state.
- `ChunkSpanV1`: normalized element or record field, `[start_cp,end_cp_exclusive)`, role
  `PRIMARY/OVERLAP/HEADER_CONTEXT/DEPENDENCY_CONTEXT`, evidence ref.
- `ChunkCitationMapV1`: ordered rendered ranges with `SOURCE/GENERATED_SEPARATOR/GENERATED_LABEL/
  MASK_TOKEN`; only `SOURCE` is evidence, mask maps to protected span through authorization.
- `ChunkLinkV1`: `NEXT/PREVIOUS/SAME_SECTION/CONDITION_DEPENDENCY/TABLE_CONTINUATION`; never a
  business relation and never across asset/access boundary for sequence links.
- `ChunkSetManifestV1`: exact roots, paginated ordered chunk refs, counts, coverage, exclusions,
  supersession and `DRAFT/READY/COMMITTED/SUPERSEDED` intermediate state.
- `EmbeddingDescriptorV1`: exact profile/model/tokenizer/preprocess/linearization/masking/input hash,
  `FLOAT32_LE/COSINE/L2`, vector/shard/row checksums, provenance/cache/invocation/execution kind.
- `EmbeddingResultV1`: `EMBEDDED`, `SKIPPED(reason,policy)` or `FAILED(code,retryable,invocation)`;
  no zero-vector/missing-item substitute.
- Readers: resolve/read chunk set/page/citation, embedding set/descriptor page and authorized vector
  payload. Every method checks organization/access/current revocation.

## Policy, token and structure decisions

| Decision | Locked value/behavior | Status |
| --- | --- | --- |
| Input mode | `DOCUMENT_TEXT` default; `RECORD_TEXT` assigned; `SEMANTIC_TEXT` disabled/default accepted-only | REQUIRED_DELTA |
| Token policy | min 200, target 500, hard max 700, overlap ≤64 | OPERATOR_CONFIGURATION with locked baseline |
| Tokenizer | exact name/revision/digest + offset map; no chars/4 | OPERATOR_CONFIGURATION |
| Exact count | prepared text includes prefix/special/context/separators/masking | REQUIRED_DELTA |
| Safe limits | effective normal limit is minimum of hard max/model/provider after overhead | REQUIRED_DELTA |
| Packing | deterministic source order; section/document/record/access partition; earliest-boundary tie-break | REQUIRED_DELTA |
| Split | sentence/token-character or top-level syntax only; indivisible row/block stays oversized | REQUIRED_DELTA |
| Overlap | suffix within same partition; drop before primary; zero if smallest indivisible suffix >64 | REQUIRED_DELTA |
| Repack | maximum two passes after mask/prefix; then `TOKEN_BUDGET_CONFLICT` | REQUIRED_DELTA |

Heading stays with first paragraph when within limit; nested list items, table rows, code/JSON nodes and
condition/exception dependencies are atomic/dependency-aware. Never mix sections/customers/ACLs to
reach min. Short important content is retained with reason.

## Citation, table and record constraints

- Offsets use Unicode code points on exact normalized text. A span validates bounds and checksum.
- If upstream mapping is element-only, cite element granularity; never fabricate DOCX page, bounding
  box, raw byte offset or source span.
- Table linearization v1 renders header labels in source-column order and values per stable row
  locator. Repeated header is `HEADER_CONTEXT`; generated column index is `GENERATED_LABEL`.
- Empty table cell is not zero. Similar headers cannot prove table continuation; cross-page rows keep
  their own locators.
- `RECORD_TEXT` uses only allowlisted `VALID` fields in schema order and preserves unit/currency/date
  granularity. Missing states may be labeled only if profile says so; a record is its own partition.
- `SEMANTIC_TEXT` renders accepted source-backed/HUMAN_REVIEWED successors with modality, negation,
  conditions and validity. `ALLEGATION` remains reported/alleged, not verified.

## Identity, incremental update and hashing

- Hash function follows D2 domain-separated canonical JSON: sorted keys, UTF-8, no whitespace,
  ordered arrays, sorted sets by ID, no NaN/Infinity, decimal strings and UTC `Z`.
- `chunk_key=H("L2-CHUNK-KEY-V1", {organization, logical_source_id, chunk_policy_root,
  render_profile_root, ordered_local_content_anchors, primary_and_context_spans,
  access_partition_root})`.
- Local anchors bind content checksum + structural path + occurrence discriminator. They do not rely
  solely on whole-document-version-dependent UUID.
- `artifact_id=H("L2-CHUNK-ARTIFACT-V1", {chunk_key, exact_source_version_roots,
  citation_map_checksum, text_checksum, access_policy_root})`.
- Ordinal is order within a set, not part of reusable key. Repeated identical paragraphs retain
  occurrence identity and distinct citations.
- Affected set is section/access partition plus overlap/dependency neighbors. Reuse outside requires
  exact content/profile/ACL compatibility and new-version citation binding. If stable anchors cannot
  be proven, full rechunk with `reuse_unavailable_reason` is correct.

## Embedding profile and provider execution

| Control | Locked behavior | Status |
| --- | --- | --- |
| Baseline | Local `REAL_MODEL`; separate `TEST_FAKE` fixture | REQUIRED_DELTA |
| Profile | provider/execution/model immutable revision or digest/tokenizer/dimension/limits/pooling/preprocess/runtime/device | OPERATOR_CONFIGURATION |
| Vector | dimension>0, `FLOAT32_LE`, `COSINE`, `L2`, finite, norm>1e-12 | REQUIRED_DELTA |
| Timeout | 60 seconds baseline | OPERATOR_CONFIGURATION |
| Batch | maximum 32 items, lowered by min item/token/byte limits | REQUIRED_DELTA |
| External | off by default; allowlist/identity/policy/masking attestation/current access | OPERATOR_CONFIGURATION |
| Missing profile | preflight `PROFILE_MISSING/CAPABILITY_UNAVAILABLE`; no latest/paid fallback | REQUIRED_DELTA |
| Real reproducibility | pinned provenance/device/runtime + tolerance; no universal bitwise promise | REQUIRED_DELTA |

Provider requests carry stable request/item IDs and exact prepared input. Whole envelope is checked
for expected/duplicate/unknown IDs and profile fingerprint before any promotion. Wrong dimension/
fingerprint/IDs fail the whole response. Valid partial item-level transient results may be staged;
only missing/transient items retry. Business exactly-once does not claim billing exactly-once.

## Cache and vector payload

- `input_hash=SHA256(exact prepared UTF-8 bytes)` after render/mask/prefix.
- `cache_key=H("L2-EMBED-CACHE-V1", {organization, access_partition_root,
  masking_policy_root, input_hash, embedding_profile_root})`.
- Cache hit rechecks access, current revoke, payload/row checksum, finite values, dimension and profile
  fingerprint. Corruption quarantines and becomes a miss; concurrent writers use CAS winner.
- ACL/masking/profile/input changes invalidate key. Eviction cannot delete a payload referenced by
  active/history/review/publication.
- `VectorPayloadV1` is binary little-endian float32 matrix `[n,dimension]`, rows sorted by item ID;
  sidecar maps row→descriptor/item/input hash with row/matrix checksum/profile root.
- Shard flushes at 256 vectors or 4 MiB, whichever comes first. Vector larger than limit fails
  profile validation. Payload is encrypted/staged by public artifact port; no vector DB is introduced.

## Metrics and resource bounds

- Primary coverage uses union of source character intervals; intentional overlap is excluded from
  unexpected duplicate calculation. Generated labels are excluded from evidence coverage.
- Required outputs: coverage/citation basis points, excluded reason counts, token distribution,
  under-min/oversize, overlap, unexpected duplicates, eligible/embedded, skips/failures, cache,
  latency/usage and peak RSS. Empty denominator = `NOT_APPLICABLE(reason)`.
- Page size ≤500; work unit holds ≤2 reader pages and one embedding batch; default text budget 2 MiB.
  Larger content uses bounded streaming or `RESOURCE_LIMIT`, never whole-corpus memory.
- Checkpoint stores cursor, built refs, job/result refs, roots and fence—not whole corpus text.

## Persistence and transactions

- Planned owner prefix `m07_`: sessions, chunk_sets, chunks, citation_maps, embedding_profiles,
  embedding_jobs, embedding_descriptors, vector_shards, embedding_cache, checkpoints, inbox, outbox.
- Required uniqueness: `(org,effect_key)`, `(org,chunk_set_id,ordinal)`, `(org,chunk_artifact_id)`,
  `(org,cache_key)`, `(org,embedding_job_id,item_id)`; tenant key participates in references.
- After each batch, metadata/checkpoint/outbox commit atomically under fence/CAS. Provider calls are
  outside the transaction; recovery reconciles durable result before retry.
- Concrete classes, SQL types/index names and migration order belong PLAN; this file does not create
  an executable schema.

## API, event and Layer 5 constraints

- Capability surface reports configured chunk/embedding profiles, `REAL_MODEL` versus `TEST_FAKE`
  and blocking readiness reasons; package import alone is not capability readiness.
- Read surfaces provide paginated chunk metadata and exact versioned citation maps. Embedding-job
  status returns counts/profile/skip reasons only; it never returns vectors. Text preview goes
  through scoped evidence authorization, not a status payload.
- Chunk preview may label `PRIMARY/OVERLAP/HEADER_CONTEXT` and real locators. Vector panel is limited
  to profile/dimension/checksum/state; no vector search UI belongs MVP.
- Sealed outputs use versioned events `layer2.chunk-set.sealed.v1` and
  `layer2.embedding-set.sealed.v1` with bounded immutable payload refs/checksums. M08 is their
  consumer; large collections use set/manifest references.
- Delivery is at-least-once with inbox dedupe plus business-effect uniqueness. Ordering relies on
  aggregate version/exact readers, never broker order or “latest”. Event/status payload is ≤64 KiB
  and contains no body/vector/PII/secret.

## PLAN sequencing constraints

1. Close strict public chunk/citation/profile/embed/read contracts and examples.
2. Verify/add M04 hierarchy/source-map and M01 role/profile/generation deltas.
3. Implement deterministic chunk/citation identity and `T07-01..04/09..11/15` fixtures.
4. Add `TEST_FAKE` for application development, explicitly barred from real-quality gate.
5. Add local pinned `REAL_MODEL`, cache/batching/vector artifacts and `T07-05..08/12..14`.
6. Integrate optional accepted M06 semantic mode and M08 review/final publication.

Each stage keeps intermediate/final meanings separate. PLAN must not add vector index/search,
expand sources, select unapproved provider/model or promote checkpoint status.

## Deferred

OCR/image/native Docs, connector expansion, Layer 4 retrieval evaluation, vector index/search/RAG,
production provider matrix/GPU serving, full load/chaos/SLO and real Layer 3 vector service remain
explicitly deferred with later owner/evidence gates.
