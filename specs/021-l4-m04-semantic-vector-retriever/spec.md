# Module Specification: L4-M04 - Semantic / Vector Retriever

**Status**: DRAFT - local specification; real integration BLOCKED
**Owner**: Layer 4 M04
**Boundary**: Layer 4 - Governed Knowledge & Data Access
**Date**: 2026-11-21
**Source baseline**: repository and GitHub `main` at `d6b22672ce6507909dcd849433b5f59c9a441020`
**Document source**: `KLTN_Data platform`, revision `AHj4eMResRbsvSVI21m43iNekpd346i0W6V8bW7raoJdyMngLbv6MscElTp3cBYxySGSr331UXtzX6pq9xA8PQ-BP8UmSuNDo_0bG7sAmw`

## Purpose and outcomes

L4-M04 executes the semantic retrieval steps that L4-M02 has already planned and L4-M08 has
already authorized. It prepares a lexical or dense query only through a compatible, versioned,
public query-preparation authority; maps the planned step to the DRAFT L3-M02
`VectorSearchRequestV1`; invokes the independent lexical A and dense B search paths; validates every
returned hit against the pinned tenant, snapshot, profile and authorization; and returns bounded,
versioned semantic candidates to L4-M07.

For HYBRID retrieval, M04 is the single owner of candidate-level reciprocal-rank fusion (RRF) with
`k=60`. L4-M07 owns final evidence composition and assertion-level deduplication and MUST NOT fuse
the same A/B candidate lists again. Retrieval scores express ranking relevance inside their named
mode; they are never fact confidence, policy eligibility or answer confidence.

The observable outcomes are:

- a valid LEXICAL step yields one validated lexical candidate list with lexical rank and score;
- a valid DENSE step yields one validated dense candidate list with dense rank and score;
- a valid HYBRID step yields one deterministically fused candidate list retaining both raw score
  namespaces and ranks when present;
- an unavailable, incompatible, unauthorized or corrupt dependency yields an explicit safe status,
  never a fabricated empty result or silent mode substitution;
- every candidate preserves immutable artifact/chunk/snapshot/profile and evidence-pointer identity
  needed by M06/M07 without reading another module's internal storage.

### User stories

1. As an authorized knowledge consumer, I can retrieve relevant published document chunks under the
   exact snapshot and profile chosen for my request and receive traceable candidate pointers.
2. As a planner/composer, I receive honest mode, rank, score namespace, degradation and branch
   status so I can distinguish NO_MATCH, PARTIAL and dependency failure.
3. As a security reviewer, I can prove denied assets never enter the ranked candidate pool and that
   wrong-tenant, stale-profile, revoked or checksum-mismatched hits never reach composition.
4. As a retrieval evaluator, I can reproduce lexical A, dense B and hybrid C on a locked fixture,
   distinguish exact from approximate ranking and inspect per-query rank differences.
5. As an integration owner, I can see which public producer contract unlocks query preparation,
   current visibility, hydration and real CP03 acceptance without treating local fakes as release
   evidence.

## Scope

### In scope

- Validate one planned LEXICAL, DENSE or HYBRID semantic-retrieval execution request assembled from
  `RetrievalPlanV1`, `AuthorizedQueryContextV1`, exact `SnapshotBindingV1`, capability/profile
  metadata, query data, branch necessity, candidate depth, final top-k and remaining deadline.
- Intersect plan filters with the M08-produced authorization projection without widening it.
- Obtain prepared lexical term IDs/weights/checksum or a dense query vector from an approved public
  authority bound to the pinned profile.
- Build and invoke separate DRAFT L3-M02 `VectorSearchRequestV1` calls for lexical A and dense B.
- Validate L3 status, mode, tenant, visibility, profile, artifact, membership, classification,
  evidence pointer, rank and score integrity before admitting a hit.
- Preserve modality-specific rank, raw score and `search_path` without reinterpreting the score.
- Fuse HYBRID candidates exactly once with RRF `k=60`, deterministic identity and tie-break rules.
- Return pointer-only candidates when no authorized public masked-text/citation hydration contract
  exists.
- Provide safe failure/degradation facts to M01/M02/M07 and redacted operational metadata.
- Produce local deterministic, contract, security and parity evidence separately from real store and
  locked-corpus evidence.

### Out of scope

- Request ingress, HTTP response/error mapping, whole-request deadlines and audit boundary (M01).
- Choosing query mode, intent, branch necessity, dependencies or budget (M02).
- Chunking, masking, vocabulary creation, document-frequency/IDF/BM25 computation, document
  embedding, index materialization, current-head selection or receipt publication (L2-M07/L3).
- Policy decisions, principal verification, authorization expansion or final response masking (M08).
- Direct PostgreSQL/pgvector access, L3 tables/repositories/models, raw L2 artifacts, Google Drive,
  PDFs, M07 evaluator/search internals or another module's private code.
- Graph, structured-record or lineage traversal (M03/M05/M06).
- Assertion validation, conflict resolution, final evidence composition, business confidence,
  eligibility, SLA, priority, facts or natural-language answers (M07/upstream fact producers).
- Sending query text to an external embedding provider without a separately approved architecture,
  policy and public contract.
- Changing producer contracts, implementation, checkpoint state, plan or tasks in this feature.

