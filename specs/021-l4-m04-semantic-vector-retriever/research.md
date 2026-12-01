<!-- as-built-note -->
> **Ghi chú as-built (2026-12-01).** Nội dung bên dưới là nghiên cứu và phương án được cân nhắc **ở giai đoạn thiết kế**, giữ lại để trình bày lý do lựa chọn. Những điểm hiện thực khác với thiết kế ban đầu:
>
> - Được nối thật bởi `layer4/wiring/` khi `DATA_PLATFORM_ENABLE_LAYER4_UNIFIED_ACCESS_RUNTIME` bật; composition riêng của module mặc định tắt.
> - RRF được chốt thực hiện ở L4-M04, không ở L3-M02.
>
> Hành vi hiện tại xem [spec.md](spec.md) và [plan.md](plan.md).

<!-- as-built-note -->-end
# Research: L4-M04 Semantic / Vector Retriever

**Baseline**: `d6b22672ce6507909dcd849433b5f59c9a441020`
**Purpose**: resolve Phase 0 implementation choices while preserving real producer blockers.

## R-01 - Module shape

**Decision**: stateless `layer4.semantic_retriever` with framework-free domain types, one bounded
application use case, strict public V1 DTOs and public-contract adapters.

**Rationale**: M04 owns request-time retrieval/fusion, not transport, policy, storage or composition.

**Alternatives considered**: logic in M01/M07; a worker/cache; direct L3 repository. These blur
ownership, create revocation risk or violate dependency direction.

## R-02 - Execution aggregate

**Decision**: one execution request represents the selected semantic outcome and contains one
LEXICAL branch, one DENSE branch or both for HYBRID. Branches reference accepted M02 steps and share
one exact binding, authorization, effective filter, candidate depth and deadline.

**Rationale**: HYBRID requires two independent producer calls but one fusion owner and result.

**Alternatives considered**: let M07 join unrelated results; ask L3 for HYBRID; infer branches from
query text. These lose atomic validation or contradict producer ownership.

## R-03 - Query preparation authority

**Decision**: define public lexical and dense preparation ports as required producer dependencies.
M04 validates prepared output but does not embed/copy L2-M07 algorithms.

**Rationale**: L3 accepts prepared weights/vectors, while current L2 code is a materialization API,
not an accepted Layer 4 serving boundary.

**Alternatives considered**: import the L2 evaluator, implement BM25/encoder in M04, accept client
vectors, call an external provider. All violate fidelity, trust or policy.

## R-04 - Snapshot authority

**Decision**: execution carries the exact completed manifest/receipt and L3-M02 projection version
for CURRENT. M04 performs no head lookup or fallback.

**Rationale**: L3 search requires projection version, while current head resolution does not yet
populate it reliably.

**Alternatives considered**: default projection `1`, local "latest", direct metadata-store read.

## R-05 - Authorization pushdown

**Decision**: every mandatory obligation is mapped to an accepted L3 pre-rank filter proof. A
dimension absent from L3's current asset/document/type/classification filter returns
`POLICY_FILTER_UNSUPPORTED` before preparation/search.

**Rationale**: post-top-k filtering changes ranking and can leak denied population behavior.

**Alternatives considered**: over-fetch/post-filter, omit unsupported predicates, retry with a
narrower top-k. All fail closed-security requirements.

## R-06 - Response validation

**Decision**: validate response envelope and all hits atomically: status/mode/profile, dense ordered
ranks, tenant/binding/membership/artifact/filter/classification/evidence identity and finite scores.

**Rationale**: dropping only corrupt hits hides producer integrity failures and changes ranking.

**Alternatives considered**: best-effort subset or convert mismatch to NO_MATCH.

## R-07 - Candidate identity and RRF

**Decision**: identity is `(organization, scope, manifest_id, manifest_version, profile_root,
chunk_id, chunk_version)`. HYBRID score is `Σ 1/(60+rank)` over present modalities; order by fused
score descending then chunk ID ascending. Same-list duplicate or cross-list metadata conflict fails.

**Rationale**: stable, reproducible fusion preserves score namespaces and evidence identity.

**Alternatives considered**: raw-score addition/normalization, text equality, artifact-only identity,
M07-owned second fusion.

## R-08 - Evidence payload

**Decision**: V1 emits exact `EvidencePointerV1` identity and `POINTER_ONLY`; no text or concrete
locator fields exist in the result contract.

**Rationale**: current public L3 search hit has no authorized content/citation-map hydration surface.

**Alternatives considered**: read raw L2/L3 artifacts, include placeholder excerpt/page, assign
hydration to M04 by convention.

## R-09 - Status and degradation

**Decision**: only producer `OK` with zero admitted hits is `NO_MATCH`. Explicit LEXICAL, DENSE or
HYBRID never changes mode. M04 executes an AUTO-derived lexical-only plan only when M02 already
encoded that outcome and warning. REQUIRED/OPTIONAL is copied, not reclassified.

**Rationale**: absence, denial, not-ready, failure and mode substitution have different semantics.

**Alternatives considered**: empty list for all failures; fallback from dense to lexical inside M04.

## R-10 - Retry, deadline and bounds

**Decision**: one call per selected branch per attempt; candidate depth `1..50`, output `1..20`;
retry only declared transient preparation/store failure, within a finite configured count and the
original deadline. No fill-results loop.

**Rationale**: preserves plan cost and bounded operation.

**Alternatives considered**: unbounded retry, page/search until top-k, retry integrity/policy errors.

## R-11 - Approximate search and evaluation

**Decision**: EXACT is the oracle. HNSW paths require explicit capability and report per-query IDs,
rank differences, recall, R@1/R@5/MRR, hardware and profile. Difference is measured, never called
exact parity.

**Rationale**: approximate ranking is expected to differ and requires evidence-based gating.

**Alternatives considered**: hard-code published aggregate metrics or accept synthetic SQLite parity.

## R-12 - Evidence separation and safe operations

**Decision**: schema/unit/fake-port tests are local-candidate evidence. CP03 requires accepted
preparation/policy/snapshot contracts, real pgvector and locked 391-chunk/26-query evidence on one
SHA. Telemetry contains safe references, checksums, status and bounded latency only.

**Rationale**: the constitution forbids synthetic evidence or sensitive diagnostics from supporting
release claims.

**Alternatives considered**: promote fake results; log query/vector/hit payload for debugging;
combine evidence across commits.

## Resolved unknowns and producer blockers

There are no unresolved implementation-choice clarifications. Fail-closed producer blockers remain:
lexical preparation owner, dense preparation owner/policy, L3-M04 projection binding, complete M08
pre-rank mapping, hydration ownership, and real pgvector/locked-corpus evidence. These are recorded
as explicit capability decisions rather than unresolved clarification markers.
