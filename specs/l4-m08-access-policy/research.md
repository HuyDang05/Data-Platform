<!-- as-built-note -->
> **Ghi chú as-built (2026-12-01).** Nội dung bên dưới là nghiên cứu và phương án được cân nhắc **ở giai đoạn thiết kế**, giữ lại để trình bày lý do lựa chọn. Những điểm hiện thực khác với thiết kế ban đầu:
>
> - Thay catalog chính sách POC bằng chính sách file cấu hình.
> - Được nối thật bởi `layer4/wiring/` khi `DATA_PLATFORM_ENABLE_LAYER4_UNIFIED_ACCESS_RUNTIME` bật; composition riêng của module mặc định tắt.
>
> Hành vi hiện tại xem [spec.md](spec.md) và [plan.md](plan.md).

<!-- as-built-note -->-end
# Phase 0 Research: L4-M08 Access Policy Enforcement

**Date**: 2026-11-22
**Baseline**: `3604c9ce2c06f9080cc151a811e6aa103a2dd54e`
**Outcome**: all implementation-planning unknowns are resolved. Cross-owner capability gaps are
represented as explicit `UNSUPPORTED`/`NOT_READY` results, not assumptions.

## R01 - Module boundary and orchestration

**Decision**: create one framework-free `data_platform.layer4_access.m08_access_policy` owner. Split PRE,
capability evaluation, per-hit authorization, POST enforcement and final revalidation into distinct
use cases. M01 orchestrates them and owns the single whole-request retry.

**Rationale**: policy logic must be independently testable and all transports must traverse the same
stages. M08 must not absorb identity verification, retrieval, composition or policy administration.

**Alternatives rejected**: route-local checks duplicate semantics; embedding policy in each producer
widens the trust boundary; letting M08 retry individual stages can combine authority versions.

## R02 - Policy authority and PoC source

**Decision**: read one immutable, checksum-verified `PolicySnapshotV1` through a port. Until Layer 5
provides an accepted reader, use only a deterministic fixture-scoped PoC catalog with no write API,
cache or stale fallback. It is local-candidate evidence only.

**Rationale**: no production policy reader exists at the inspected baseline, while deterministic
version-bound policy is required to build and verify M08 safely.

**Alternatives rejected**: environment role lists are not policy authority; a mutable local database
would create an unowned policy administration service; caching lacks invalidation proof.

## R03 - Canonical authorization context and adapters

**Decision**: M08 owns one strict immutable `AuthorizedQueryContextV1`, bound to request ID, attempt,
principal, organization, purpose, policy identity/checksum, scope/profile/filter grants, obligations,
pins, deadline and a canonical fingerprint. Explicit adapters map it to M02-M07; any unrepresentable
mandatory field or obligation fails closed.

**Rationale**: current modules expose different DRAFT contexts. A single authority-bearing context
prevents client construction, replay and semantic drift while adapters preserve module ownership.

**Alternatives rejected**: adopting one consumer DTO as canonical couples M08 to that consumer;
passing the whole context everywhere exposes unnecessary authority; silently dropping obligations
turns compatibility gaps into grants.

## R04 - Filter representation and intersection

**Decision**: represent grants as finite typed allowlists and versioned method/rule references.
Canonicalize and intersect client constraints with grants per dimension. Never accept executable SQL,
Cypher, predicate strings or producer-native expressions in the public contract.

**Rationale**: typed finite filters are deterministic, serializable, auditable and non-widening.
Producer adapters can translate them only after capability proof.

**Alternatives rejected**: arbitrary predicate text enables injection and inconsistent semantics;
post-read trimming violates rank/topology isolation; union/default expansion can self-grant access.

## R05 - Producer capability proof

**Decision**: require `FilterCapabilityProofV1` for every mandatory dimension. Proof binds producer,
contract version/checksum, dimension, semantic version, application stage and status. Only
`SUPPORTED` at the required pre-limit/pre-top-k/pre-path stage permits dispatch.

**Rationale**: current producers have uneven support: M02 lacks general source/field/row filters,
M03 lacks asset/source/classification/field/row filtering, and M04's available selectors are not all
applied by its application path. Missing proof must therefore be a zero-call outcome.

**Alternatives rejected**: capability flags without contract/checksum can become stale; sampling or
post-filtering cannot prove denied candidates did not affect rank, count or topology.