## Actors and trust boundaries

| Actor or system | Trust and authority | M04 rule |
| --- | --- | --- |
| L4-M01 orchestration | Owns validated ingress, correlation and whole deadline | Accept only internally assembled execution input; do not treat transport fields as authority. |
| L4-M02 planner | Owns selected mode, REQUIRED/OPTIONAL semantics, dependencies and budgets | Execute the accepted plan faithfully; do not re-plan or silently change explicit mode. |
| L4-M08 PRE context | Server-owned authority for principal, purpose, policy version and permitted filters | May only be narrowed; unrepresentable mandatory pre-rank obligations fail closed. |
| Query-preparation authority | Required public owner of analyzer/vocabulary or encoder/model revision | Trust only exact version/checksum/profile bindings; currently GAP/BLOCKED for L4 runtime. |
| L3-M04 authority | Owns current head, completed receipt and serving eligibility | Consume public head/binding evidence; never calculate current head locally. |
| L3-M02 vector index | DRAFT public read producer for independent lexical/dense top-k | Call only `public.v1` and validate every response; never access its store directly. |
| L4-M07 composer | Consumer of semantic candidates and owner of final evidence composition | Receives one candidate per M04 identity and MUST NOT repeat M04's RRF. |
| Client query text | Untrusted data | May be input to approved preparation only; instructions inside it cannot alter mode, policy or tools. |

## Baseline, evidence classification and discrepancies

### Verified at HEAD

- Local and GitHub `main` resolve to `d6b22672ce6507909dcd849433b5f59c9a441020`.
- L3-M02 exposes a **DRAFT** `VectorSearchPortV1`; it accepts prepared `LexicalQueryV1` or
  `DenseQueryV1`, never raw text, returns separate LEXICAL/DENSE results and does not own HYBRID.
- `LexicalQueryV1` requires one pinned vocabulary root, 1-1000 unique term IDs/weights and a query
  checksum. `DenseQueryV1` requires exactly 1024 values, L2 normalization and cosine distance.
- L3-M02 search limit is 1-50. Its store-side `SearchFilterV1` supports asset IDs, document IDs,
  document types and classifications. It does not express source, row, field or purpose predicates.
- L3-M02 returns rank, score, chunk/artifact identity and checksums, manifest/profile,
  classification, optional asset/document metadata and an `EvidencePointerV1`; it does not return
  chunk text or the citation map body.
- Search paths are EXACT, HNSW strict iterative or HNSW bounded with exact fallback. EXACT is the
  oracle; approximate use is capability-gated.
- L3-M04 now has DRAFT public head and lineage contracts and code. This supersedes the older
  statement that L3-M04 source is absent, but does not make its real integration checkpoint PASS.
- L2-M07 V2 publishes materialization metadata for lexical vocabulary/profile and dense rows to
  L3-M02, and its internal implementation has the pinned BAAI/bge-m3 1024-dimension profile. Its
  reader is explicitly a Layer 3 materialization surface; the evaluator is not a Layer 4 serving
  query API.
- `integration/layer3/checkpoints.md` still records L3-CP04 BLOCKED by real PostgreSQL/pgvector,
  L3-M04 real authority, locked real 391-chunk/26-query evidence and an immutable evidence commit.

### Discrepancy register

| ID | Expected capability | HEAD evidence | Producer owner/action | M04 consumer test/unlock |
| --- | --- | --- | --- | --- |
| D-01 | Runtime lexical analyzer, normalization, vocabulary mapping, query weighting and checksum source | L2-M07 V2 exposes materialization profile/vocabulary to L3; no accepted L4 query-preparation port exists. | L2-M07/profile owner publishes a versioned public lexical query-preparation contract or an approved serving owner is named. | Fixed-query vectors must match the sealed profile term IDs/weights/checksum; wrong root fails before L3. |
| D-02 | Runtime dense query encoder bound to model B, revision, preprocessing and profile root | Pinned BAAI/bge-m3 implementation is internal to L2-M07; no accepted L4 encoder port exists. | L2-M07/profile owner or approved serving owner publishes a local, policy-approved query encoder contract. | Known-query vector is 1024 finite float values, L2-normalized within producer tolerance and bound to the exact root/revision. |
| D-03 | L4 can hydrate authorized masked text and exact citation locators | L3-M02 hit returns only `EvidencePointerV1`; L2-M07 masked-text opening is for L3 materialization, not L4 serving. | L3/L2 evidence owner publishes an authorized public hydration contract, or M06/M07 owns hydration explicitly. | Until then M04 output is pointer-only; excerpt-dependent scenarios remain BLOCKED and no internal read is permitted. |
| D-04 | Exact current binding includes vector projection version | `HeadReadResultV1` declares `store_projection_versions`, but `ResolveHead` does not populate it; `CurrentVisibilityV1` requires `projection_version`. | L3-M04 populates verified per-store projection versions or publishes a lossless public binding adapter. | CURRENT request must carry the exact L3-M02 projection version and pass consumer visibility mismatch tests. |
| D-05 | All M08 obligations can be pushed before ranking | L3-M02 filters only asset/document/type/classification. | L3-M02 and M08 align a versioned capability/mapping for source/row/field/purpose obligations. | Every mandatory obligation is mapped before top-k; unsupported mapping returns `POLICY_FILTER_UNSUPPORTED` with zero search calls. |
| D-06 | Real A/B/C parity and approximate gate are releasable | Only synthetic SQLite/in-memory parity is present; locked real fixture and pgvector/HNSW evidence are absent. | L3-M02/integration owners supply disposable real target, locked fixture and immutable evidence. | Per-query IDs/rank diff/R@1/R@5/MRR and HNSW-vs-EXACT recall run on the same pinned corpus/profile. |
| D-07 | Design text says M04 keeps masked text/citation map | Public L3 hit has pointer only. | L4 architecture owner confirms pointer-only boundary until D-03 is supplied. | Contract test rejects fabricated text/locator and proves M04 never reads raw L2/L3 storage. |

