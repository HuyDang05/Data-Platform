<!-- as-built-note -->
> **Ghi chú as-built (2026-12-01).** Nội dung bên dưới là nghiên cứu và phương án được cân nhắc **ở giai đoạn thiết kế**, giữ lại để trình bày lý do lựa chọn. Những điểm hiện thực khác với thiết kế ban đầu:
>
> - Được nối thật bởi `layer4/wiring/` khi `DATA_PLATFORM_ENABLE_LAYER4_UNIFIED_ACCESS_RUNTIME` bật; composition riêng của module mặc định tắt.
>
> Hành vi hiện tại xem [spec.md](spec.md) và [plan.md](plan.md).

<!-- as-built-note -->-end
# Research: L4-M05 Knowledge Graph Retriever

**Baseline**: `10a3e656df5bfec0510323ef6022e33efe5aaec6`
**Purpose**: resolve Phase 0 choices while preserving producer and real-integration blockers.

## R-01 - Module shape

**Decision**: stateless `layer4.graph_retriever` with framework-free domain values, one bounded use
case, strict public V1 DTOs and public-contract adapters.

**Rationale**: M05 owns request-time graph admission, not transport, policy, storage or composition.

**Alternatives considered**: M01/M07 logic, direct Neo4j/repository use, durable worker/cache. These
blur ownership, violate dependency direction or make revocation unsafe.

## R-02 - Tagged graph directive

**Decision**: require M02 to publish a directive containing NEIGHBORS/PATH, exact anchor/target,
entity/relation allowlists and direction. M05 does not execute current GRAPH steps until it exists.

**Rationale**: `QuerySemanticsV1` owns those fields, but `RetrievalStepV1` drops family, target,
allowlists and direction and retains only `structured-anchor`.

**Alternatives considered**: infer from text, planner internals or defaults. Each is ambiguous.

## R-03 - Snapshot binding and CURRENT token

**Decision**: execution carries full head/manifest/receipt/projection proof. After validation,
CURRENT maps graph token to manifest checksum, never opaque `head_token`. Missing projection or
attestation is NOT_READY before traversal.

**Rationale**: graph token is SHA-256 and compared to projection manifest checksum; L3-M04 head
token is opaque and `store_projection_versions` is currently empty.

**Alternatives considered**: pass head token, default projection, local latest, direct M04 read.

## R-04 - PINNED history

**Decision**: require exact manifest plus M08 history permission and `historical_access_reason`.
Reason stays in L4 audit evidence while L3 receives exact PINNED; no CURRENT fallback.

**Rationale**: history authorization belongs to L4 and current L3 request has no reason field.

**Alternatives considered**: arbitrary metadata, client reason or permission downgrade.

## R-05 - Pre-traversal policy proofs

**Decision**: require one proof for every mandatory dimension. Only
`SUPPORTED_PRE_TRAVERSAL` permits a call. Baseline proves org/scope/type/direction only; other
asset/source/document/classification/field/row obligations block with zero calls.

**Rationale**: post-path filtering leaks topology/count/limit/timing.

**Alternatives considered**: over-traverse then trim, omit obligations or narrower retry.

## R-06 - Public port isolation and status normalization

**Decision**: application uses an M05-owned protocol; only the L3 adapter imports
`GraphReadPortV1` and normalizes READY/NOT_READY/DENIED/UNAVAILABLE and authorization exceptions.

**Rationale**: prevents producer DTO leakage and denial becoming exception or NO_MATCH.

**Alternatives considered**: L3 DTOs throughout or infrastructure exceptions in the use case.

## R-07 - Atomic topology admission

**Decision**: validate every component before emitting any candidate: membership, types, endpoints,
adjacency, cycles, duplicates, checksums and bounds. One conflict rejects the whole execution.

**Rationale**: best-effort dropping changes path meaning and hides integrity defects.

**Alternatives considered**: valid subpaths, corrupt-edge dropping or endpoint requery.

## R-08 - Direction and identity

**Decision**: keep stored source/target immutable and derive FORWARD/REVERSE from ordered nodes.
Candidate identity is exact binding plus ordered nodes and relation ID/version/checksum.

**Rationale**: reverse traversal is not an inverse relation; exact identity enables deterministic
dedupe without text equality.

**Alternatives considered**: rewrite relation, assume symmetry or dedupe by node set.

## R-09 - Evidence payload

**Decision**: preserve node evidence IDs and public relation identity. Edge evidence remains
`EDGE_POINTER_MISSING` until a versioned lookup exists. Never synthesize source/citation.

**Rationale**: edge evidence is written internally but absent from public read; node artifact
version is absent too.

**Alternatives considered**: Neo4j property read, relation ID as citation, node evidence for edge.

## R-10 - Cursor profile

**Decision**: initial M05 forbids external and PATH cursors. Enable only after a signed producer
contract binds principal, purpose, policy, full selector and query shape.

**Rationale**: NEIGHBORS cursor is unsigned/incomplete; PATH silently ignores cursor.

**Alternatives considered**: wrap unchanged, re-sign in M05 or reset invalid cursor.

## R-11 - Conditional relation availability

**Decision**: six literals are contract-supported; COREFERS_WITH and MENTIONS_POLICY remain runtime
CONDITIONAL until accepted current data/real-path evidence. Direct L2-M05 edges do not require M06
mapping; MENTIONS_POLICY still targets DocumentMention, never Policy.

**Rationale**: separates type support from actual eligible data.

**Alternatives considered**: advertise all READY or require semantic mapping for direct edges.

## R-12 - Bounds, retry and evidence

**Decision**: one call per attempt; depth 1..3, limit 1..100, timeout 10..5000, retry 0..2 inside the
original deadline. Fake/contract is local candidate; CP04 needs real L3-M03/M04/Neo4j on one SHA.

**Rationale**: preserves plan cost and constitution evidence rules.

**Alternatives considered**: recursive fan-out, search-until-found or cross-SHA evidence.

## Resolved unknowns and producer blockers

No implementation-choice clarification remains. Producer blockers are: tagged M02 directive,
projection/binding attestation, complete policy pushdown, edge evidence, history-reason handoff,
secure cursor, standardized DENIED and real L3-CP05 evidence. They are capability gates, not
permission to bypass public contracts.
