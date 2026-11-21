# L4-M04 producer dependency decision

**Status**: DRAFT / real execution BLOCKED
**Baseline**: `d6b22672ce6507909dcd849433b5f59c9a441020`

M04 does not change another module's contract. Owning producers must accept and version these
requirements before real semantic execution is enabled:

| Dependency | Owner | HEAD gap | Required acceptance |
| --- | --- | --- | --- |
| Lexical query preparation | L2-M07 profile owner + L4 architecture | Materialization vocabulary/profile exists; no L4 serving analyzer/weight port | Versioned analyzer/vocabulary/profile/checksum contract and fixed-query consumer vectors |
| Dense query preparation | L2-M07 profile owner + security/architecture | BAAI/bge-m3 code is internal to materialization | Local policy-approved model/revision/preprocessing/1024/L2 contract; external send forbidden absent approval |
| CURRENT projection binding | L3-M04 | Result field exists but resolver does not reliably populate per-store projection | Verified L3-M02 projection in public binding plus stale/tampered consumer tests |
| Pre-rank obligations | L4-M08 + L3-M02 | Search supports only asset/document/type/classification | Versioned mapping for every mandatory source/row/field/purpose predicate or explicit unsupported outcome |
| Candidate hydration | L3/L2 evidence owner + M06/M07 | Search returns pointer, not masked text/citation-map body | Explicit authorized public owner/contract; until then M04 remains pointer-only |
| Real vector lane | L3-M02 + integration owner | Real PostgreSQL/pgvector/HNSW and locked corpus evidence absent | Disposable real target, 391 chunks/26 queries, EXACT/HNSW metrics and immutable evidence commit |
| M07 handoff | L4-M07 | Semantic candidate consumer not accepted | Preserve M04 identity/scores/pointer and prove no second RRF |

Fail-closed defaults: zero search calls on lossy/missing authority or unsupported policy, no private
imports/direct store reads, no profile/model substitution, no CURRENT/PINNED fallback, no fabricated
hydration, and no explicit-mode degradation. Local fixtures remain `local candidate`; L4-CP03 stays
BLOCKED until all mandatory real gates pass on one SHA.