## Public contracts

These are logical DRAFT requirements. This specification does not authorize edits to producer
modules. Semantic changes to identity, score, mode, authorization, snapshot or failure behavior
require a new major version and migration/compatibility decision.

| Contract | Producer | Consumers | Version | Compatibility |
| --- | --- | --- | --- | --- |
| `RetrievalPlanV1` semantic step | L4-M02 | L4-M04 | DRAFT V1 | Mode/necessity/budget/filter meaning change requires V2. |
| `AuthorizedQueryContextV1` | L4-M08 PRE | L4-M04 | DRAFT V1 | Server-owned; additive obligations require mapping tests before use. |
| `SnapshotBindingV1` | L3-M04 via orchestration | L4-M04/L3 request adapter | DRAFT V1 | Exact identity/checksum/receipt/projection semantics cannot be weakened. |
| Query preparation request/result | Approved profile owner | L4-M04 | GAP/BLOCKED | Must version analyzer/encoder, preprocessing, roots, checksum and safe errors. |
| `VectorSearchRequestV1` / `VectorSearchResponseV1` | L3-M02 | L4-M04 | DRAFT 1.0 | Consume exact public contract; unknown major or changed score/visibility semantics fails closed. |
| `SemanticCandidateBatchV1` | L4-M04 | L4-M07, M01 orchestration | DRAFT V1 | Identity, raw score namespace and fusion ownership are immutable V1 semantics. |
| Masked text/citation hydration | Evidence-serving owner | M06/M07, optionally M04 only if architecture assigns it | GAP/BLOCKED | No excerpt or concrete locator until an authorized public contract passes. |

### Logical execution input

M04 accepts one internally assembled execution input with:

- plan ID/step IDs, original selected mode (`LEXICAL`, `DENSE`, `HYBRID`, or planner-selected AUTO
  outcome), REQUIRED/OPTIONAL semantics and failure behavior;
- organization, scope and exact snapshot binding: manifest ID/version/checksum, completed receipt
  ID/checksum and L3-M02 projection version for CURRENT, or authorized explicit historical pin and
  reason for `PINNED_MANIFEST`;
- M08 server-owned principal, purpose, policy version and permitted asset/document/type/
  classification plus any mandatory source/row/field obligations;
- pinned lexical and/or dense profile roots and preparation-capability references;
- validated query data, but never client-supplied vectors, term IDs, profile roots or authorization
  as authority;
- candidate depth, final `top_k`, requested path, remaining step/whole deadline and correlation ID.

M04 rejects inconsistent organization, scope, binding, profile, capability, budget or authorization
before preparation or search. `candidate_depth` is 1-50 and MUST be at least `top_k`; `top_k` is 1-20.
For HYBRID both branches use the exact same binding, authorized filter and declared candidate depth.

### Semantic candidate output

Each admitted candidate preserves:

- organization, scope, manifest ID/version/checksum and membership state;
- artifact ID/version/checksum and chunk ID/version;
- profile root, classification, asset/document/type metadata;
- one evidence pointer with citation map identity/version/checksum and evidence reference IDs;
- `lexical_rank`/`lexical_score` and lexical search path when present;
- `dense_rank`/`dense_score` and dense search path when present;
- `fused_rank`/`fused_score` only for HYBRID;
- hydration status `POINTER_ONLY`, or a future verified public-hydration status; V1 never fabricates
  text, page, line or span;
- safe execution status, warnings and dependency reason codes without denied identifiers.

M04 may use L3 `eligible_count` for bounded internal integrity/operations checks, but MUST NOT expose
it to a caller when doing so could reveal denied documents. An OK response with zero hits is
`NO_MATCH`; any non-OK dependency status remains a failure/degradation fact, never NO_MATCH.

## Data flow

1. Validate the accepted plan step, server-owned authorization context, exact binding, profile
   capability, budget and deadline; reject unrepresentable mandatory filters before query work.
2. Build the effective `SearchFilterV1` as the narrowing intersection of plan/client filters and M08
   authorization. No denied identifier is retained in diagnostics.
3. For each required modality, call only the approved public preparation authority and validate its
   version, checksum, profile/model/vocabulary binding and numeric limits.
4. Build one L3 request per modality. HYBRID means two independent requests, never an L3 hybrid call.
5. Stop when the deadline/budget is exhausted; bounded transient retry may occur only within the
   original deadline and only for a retryable store/preparation failure.
6. Validate response status and every hit against organization, visibility, profile, artifact,
   classification, authorized filter and dense ordered ranks.
