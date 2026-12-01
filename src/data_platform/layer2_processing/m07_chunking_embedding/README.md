# L2-M07 Chunking & Embedding

M07 deterministically converts exact M04 normalized content—or an explicitly enabled accepted M06
semantic batch—into immutable chunks, citation maps and embedding sets. It does not own M08 review
decisions or final publication. Its search query is an evaluation/demonstration read over the sealed
embedding sets of a small corpus, not a vector index.

## End-to-end step

`ExecuteChunkStep` (`application/commands/execute_chunk_step.py`), driven by the M01 adapter
`ChunkingEmbeddingStepExecutor` (`layer2_processing/wiring/executors/`):

1. Idempotency: a recorded effect key returns the recorded chunk set (nothing is re-read).
2. Exact inputs: the M04 batch (`ChunkingInputReadRequestV2`, ordered elements with text, role,
   heading path and the evidence identity M06 cites), and for `SEMANTIC_TEXT` the M06 batch read
   through the `ACCEPTED_ONLY` view; artifact bodies and payloads are read in bulk.
3. `SEMANTIC_TEXT` header (`application/semantic_text.py`): a template over **accepted** M06 results
   only (document type, topics, claims, policies, mentioned entities). It is cited as
   `GENERATED_LABEL`, counts toward the token budget (≤ `max_header_tokens`) and records the exact
   M06 artifacts it came from as `semantic_dependency_refs`.
4. Chunking (`application/chunk_builder.py`): one unit per source line, oversize lines split at safe
   boundaries, low-value lines excluded with a reason, bounded packing (200/500/700 with the header
   reserved), same-document overlap, masking (e-mail, phone) and a code-point citation map back to
   every source line.
5. Lexical analysis per chunk; dense vectors (profile B) only when a pinned encoder is composed.
6. Persist chunks, exclusions, links; seal the chunk set (content-addressed by its pinned inputs, so a
   re-run over identical inputs reproduces the identical set); move the per-document "current"
   pointer; record the effect.

Corpus level (`BuildEmbeddingSets`): after the last M07 step of a run, the LEXICAL profile pins the
vocabulary, document frequencies, document count and mean length of the *current* chunk corpus
under one fingerprint; the same corpus always gives the same embedding set and byte-identical sparse
vectors. A dense set is assembled from the per-chunk-set dense shards.

## Profiles

| Kind | Meaning | Real gate |
|---|---|---|
| `LEXICAL` | Deterministic BM25 over a pinned vocabulary + versioned business synonyms and identifier aliases (`domain/lexical.py`) | passes (model-free, reproducible) |
| `REAL_MODEL` | Pinned model: immutable revision, weight checksums, tokenizer fingerprint, dimension | passes |
| `DEVELOPMENT_LOCAL` | Local model not yet pinned by checksum | blocked |
| `TEST_FAKE` | Fixture only | blocked |

### Profile B: `BAAI/bge-m3` on CPU (FP32)

`infrastructure/embedding/sentence_transformer.py` implements `DenseEncoderPort` in-process with
sentence-transformers. The manifest `BGE_M3_CPU_V1` pins: Hub revision
`5617a9f61b028005a4858fdac845db406aefb181` (MIT), the SHA-256 of every model/tokenizer file, the
tokenizer fingerprint, dimension 1024, CLS pooling + L2 normalization, `max_seq_length` 8192,
`cpu`/`float32`, 8 torch threads and the exact runtime (`torch 2.15.0+cpu`, `transformers 5.22.1`,
`sentence-transformers 6.2.0`, `tokenizers 0.23.3`).

* Files live in `<layer2_content_root>/../models/BAAI--bge-m3/<revision>/` (override with
  `DATA_PLATFORM_M07_MODEL_ROOT`; disable with `DATA_PLATFORM_M07_DENSE_PROFILE=none`). Missing files or
  runtime leave M07 running with profile A only and the page shows why.
* Every file is verified before the model loads; a mismatch refuses to load. A drifted runtime makes the
  encoder `DEVELOPMENT_LOCAL` with a different fingerprint, so vectors never mix.
* Loading is lazy (≈13 s warm, once per process); each text is encoded alone so its vector does not
  depend on batch neighbours; texts above the model limit are refused, never truncated.
