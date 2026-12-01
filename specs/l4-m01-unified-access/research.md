<!-- as-built-note -->
> **Ghi chú as-built (2026-12-01).** Nội dung bên dưới là nghiên cứu và phương án được cân nhắc **ở giai đoạn thiết kế**, giữ lại để trình bày lý do lựa chọn. Những điểm hiện thực khác với thiết kế ban đầu:
>
> - Đã nối thật và chạy 12 ca REST thành công (24/11); capability báo có sẵn, ghi chú cũ về CP01 không còn đúng.
> - Chỉ REST được hiện thực.
> - Được nối thật bởi `layer4/wiring/` khi `DATA_PLATFORM_ENABLE_LAYER4_UNIFIED_ACCESS_RUNTIME` bật; composition riêng của module mặc định tắt.
>
> Hành vi hiện tại xem [spec.md](spec.md) và [plan.md](plan.md).

<!-- as-built-note -->-end
# Research: L4-M01 Unified Data & Knowledge Access API

## Specification open-question disposition

| Spec question | Phase 0 disposition | Approval/gate status |
| --- | --- | --- |
| OQ-01 limits and quotas | R2 supplies bounded contract candidates and an owner-change procedure. | **ACCEPTED for CP00 local baseline** by Huy on 2026-11-23; CP06 must confirm production values. |
| OQ-02 policy authority | R3 selects an L4-M08 public port backed by the Layer 5 owner; M01-owned policy seed is rejected. | **ACCEPTED architecture decision** by Huy on 2026-11-23; real authority evidence still gates runtime enablement. |
| OQ-03 snapshot translation | R4 selects one M01 binding plus per-retriever public adapters; incompatible modalities stay disabled. | **ACCEPTED architecture decision** by Huy on 2026-11-23; producer-consumer evidence still gates each modality. |
| OQ-04 audit failure | R8 selects acknowledge-before-release for allowed content and denial preservation on sink failure. | **ACCEPTED architecture decision** by Huy on 2026-11-23; real audit durability remains a CP06 dependency. |
| OQ-05 error envelope | R6 reuses shared `ErrorEnvelope` semantics and underscore codes as `SafeErrorV1`. | **ACCEPTED for V1** by Huy on 2026-11-23 and enforced by runtime/schema parity tests. |

These dispositions remove implementation ambiguity without asserting that another owner has accepted
or shipped its contract. A rejected owner review reopens the affected decision and blocks its gate;
it does not authorize an internal-import or fail-open workaround.

## R1 - Owning package and dependency direction

**Decision**: add one `data_platform.layer4_access.m01_unified_access` module with domain, application, ports,
public V1, infrastructure and REST adapter. M01 imports other modules only through their public V1
contracts or M01-owned Protocol ports.

**Rationale**: this matches the repository's module-first shape and keeps transport, policy,
retrieval and checkpoints from becoming parallel owners. It also allows CP01 fakes without importing
future M02-M08 internals.

**Alternatives considered**: expanding the existing thin `layer4.metadata_lineage` file (rejected:
wrong owner and too narrow); one broad `layer4` facade (rejected: hides eight module boundaries);
placing the endpoint in foundation (rejected: reverses dependency direction).

## R2 - Boundary limits and quotas

**Decision**: propose for CP00 owner approval a 64 KiB request body, 8 KiB UTF-8 text query, 16
scopes, top-k 20, page 100, required client deadline capped at 30 seconds, 5-second operational
target, 1 MiB serialized response, 4096-character/15-minute cursor and at most one whole-request
transient retry. Candidate PoC quotas are 60/minute/principal and 300/minute/organization behind an
owner-provided quota port. If operations/security changes a value, schemas, examples, boundary tests
and this decision record change together before CP00 acceptance.

**Rationale**: explicit candidates make FR02/AC14 testable and keep fan-out/serialization bounded
while remaining above the exact structured/lineage and 391-chunk PoC needs. They are planning
defaults, not evidence of owner approval. Operations can lower values by configuration; increasing
contract maxima requires review and tests.

**Alternatives considered**: no hard maxima (rejected: violates BR07); deriving limits from client
deadline (rejected: client-controlled cost); M01-owned database counters (rejected: new persistence
and migration ownership without need).

## R3 - Identity and policy authority

**Decision**: M01 consumes a server-owned `VerifiedPrincipalPort` and an L4-M08 public policy port.
M01 does not own a policy seed. CP01 uses contract fakes; production/business content remains
disabled until the M08/Layer 5 authority is accepted.

**Rationale**: current `TrustedPrincipal` is route-local management code and cannot be imported as a
Layer 4 authority. Policy decisions, obligations and masks belong to M08.

**Alternatives considered**: trust headers (rejected: privilege escalation); import management
middleware type (rejected: internal cross-module dependency); put a PoC policy map in M01 (rejected:
policy ownership violation).

## R4 - Snapshot compatibility

**Decision**: M01 owns immutable `SnapshotBinding`/`SnapshotSet` application values built from an
eligible L3-M04 public result. Each retriever adapter translates a binding into its public selector
and must prove exact compatibility. A modality is disabled when translation cannot be proven.
CP02 admits curated+lineage only; graph stays disabled until its token contract is reconciled.

**Rationale**: existing selectors differ. A private universal DTO would conceal the mismatch;
per-adapter contract tests keep the producer's semantics visible and prevent direct table access.

**Alternatives considered**: pass the opaque M04 token to every port (rejected: graph requires
SHA-256); use PINNED as a substitute for CURRENT (rejected: changes authorization/history meaning);
read store projections directly (rejected: ownership violation).

## R5 - Orchestration and concurrency