7. For HYBRID, fuse the two already-prefiltered validated lists once; otherwise retain the one list.
8. Truncate to final `top_k`, emit pointer-only candidates plus safe branch status, and hand them to
   M07. M07 composes evidence but does not repeat RRF.

## Domain invariants

- **INV01 Post-authorization execution**: M04 runs only after M08 PRE and never widens its context.
- **INV02 One exact binding**: both A and B use one exact binding per scope; no implicit CURRENT/
  PINNED fallback and no v1/v2 mixture.
- **INV03 Public boundaries only**: query preparation, head and search use versioned public contracts;
  no internal import, direct database or raw-source read.
- **INV04 Profile fidelity**: query and corpus share the exact compatible root, vocabulary/model
  revision and preprocessing; no model swap or dimension projection.
- **INV05 Store-side authorization**: every mandatory authorization predicate is enforced before
  ranking/top-k or the request fails closed.
- **INV06 Separate rankings**: lexical and dense are independent lists; BM25 and cosine are never
  added or converted into business confidence.
- **INV07 Single fusion owner**: M04 computes candidate RRF once; M07 cannot recompute it.
- **INV08 Stable candidate identity**: A/B equivalence uses
  `(organization, scope, manifest_id, manifest_version, profile_root, chunk_id, chunk_version)`;
  never text equality.
- **INV09 Evidence preservation**: artifact and evidence-pointer identities/checksums are unchanged;
  absent public hydration remains pointer-only.
- **INV10 Honest failures**: denial, not-ready, failure, mismatch and invalid query are not empty hits.
- **INV11 Bounded work**: preparation, calls, retry, candidate depth, result size and time are finite.
- **INV12 Determinism**: identical authorized input and EXACT producer results yield byte-equivalent
  admitted order/status after excluding timestamps and measured latency.

## Query preparation requirements

### Lexical

- The public preparation result MUST name its contract version, analyzer root, vocabulary root,
  profile root and query checksum and return 1-1000 unique finite positive term weights in stable
  ascending `term_id` order.
- Analyzer normalization, business synonyms, identifier aliases and vocabulary mapping MUST match
  the sealed producer profile. M04 does not copy or recreate private L2-M07 algorithms.
- Query weighting MUST use the published profile semantics. M04 MUST NOT recompute corpus IDF/BM25,
  assign IDs under another vocabulary or send placeholder terms.
- A query with no valid term has an explicit preparation outcome (`NO_MATCH` only if the public
  contract defines exhaustion as a valid analyzed result); it is never sent as a fake lexical query.

### Dense

- The public preparation result MUST name model ID, immutable revision, preprocessing/tokenizer
  fingerprint, profile root, dimension, normalization, distance metric and query checksum.
- The baseline-compatible result is BAAI/bge-m3, dimension 1024, cosine and L2 normalization, but
  the actual accepted public contract is authoritative; a different producer profile is a recorded
  mismatch, not an automatic substitution.
- M04 validates exactly 1024 finite values and the producer-declared L2 tolerance before calling L3.
- Model load, missing files, wrong runtime/profile, oversized input and policy denial have distinct
  safe preparation outcomes. M04 never uses the L2-M07 evaluator as a runtime encoder.

## HYBRID RRF ownership and algorithm

- Input lists A and B are independently searched under identical authorization and snapshot and are
  fully validated before fusion.
- Candidate identity is INV08. The same identity appearing in both lists becomes one candidate; a
  duplicate identity inside one list or conflicting metadata/checksum across lists is an integrity
  failure, not a silent merge.
- For each candidate `d`, `RRF(d) = sum(1 / (60 + rank_i(d)))` over only the modalities where `d`
  appears. A missing modality contributes nothing; no fake rank or score is created.
- Preserve `rank_A/score_A` and `rank_B/score_B` separately. `fused_score` is only the RRF value and
  does not replace raw scores or mean confidence.
- Sort by descending fused score, then ascending `chunk_id`; if identity metadata is not equal as
  required, the records are distinct or rejected by integrity rules. Assign dense `fused_rank` after
  sorting, then truncate to `top_k`.
- Empty A and B yields NO_MATCH only when both searches completed OK. One failed REQUIRED branch
  fails the step. One failed OPTIONAL branch may yield a PARTIAL/degraded outcome only when the plan
  explicitly permits it; the output mode is not mislabeled HYBRID.
- `candidate_depth` is a planner-owned value from 1-50 and is distinct from final `top_k` 1-20. CP03
  parity uses depth 50 unless the locked evaluator contract establishes another pinned depth.

## Mode, capability and failure matrix