* Dependencies are the `embedding` dependency group (CPU wheels from the PyTorch CPU index), a default
  uv group; images that do not need profile B can use `--no-group embedding`.

The chunk/token boundaries use a model-neutral Unicode word tokenizer, so one chunk set is embedded by
several profiles (A lexical, B dense, C = hybrid by reciprocal rank fusion) and the comparison is fair.

## Workflow

Policy `thesis-m01-m08-v1` (bootstrap; `thesis-m01-m07-v1` when M08 is not ready): M06, M07 and M08
behind manual gates, `SEMANTIC_TEXT`, `DOCUMENTS_ONLY` (non-document assets get a DISABLED
`:embedding` node). A finished
M01-M06 run is extended by `StartChunkingEmbedding` (REPLAY reusing every M02-M06 effect). Re-running
M06 invalidates the run's manual M07 steps so stale chunks are never kept.

Layer 5: `/api/management/v1/layer2/chunking-embedding/{readiness,progress,summary,documents,
chunk-sets/{id},chunks/{id},search,actions/start,actions/build-index}` and the page
the Control Plane screens `/outputs/chunks` and `/pipeline/stages`. Vectors and lexical term tables never cross the gateway.

Contracts: `specs/l2-m07-chunking-embedding/contracts/`.

## Layer 3 materialization reader (public V2, DRAFT)

`ChunkEmbeddingMaterializationReaderV2` (`public/v2/reader.py`) is the only way Layer 3 (consumer
`L3-M02`, purpose `MATERIALIZE_PUBLISHED_VECTOR_INDEX`) reads M07 output. It is composed by
`ChunkingEmbeddingRuntime.materialization_reader()` over the same owned store; V1
(`ChunkEmbeddingReaderV1`, protected handles only) is unchanged and keeps its consumers.

| Operation | Returns |
| --- | --- |
| `READ_CHUNK_PAGE` | ≤500 ordered chunk items (identity, checksum, citation map, asset/document/type, sensitivity) |
| `OPEN_MASKED_TEXT` | the exact **post-mask** rendered chunk text (bytes + SHA-256 = `text_checksum`) |
| `RESOLVE_EMBEDDING_SET` | kind, representation, profile root, dimension, count, collection root |
| `READ_EMBEDDING_PAGE` | ordered rows with row/vector checksums; lexical rows carry the exact term ids/weights |
| `OPEN_DENSE_PAYLOAD` | exact float32 little-endian bytes of one dense row |
| `READ_LEXICAL_PROFILE` | vocabulary (zero-based term ids, tokens, DF), `k1`, `b`, document count, mean length and roots |

Every request pins organization + artifact id/version (always 1) + checksum (= the M08 entry
checksum = the M07 collection root). The reader re-derives the root before answering, so a corrupt row
is `L2-M07-MATERIALIZATION-ROOT-MISMATCH`, never a partial answer. Cursors are bound to one artifact.

Published root orderings (public functions, contract-tested against the private algorithms):

* `L2-M07-CHUNK-SET-ROOT-1` — chunk `content_checksum` in chunk order, then
  `excluded:<chunk_set_id>:<element_id>` in source line order.
* `L2-M07-LEXICAL-ROOT-1` — sparse vector checksums (`<I f` pairs) in sealed corpus order
  (chunk sets ascending, chunks in chunk-set order).
* `L2-M07-DENSE-ROOT-1` — `dense-row:v1` row checksums, chunk sets ascending then chunk id.
* lexical profile root = the owner `lexical-profile:v1` fingerprint; vocabulary root = SHA-256 of
  `term\tdf` lines.

Per-line source text (which may be unmasked) and protected handles never leave M07.
Contract tests: `tests/layer2_processing/m07_chunking_embedding/contract/test_l3_materialization_reader_v2.py` and
`test_materialization_reader_compatibility.py`.

Real run (2026-11-18, 120 PDFs): 120/120 steps, 391 chunks; LEXICAL vocabulary 3 693 terms and
DENSE 1024-dimension vectors (bit-identical to the dry run). Retrieval on a 26-question set:
A (lexical) R@1 0.85 / R@5 0.92 / MRR 0.88; B (dense) 0.62 / 0.73 / 0.67; C (RRF k=60) 0.85 / 1.00 /
0.90. M08 checks the chunk citations and vectors of every document (QR-003, QR-008, QR-009).