## R06 - Per-hit authorization

**Decision**: producers return bounded metadata-only hit descriptors. M08 validates tenant, scope,
pin, artifact/checksum, membership, classification, source/asset/field grants and policy/context
binding before M07. M08 does not hydrate, rerank, recount or replace producer filtering.

**Rationale**: a second boundary catches malformed or stale hits without accepting post-filtering as
prefilter evidence.

**Alternatives rejected**: trusting producers alone misses contract corruption; retrieving payloads
for authorization leaks denied data; reranking in M08 changes producer semantics.

## R07 - POST as a referential graph transformation

**Decision**: verify M07 contract/checksum, policy/context binding and output fingerprint; index every
legal target; normalize and resolve RFC 6901 addresses; require complete coverage; map obligations to
typed actions; apply deepest-first on a copy; repair citations/support; conservatively downgrade
status; recompute fingerprint; run structural and leak assertions.

**Rationale**: current M07 uses blanket `/payload` addresses for M03-M06, uses only the first
obligation, and does not validate target IDs, coverage or citation/source resolvability. M03 can also
place a sensitive value in `statement` while addressing only `typed_value`.

**Alternatives rejected**: regex scanning guesses policy; hard-coded field names drift; mutating the
input loses evidence; masking only final text misses facts, snippets, graph, citation and lineage.

## R08 - Honest status and support repair

**Decision**: DENY is terminal. Removal of required support yields `INSUFFICIENT`; removal of optional
support yields `PARTIAL`; `NO_MATCH` is allowed only after a completed eligible search with zero
eligible results; `ANSWERED` is allowed only when all mandatory support survives.

**Rationale**: governance must not manufacture confidence after evidence removal or store failure.

**Alternatives rejected**: preserving M07's provisional status can assert an unsupported answer;
mapping required-store failure to `NO_MATCH` leaks a false conclusion.

## R09 - Revalidation and race handling

**Decision**: immediately before release, re-read the latest policy revision/revocation state and
query public pin/asset serving authority. Still-eligible original pins may release. Eligible changes
request one whole retry through M01; revoke, unverifiable authority or deadline exhaustion denies.
Attempts are immutable and never merged.

**Rationale**: M06 already provides useful snapshot revalidation semantics, while policy authority
must be checked independently. One bounded whole retry closes TOCTOU without mixed versions.

**Alternatives rejected**: per-stage retry combines decisions; automatic PINNED-to-CURRENT fallback
changes user intent; stale-while-error violates deny-by-default.

## R10 - Safe audit, errors and cache

**Decision**: M08 emits an allowlisted `SafeAuditProjectionV1` containing identifiers, versions,
decision/action counts, bounded reason codes and timing buckets—never raw query, payload, predicate,
PII, tokens, endpoints or secrets. Public errors expose stable code, retryability and correlation.
V1 has no cache.

**Rationale**: domain policy should not log and audit consumers require separately authorized views.
Cache key and invalidation completeness are not yet proven.

**Alternatives rejected**: logging DTOs risks data leakage; free-text errors enable enumeration;
caching decisions without revoke propagation extends authorization beyond its authority window.

## R11 - Checksums, strictness and evolution

**Decision**: normalize current bare-hex and `sha256:` conventions at adapters into one canonical
lowercase `sha256:<64-hex>` form. Public V1 schemas reject unknown fields and semantic states.
Additive safe diagnostics require parity tests; changes to decisions, filter/action/status/retry
meaning require V2.

**Rationale**: repositories currently use both checksum spellings. Boundary normalization avoids
false mismatches without weakening integrity or silently changing semantics.

**Alternatives rejected**: accepting arbitrary strings weakens binding; changing existing owners'
contracts in-place expands scope; permissive extra fields hide version skew.

## R12 - Evidence and readiness classification

**Decision**: schema checks, fakes and the PoC catalog can establish only local-candidate evidence.
CP02-CP05 require accepted producer/handoff contracts. CP06 and release require same-SHA real
authority/store/revoke/transport/leak/performance evidence.

**Rationale**: success against simulated dependencies is not evidence that production enforcement
is reachable or correctly ordered.

**Alternatives rejected**: promoting fake-only results conflicts with the constitution and can turn
an unverified security control into a release claim.