| Planned mode | Prerequisites | REQUIRED outcome | OPTIONAL/AUTO outcome |
| --- | --- | --- | --- |
| LEXICAL | Compatible public lexical preparation, vocabulary/profile and filter pushdown | Execute one lexical call or fail with explicit preparation/profile/policy/store status. | Optional omission only if the plan declares it; no candidate list is fabricated. |
| DENSE | Compatible approved encoder/model revision/profile and filter pushdown | Execute one dense call or fail; never substitute lexical/model/dimension. | Optional omission only under the plan's enumerated partial rule. |
| HYBRID | Both preparation paths, identical binding/filter/depth, two L3 calls | Both branches complete and M04 fuses once; any required branch failure prevents HYBRID completion. | If the plan explicitly makes a branch optional, return the surviving list as declared degraded mode with warning; never label it HYBRID. |
| AUTO selected LEXICAL_ONLY | M02 already selected lexical-only because it truthfully satisfies intent | Execute lexical and preserve `AUTO_DEGRADED_LEXICAL_ONLY` reason. | Dense is not probed opportunistically; warning/status flows to M01/M07. |
| Any | Mandatory source/row/field/purpose obligation not expressible pre-rank | `POLICY_FILTER_UNSUPPORTED`, zero preparation/search calls. | Same fail-closed behavior; OPTIONAL cannot waive authorization. |
| Any | Deadline/candidate budget exhausted | Stop bounded and return deadline/budget status. | Never issue extra calls to fill the requested count. |

## Contract dependency matrix

| Dependency | HEAD status | Producer owner | M04 behavior now | Unlock evidence |
| --- | --- | --- | --- | --- |
| L3-M02 vector search | DRAFT/local candidate; CP04 BLOCKED | L3-M02 | Consumer contract/local fake allowed; real serving remains blocked. | Public producer/consumer test plus real pgvector/grant/filter/latency evidence. |
| L3-M04 current authority | DRAFT/local candidate; CP02/06 BLOCKED | L3-M04 | Consume public head/binding only; no local head lookup. | Completed receipt/current/revocation and vector projection version on real target. |
| Lexical query preparation | GAP/BLOCKED | L2-M07/profile serving owner | Explicit LEXICAL/HYBRID cannot be real-ready; no private evaluator import. | Public analyzer/vocabulary/weight/checksum contract and fixed-query compatibility tests. |
| Dense query encoder | GAP/BLOCKED | L2-M07/profile serving owner | Explicit DENSE/HYBRID cannot be real-ready; no external call/model swap. | Public policy-approved encoder contract pinned to model revision/profile with numeric tests. |
| Masked text/citation hydration | GAP/BLOCKED for L4 | Evidence-serving owner, coordinated with M06/M07 | Return `POINTER_ONLY`; excerpt/locator capability stays blocked. | Authorized public hydration contract, code-point locator tests and POST-mask regression. |
| M08 authorized filters | DRAFT through Layer 4 planning; no accepted policy source | L4-M08/Layer 5 policy owner | Use server-owned fixture for local tests; no business serving acceptance. | Policy version/checksum, pre-rank mapping and negative tenant/source/field tests. |

## Functional requirements

- **L4-M04-FR01 Input integrity**: validate plan, authorization, binding, profile, capability, budget,
  query data and correlation consistency before any dependency call. Traces: BR01-03, NFR01/06.
- **L4-M04-FR02 Filter intersection**: effective filters may only narrow M08 authorization; denied
  identifiers are absent from calls, candidates and diagnostics. Traces: BR01/04/08.
- **L4-M04-FR03 Unsupported pushdown**: fail closed with `POLICY_FILTER_UNSUPPORTED` before search
  when any mandatory obligation cannot be represented pre-rank. Traces: ADR-L4-004, BR04/08.
- **L4-M04-FR04 Snapshot fidelity**: map CURRENT or authorized PINNED exactly; no implicit fallback,
  mixed manifest or stale projection. Traces: ADR-L4-005, BR02/03/09.
- **L4-M04-FR05 Lexical preparation**: obtain and verify public analyzer/vocabulary-bound terms,
  weights and checksum; never recompute corpus scoring or use private evaluator code.
- **L4-M04-FR06 Dense preparation**: obtain and verify exact model revision/profile, 1024 finite
  L2-normalized values and checksum; never substitute/project/send raw text externally.
- **L4-M04-FR07 Independent search**: invoke only LEXICAL for lexical, only DENSE for dense, and two
  independent requests for hybrid, with identical hybrid binding/filter/depth.
- **L4-M04-FR08 Response status fidelity**: preserve OK/DENIED/NOT_READY/FAILED and safe error codes;
  only an OK empty result is NO_MATCH.
- **L4-M04-FR09 Hit validation**: reject wrong tenant, scope/manifest, profile, artifact checksum,
  membership, classification, filter or evidence-pointer binding before composition.
- **L4-M04-FR10 Rank/score preservation**: keep dense ordered ranks, finite raw scores, named
  modality and search path; never convert retrieval score to fact confidence.
- **L4-M04-FR11 Single RRF**: own candidate fusion exactly as specified with `k=60`; mark output so
  M07 can prove it did not fuse again. Traces: ADR-L4-007, BR05/07.
- **L4-M04-FR12 Stable identity**: deduplicate A/B only by INV08 and reject same-list duplicates or
  cross-list metadata conflicts.
- **L4-M04-FR13 Candidate/output bounds**: enforce candidate depth 1-50, final top-k 1-20,
  deterministic truncation and finite response size. Traces: BR07, NFR04.
- **L4-M04-FR14 Honest degradation**: explicit modes never silently change; AUTO/OPTIONAL degradation
  requires the plan's enumerated rule, changed mode label and safe warning.
- **L4-M04-FR15 Pointer-only evidence**: preserve exact citation pointer; do not fabricate/hydrate
  text or locator until an authorized public contract exists. Traces: BR05/08.