**Decision**: one `ExecuteKnowledgeQuery` use case drives a monotonic in-memory attempt lifecycle.
It records call order, uses structured concurrency under one deadline, cancels or ignores late
branches, and permits at most one full retry for a transient snapshot race.

**Rationale**: the query is read-only and short-lived; durable M01 workflow storage would add cost
without recovery value. A monotonic state plus immutable bindings makes races testable.

**Alternatives considered**: durable workflow rows (deferred until a proven need); per-branch head
retry (rejected: mixed snapshots); unbounded background completion (rejected: post-deadline leak).

## R6 - Public error contract

**Decision**: `SafeErrorV1` adopts the existing shared `ErrorEnvelope` fields and uppercase
underscore code grammar. M01 adds allowlisted codes through a mapping table but does not serialize
dependency exception text. HTTP mapping is specified in OpenAPI and contract tests.

**Rationale**: reuse preserves the current API boundary, correlation format and redaction behavior.
It resolves the hyphen/underscore discrepancy without inventing an incompatible envelope.

**Alternatives considered**: expose L3 safe codes directly (rejected: unstable/leaky dependency
surface); new hyphenated envelope (rejected: conflicts with shared pattern); framework-native error
bodies (rejected: inconsistent and potentially verbose).

## R7 - Cursor binding

**Decision**: encode canonical JSON claims for contract version, organization, principal, purpose,
policy checksum, request hash, snapshot-set root, page position, issued/expiry time and key ID; sign
with an injected HMAC key reference. Verification occurs before planning/retrieval.

**Rationale**: all fields that could cause cross-page privilege or snapshot mixing are bound. A key
ID supports safe rotation without exposing key material.

**Alternatives considered**: raw offset (rejected: tamper/cross-context); server session cursor
(rejected: persistence); encryption without authenticity (rejected: tampering); query text in token
(rejected: data leakage).

## R8 - Audit failure semantics

**Decision**: allowed business content requires acknowledgement of the security audit metadata
event before release. If audit fails, return a safe retryable dependency error and no content.
Denied requests remain denied even if audit fails; only a body-free operational signal is emitted.

**Rationale**: this is the conservative boundary for governed access and avoids turning audit into
either a bypass or a reason to reveal a denied resource. The audit owner may later provide a durable
buffer behind the same port.

**Alternatives considered**: best-effort audit for allowed content (rejected for CP01/06 security);
M01 outbox (rejected: new persistence ownership); fail open after timeout (rejected).

## R9 - Capability projection

**Decision**: capability states are `UNAVAILABLE`, `DEGRADED` or `AVAILABLE`, derived from registered
ports, compatible contract versions and accepted checkpoint evidence. Mandatory POLICY and the
requested mode must be AVAILABLE before business ingress. Optional-plan failure may make a response
PARTIAL but does not globally advertise a missing modality as available.

**Rationale**: code/import presence is not runtime readiness. The projection makes DRAFT/BLOCKED
dependencies honest.

**Alternatives considered**: import-based health (rejected); one global UP flag (rejected: hides
modality state); optimistic availability from unit tests (rejected: violates evidence principle).

## R10 - Persistence and cache

**Decision**: no M01 database tables, migration or response cache in V1. Rate counters, audit
durability and secrets are external ports. Cursor payloads contain no raw query or business value.

**Rationale**: M01 owns orchestration, not business truth. Eliminating cache avoids tenant/policy/
revocation invalidation risk in the initial slice.

**Alternatives considered**: shared Redis response cache (rejected until BR09 is designed/proven);
persist raw requests for replay (rejected: privacy and retention); store manifests locally
(rejected: duplicates L3-M04 authority).

## R11 - Contract and compatibility strategy

**Decision**: publish separate Draft 2020-12 schemas for query, response, safe error, audit and
capability plus an OpenAPI 3.1 REST candidate. Unknown fields/majors fail closed. Additive optional
V1 only after runtime/schema/consumer parity; semantic changes create V2.

**Rationale**: machine verification precedes code and matches repository practice. Separating audit
and capability keeps their consumers from depending on the full business response.

**Alternatives considered**: OpenAPI only (rejected: internal consumers need schemas); one giant
schema (rejected: couples unrelated consumers); code-first generation before review (rejected:
contract-first violation).

## R12 - Test and checkpoint strategy

**Decision**: CP01 proves schemas, pure invariants, call ordering, no-read denials, masking, cursor,
deadline, audit and error mapping with deterministic fakes and no business content. CP02 requires
real curated/head/lineage producer-consumer tests. CP06 adds all enabled transports, real targets,
performance and recovery on one immutable SHA.

**Rationale**: focused tests accelerate development without misrepresenting upstream/runtime
acceptance.

**Alternatives considered**: promote CP01 from mocks (rejected); wait for all Layer 4 modules before
writing M01 domain/contracts (rejected: CP01 intentionally precedes full retrieval); test retriever
algorithms inside M01 (rejected: wrong owner).

## R13 - Cross-field and referential contract invariants

**Decision**: encode locally expressible invariants in JSON Schema and require public runtime-model
validators plus negative fixtures for relational invariants: query mode/payload compatibility,
PINNED scope bijection, unique snapshot scopes, status/result cardinality, result/evidence/citation
referential integrity, result-type/payload compatibility and masked-field non-reappearance.

**Rationale**: JSON Schema can express conditional shapes but cannot reliably prove every cross-array
foreign-key relationship. Both schema and runtime validation are part of the public contract lane.

**Alternatives considered**: schema-only acceptance (rejected: permits broken references); runtime-
only validation (rejected: weakens machine-readable design); repair missing references at mapping
time (rejected: invents or hides evidence gaps).
