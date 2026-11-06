# L2-M07 Chunking & Embedding

M07 deterministically converts exact M04 normalized content—or an explicitly enabled accepted M06
semantic batch—into immutable chunks, citation maps and embedding descriptors. It stages encrypted
chunk/vector payloads through an artifact port. It does not own a vector index, retrieval/search,
M08 review decisions or final publication.

## Implemented local boundary

- Framework-free domain: Unicode code-point spans, structure/dependency packing, safe splitting,
  overlap, rendering/masking, citation coverage, incremental reuse, vector integrity and state
  machines.
- Application/ports: exact preflight, authorization, bounded plan/build/embed/reconcile/stage/seal,
  recovery/review and authorized lineage/artifact reads.
- Adapters: deterministic `TEST_FAKE`, pinned-local and optional allowlisted external interfaces,
  scoped cache, canonical `FLOAT32_LE` shards, encrypted artifact wrapper, owned `m07_*` metadata,
  safe messages/audit and explicit worker/composition gates.
- Public/L5: strict V1 contracts and metadata-only authorized projections; no vector body route.

## Readiness semantics

`TEST_FAKE` is deterministic fixture infrastructure only. It may prove preprocessing, item binding,
partial retry and vector serialization, but it cannot report real-model or final readiness. A real
profile requires an immutable model revision/digest, exact tokenizer fingerprint, dimension and
runtime configuration. Missing configuration is visibly blocked; there is no implicit external or
fake fallback.

`READY` and `COMMITTED` are intermediate M07 states. M08 remains the only final quality/publication
authority. The 2026-11-06 local suite passes contract/domain/security/recovery/resource checks; the
real-model smoke is explicitly skipped until `M07_REAL_EMBEDDING_PROFILE` is supplied, and live
PostgreSQL/object storage/broker/M08/Layer 3 gates remain open.

See `specs/012-l2-m07-chunking-embedding/` and
`integration/layer2/evidence/l2-m07-chunking-embedding-2026-11-06.md`.