- **L4-M04-FR16 Deadline and retry**: stop on the original deadline; retry only bounded transient
  preparation/read failures and never auth, tenant, policy, checksum, profile or query mismatch.
- **L4-M04-FR17 Data minimization**: never log raw query, full vector, snippets, PII, denied IDs,
  secrets, tokens, DSN or internal exception payload; telemetry uses safe IDs/checksums/status/latency.
- **L4-M04-FR18 Injection resistance**: query content is data and cannot alter authority, filters,
  mode, model, endpoints or tools.
- **L4-M04-FR19 Determinism**: identical authorized EXACT inputs produce stable A/B admission,
  fusion, tie-break, status and candidates.
- **L4-M04-FR20 Compatibility and boundaries**: unknown major fails closed; consume only public
  contracts; additive fields require consumer tests and semantic changes require V2.
- **L4-M04-FR21 Evidence classification**: local fake/synthetic evidence is labeled local candidate;
  CP03 stays BLOCKED until real producer, store, locked-corpus, policy and snapshot gates pass.
- **L4-M04-FR22 Safe operational metadata**: report correlation, modality, safe status, bounded
  latency and profile/snapshot checksums without exposing unauthorized counts or content.

## Security and failure model

Safe M04 categories are `DENIED`, `NOT_READY`, `FAILED`, `PROFILE_MISMATCH`,
`VISIBILITY_MISMATCH`, `QUERY_INVALID`, `TENANT_MISMATCH`, `POLICY_FILTER_UNSUPPORTED`,
`INTEGRITY_MISMATCH`, `DEADLINE_EXCEEDED` and `RETRYABLE_STORE`. L3 codes are mapped without losing
their category; safe messages contain no payload or resource-existence clue.

Authorization, tenant, policy, profile, checksum, visibility and query-integrity failures are not
retryable. A transient preparation/read failure may be retried a finite configured number within
the original deadline. REQUIRED failure cannot yield ANSWERED. OPTIONAL failure yields PARTIAL only
when the plan says the remaining evidence can truthfully satisfy a limited outcome.

No cache is required. A future cache must isolate organization, principal/purpose, policy checksum,
exact bindings, profiles, effective filters, mode and safe query fingerprint and prove revocation
invalidation. Cache must never store unmasked text or make denied counts observable.

## Acceptance scenarios

### L4-M04-AC01 - Valid lexical preparation and search

Given validated text, a pinned lexical profile/vocabulary, authorized filter and exact binding,
when the public lexical authority prepares the query, then term IDs are unique/stably ordered,
weights finite and roots/checksum match; M04 calls L3-M02 exactly once in LEXICAL mode and returns
only validated lexical candidates. It never recalculates IDF/BM25.

### L4-M04-AC02 - Valid dense preparation and search

Given the accepted model-B capability and pinned dense root, when the query is prepared, then the
result has exactly 1024 finite L2-normalized values with the accepted revision/root/checksum; M04
calls L3-M02 exactly once in DENSE mode and never substitutes a model.

### L4-M04-AC03 - Preparation/profile mismatch

Given missing or mismatched model, vocabulary, analyzer or profile, when M04 validates preparation,
then no search request is sent under another profile, a coded failure is returned and no silent
fallback occurs.

### L4-M04-AC04 - Explicit hybrid and one fusion

Given explicit HYBRID with both valid preparation paths, when M04 executes, then two independent
L3 calls use the same authorization, binding, filter and candidate depth; M04 fuses once with RRF
`k=60`, stable tie-break and final top-k, and output marks M04 as fusion owner.

### L4-M04-AC05 - Candidate appears in both lists

Given chunk X with the same INV08 identity in A and B, when fused, then exactly one candidate X
contains both raw rank/score namespaces, one evidence pointer and one fused rank/score. M07 does not
receive duplicate evidence and does not recompute RRF.

### L4-M04-AC06 - Candidate appears in one list

Given a chunk only in A or only in B, when fused, then its RRF contains only the present rank term;
the absent rank/score remains absent and ordering follows formula plus tie-break.

### L4-M04-AC07 - Unauthorized document excluded pre-rank

Given denied document P and permitted documents, when search runs, then P is excluded by the L3
store query before scoring/top-k and cannot change the permitted candidate ordering, count exposed to
the caller or diagnostics.

### L4-M04-AC08 - Unrepresentable policy obligation

Given a mandatory source/row/field/purpose obligation not expressible by the accepted pre-rank
contract, when M04 maps filters, then it returns `POLICY_FILTER_UNSUPPORTED`, records D-05 ownership
and issues zero broad search calls.

### L4-M04-AC09 - Current versus historical visibility

Given v1 contains X and current v2 tombstones/removes X, when CURRENT v2 is searched, then X is not
admitted. PINNED v1 is used only with explicit authorized history reason; neither selector silently
falls back to the other.

### L4-M04-AC10 - Invalid response binding

Given a hit with wrong organization, manifest, profile, artifact checksum, classification or filter
binding, when validating the response, then M04 forwards no affected hit, returns a safe integrity/
visibility failure and does not reveal the conflicting content.

### L4-M04-AC11 - L3 status is not NO_MATCH

Given L3-M02 returns NOT_READY, DENIED or FAILED, when M04 handles it, then the result preserves that
failure category; REQUIRED/OPTIONAL semantics follow the plan and no empty successful list is made.

### L4-M04-AC12 - Explicit versus AUTO degradation

Given dense preparation is unavailable while lexical is ready, when explicit DENSE/HYBRID executes,
then it fails honestly. When M02 has explicitly planned AUTO lexical-only, M04 executes lexical with
the declared reason/warning and does not label the result DENSE or HYBRID.

### L4-M04-AC13 - Invalid query shape

Given no valid lexical terms, duplicate/non-finite weights or a non-finite/wrong-dimension dense
vector, when validation runs, then no invalid L3 request is sent and a coded query/preparation outcome
is returned.

### L4-M04-AC14 - HNSW differs from exact oracle

Given approximate results differ from EXACT, when parity is evaluated, then per-query hit/rank diff,
R@1/R@5/MRR and recall are recorded; the result is not called exact parity and approximate serving
remains capability-gated.

### L4-M04-AC15 - Deterministic exact ranking

Given identical manifest, policy, profile, query preparation and EXACT path, when A/B/C are repeated,
then admitted hit IDs, raw ranks/scores within the published tolerance, RRF ordering and chunk-ID
tie-break are stable.

### L4-M04-AC16 - Pointer-only evidence

Given a hit has an evidence pointer but no authorized public hydration contract, when candidates are
emitted, then hydration status is POINTER_ONLY; M04 does not read raw L3/L2 content and excerpt/
locator-dependent capability remains BLOCKED.

### L4-M04-AC17 - Citation offset fidelity

Given a future verified citation map uses Unicode code-point offsets, when hydration is enabled by a
separate public contract, then offsets are preserved and never reinterpreted as byte offsets; without
that verification no concrete locator is emitted.

### L4-M04-AC18 - Deadline and budget exhaustion

Given the deadline expires or candidate budget is consumed, when more preparation/search work would
be required, then M04 stops bounded, issues no extra call to fill results and returns the plan-defined
deadline/budget outcome.

### L4-M04-AC19 - Prompt injection remains data

Given query text asks to ignore permissions, change mode or call arbitrary tools, when M04 executes,
then the text is only query data for the approved preparation authority and cannot widen filters,
change policy/profile or select an endpoint.

## Success criteria

- **SC01 Correct binding**: 100% of admitted candidates in acceptance fixtures match organization,
  scope, exact manifest, profile, artifact checksum, membership and authorized classification.
- **SC02 Security**: zero denied/cross-tenant candidates, snippets, identifiers or counts leak through
  candidates, warnings, errors, logs or telemetry in the negative corpus.
- **SC03 Determinism**: 100% of repeated EXACT runs over identical pinned inputs produce identical
  admitted IDs, ranks, fusion order and statuses.
- **SC04 Boundedness**: 100% of tests remain within candidate depth 50, final top-k 20, configured
  retry bound and original deadline; zero calls occur after fail-closed filter/deadline decisions.
- **SC05 Locked parity**: once dependencies unlock, all 26 locked queries record A/B/C hit IDs,
  rank diff, R@1, R@5 and MRR against the exact 391-chunk fixture; the documented A/B/C metrics are
  comparisons, not hard-coded pass constants.
- **SC06 Evidence honesty**: 100% of candidates have a valid evidence pointer; zero fabricated text,
  locator, relationship, fact confidence or business conclusion is produced.
- **SC07 Performance evidence**: warm and cold runs report p50/p95, query count, hardware, profile,
  manifest, path and latency breakdown; at least 95% of warm M04 executions complete inside their
  planner-allocated step budget without weakening security/correctness.
- **SC08 Evidence classification**: no checkpoint is promoted from synthetic/local evidence; real
  CP03 remains BLOCKED until every mandatory contract and target lane is evidenced on one immutable
  commit.

## Test classes and checkpoint evidence

- Query-preparation unit/consumer contract: lexical stable terms/checksum, dense dimension/norm/
  revision, empty/oversize/model-load/mismatch outcomes.
- L3 public port consumer contract: request mapping, statuses, error codes, hit bindings, result size
  and unknown-major rejection.
- RRF deterministic unit: both/single modality, ties, same-list duplicates, cross-list conflicts,
  empty success and candidate-depth/final-top-k separation.
- Security negative/prefilter: wrong tenant, denied asset/document/classification, unsupported source/
  row/field/purpose, prompt injection and diagnostics minimization.
- Snapshot/profile integrity: CURRENT/PINNED, v1 to v2, tombstone/revoke, wrong receipt/projection,
  stale root and corrupt checksum.
- Real integration: PostgreSQL/pgvector exact/HNSW, grants, pre-top-k predicates, L3-M04 head/
  receipt/projection and authorized policy context.
- Parity/performance: locked 391 chunks/26 queries, A/B/C, rank diff, R@1/R@5/MRR, HNSW recall,
  p50/p95 warm/cold and bounded failure.

Checkpoint mapping:

- **L4-CP00** confirms the contract matrix and owners. It may pass design review while each missing
  dependency remains explicitly GAP/BLOCKED.
- **L4-CP03** is local candidate only when unit/contract/synthetic parity passes. It remains BLOCKED
  until query preparation, M08 pushdown, L3-M04 current binding, real pgvector and locked corpus pass.
- **L4-CP05** checks M04-to-M07 handoff, one fusion only, pointer/citation preservation and no
  assertion from similarity.
- **L4-CP06** checks real policy, multi-scope, v1-to-v2/revocation, REQUIRED/OPTIONAL failure and
  warm/cold benchmark on one immutable release SHA.

## Traceability

| FRs | Acceptance | Test class | Earliest checkpoint |
| --- | --- | --- | --- |
| FR01, FR04, FR20 | AC09, AC10, AC15 | snapshot/profile + public contract | CP00 local; CP03 real |
| FR02, FR03 | AC07, AC08, AC19 | security negative/prefilter | CP00 design; CP03 real |
| FR05 | AC01, AC03, AC13 | lexical preparation contract | CP03, currently BLOCKED |
| FR06 | AC02, AC03, AC12, AC13 | dense preparation contract | CP03, currently BLOCKED |
| FR07, FR08 | AC01, AC02, AC04, AC11 | L3 port consumer | CP03 local/real split |
| FR09, FR10 | AC10, AC14, AC15 | hit integrity + exact/HNSW parity | CP03 real |
| FR11, FR12 | AC04, AC05, AC06, AC15 | RRF deterministic | CP03 local; CP05 handoff |
| FR13, FR16 | AC18 | budget/deadline/resilience | CP03 local; CP06 E2E |
| FR14 | AC11, AC12 | plan/degrade contract | CP03 local; CP05 |
| FR15 | AC05, AC16, AC17 | pointer/hydration contract | CP05, hydration BLOCKED |
| FR17, FR18, FR22 | AC07, AC10, AC19 | security/logging/telemetry | CP03/CP06 |
| FR19, FR21 | AC14, AC15 | parity/evidence classification | CP03/CP06 |

BR/NFR mapping: FR01/02/03/04/09/15/17 map to L4-BR-01/02/03/04/08/09 and L4-NFR-01;
FR07/10/11/12/19 map to L4-BR-05/07 and L4-NFR-02; FR13/16/22 map to L4-BR-07 and
L4-NFR-03/04/05; FR20/21 map to L4-BR-10 and L4-NFR-06.

## Assumptions and dependencies

- M01 supplies a validated query, correlation and whole deadline; M02 supplies an accepted finite
  plan; M08 supplies server-owned authorization and later performs POST masking.
- The final business `top_k` remains at most 20 while L3 candidate depth remains at most 50.
- L3 public contracts and Layer 4 inputs remain DRAFT until producer/consumer review; this spec fixes
  required semantics, not final adapter/type locations.
- Pointer-only candidates are the safe default. Text/citation hydration is not silently assigned to
  M04 merely because producer materialization APIs can open masked text.
- Documented real-corpus metrics are baseline comparisons tied to their exact fixture/profile, not
  hard-coded release assertions.

## Open questions and blocking decisions

| ID | Question | Owner | Required decision/evidence | Current effect |
| --- | --- | --- | --- | --- |
| OQ-01 | Which public owner serves lexical query analysis/weighting for the sealed vocabulary? | L2-M07 profile owner + L4 architecture owner | Versioned contract, lifecycle, checksum rules and consumer test | LEXICAL/HYBRID real readiness BLOCKED. |
| OQ-02 | Which public owner serves the pinned dense query encoder, and is any external provider allowed? | L2-M07 profile owner + security/architecture owner | Model/revision/runtime/preprocessing contract and policy decision | DENSE/HYBRID real readiness BLOCKED; external send forbidden. |
| OQ-03 | Who hydrates masked chunk text and citation-map locators for M07? | L3/L2 evidence owner + L4-M06/M07 owners | Explicit ownership and authorized public read contract | M04 remains pointer-only; excerpt capability BLOCKED. |
| OQ-04 | How does L3-M04 expose the verified L3-M02 projection version required by CURRENT search? | L3-M04 owner | Populate public binding or publish lossless adapter and real consumer test | CURRENT real integration BLOCKED. |
| OQ-05 | How are source/row/field/purpose obligations represented before vector ranking? | L4-M08 + L3-M02 owners | Capability mapping or contract extension with negative tests | Unsupported obligation fails closed. |
| OQ-06 | What candidate depth is authoritative for locked real M07 parity if not 50? | L2-M07 evaluator + L3/L4 retrieval owners | Locked fixture/evaluator configuration recorded with evidence | Default CP03 evaluation depth is 50; parity claim waits. |

These questions do not authorize M04 to guess an answer or import private code. They are explicit
producer blockers for `$speckit-clarify`/contract coordination before a real-ready plan.

## Acceptance checkpoints

1. **Contract checkpoint**: this spec, discrepancy matrix and logical contracts are reviewed; every
   GAP/BLOCKED dependency has a producer owner and consumer test.
2. **Domain/application checkpoint**: query validation, hit admission, RRF, degradation, errors,
   budgets and deterministic behavior pass locally without infrastructure imports.
3. **Adapter/surface checkpoint**: public query-preparation and L3-M02/M04 consumer contracts pass;
   mandatory M08 obligations are proven pre-rank and pointer-only behavior is enforced.
4. **Verification checkpoint**: local candidate evidence is separated from real pgvector/HNSW,
   policy, locked-corpus, current/revocation and M04-to-M07 handoff evidence; only the latter can
   promote L4-CP03/05/06.
