<!-- as-built-note -->
> **Ghi chú as-built (2026-12-01).** Nội dung bên dưới là nghiên cứu và phương án được cân nhắc **ở giai đoạn thiết kế**, giữ lại để trình bày lý do lựa chọn. Những điểm hiện thực khác với thiết kế ban đầu:
>
> - Phân tích ngôn ngữ tự nhiên chọn hướng rule-based (23/11).
> - Được nối thật bởi `layer4/wiring/` khi `DATA_PLATFORM_ENABLE_LAYER4_UNIFIED_ACCESS_RUNTIME` bật; composition riêng của module mặc định tắt.
>
> Hành vi hiện tại xem [spec.md](spec.md) và [plan.md](plan.md).

<!-- as-built-note -->-end
# Research: L4-M02 Retrieval Planner & Router

**Baseline**: `d6b22672ce6507909dcd849433b5f59c9a441020`
**Purpose**: resolve Phase 0 design choices without claiming upstream readiness.

## R-01 — Module shape and dependency direction

**Decision**: build a stateless `layer4.retrieval_planner` with pure domain values/rules, one
application use case, strict public V1 DTOs and translation-only adapters.

**Rationale**: M02 performs no I/O. Storage, workers or transports would create false ownership.

**Alternatives considered**: planning in M01 (merges ingress/routing ownership); retriever self-selection
(no single policy/budget DAG); persisted plans by default (retention risk and request state as truth).

## R-02 — Contract format

**Decision**: DRAFT JSON Schema 2020-12 for request/decision, mirrored by strict immutable Pydantic
DTOs during implementation. Unknown fields and major versions fail.

**Rationale**: the repo already verifies schema/Pydantic parity and consumer contracts.

**Alternatives considered**: prose-only DTOs (not verifiable); OpenAPI endpoint (M02 has no transport);
L3 DTOs as domain types (producer coupling).

## R-03 — Query and anchor representation

**Decision**: tagged query semantics and closed `ExactAnchorV1` containing stable ID plus type. Raw
text stays outside the plan; safe semantic features/checksum may participate in deterministic input.

**Rationale**: stable identity is required by L4-BR-06; a query hash proves equality, not identity.

**Alternatives considered**: arbitrary natural-language parsing (unbounded); raw-text hash as anchor
(false identity); fuzzy top match (ambiguous and unsafe).

## R-04 — Filter intersection and capability coverage

**Decision**: normalize authorization/client filters into named dimensions. Intersection is
deterministic; each capability declares supported dimensions. Unsupported mandatory dimensions yield
`L4-M02-FILTER-UNSUPPORTED` before a step exists.

**Rationale**: current Layer 3 ports expose different filter shapes. Broad retrieval then post-cut
violates L4-BR-04 and can suppress permitted candidates or leak counts.

**Alternatives considered**: generic predicate string (execution surface); broad top-k then filter
(unsafe); silently drop filters (authorization widening).

## R-05 — Snapshot binding

**Decision**: one immutable full binding per scope; same-scope steps reference it. M02 accepts only
already-resolved eligible bindings and never resolves heads.

**Rationale**: M01/M08/L3-M04 own authority; M02 owns plan consistency.

**Alternatives considered**: manifest ID only (loses checksum/receipt); M02 head resolution (adds I/O
and wrong ownership).

## R-06 — Graph CURRENT token mismatch

**Decision**: gate CURRENT graph until L3-M03/M04 publish compatible token semantics. PINNED graph may
be planned when the accepted binding maps directly. Never hash/truncate opaque M04 `head_token`.

**Rationale**: local derivation is false authority and can select another projection.

**Alternatives considered**: hash head token or reuse manifest checksum (no producer contract);
read graph internals (constitution violation).

## R-07 — Missing DocumentMention-to-Order path

**Decision**: return `L4-M02-UNSUPPORTED-RELATION-PATH` at HEAD. Later lexical discovery must be
labeled unverified and cannot satisfy accepted mention/relation evidence.

**Rationale**: graph only supports `DocumentMention -> Customer`; curated/lineage do not offer the
reverse order-mention lookup.

**Alternatives considered**: string search as relation (text occurrence is not accepted edge); add
relation in M02 (producer ownership violation).

## R-08 — Text modes and profiles

**Decision**: require exact server-owned profile/model/vocabulary roots. Explicit HYBRID requires
both branches. AUTO may choose lexical-only only for general relevant-text intent and emits
`L4-M02-AUTO-DENSE-OMITTED`; no other V1 degradation.

**Rationale**: L3-M02 requires prepared queries under exact roots; M02 does not prepare queries/RRF.

**Alternatives considered**: any installed encoder (profile drift); dense always optional (changes
explicit mode); RRF in planner (planner has no hits).

## R-09 — Budgets and deadline allocation

**Decision**: DRAFT caps are 4 scopes, 16 steps, 4 dependencies/step, concurrency 4, top-k 20,
page 100, graph hops 3/nodes 100, lineage limit 100/edges 12/fan-out 20. M01 supplies the remaining
deadline; deterministic modality weights allocate step timeouts and reject allocations below
published minima. Planner compute target: p95 <=20 ms on a locked maximum fixture.

**Rationale**: covers four-scope compound planning while remaining below downstream maxima and
preventing unbounded cost. Values remain CP00 DRAFT, not production evidence.

**Alternatives considered**: use downstream maxima 500/50 (too broad); no cap (unbounded); one M02
global request deadline (M01 owns lifecycle).

## R-10 — Deterministic rules and IDs

**Decision**: closed rules with explicit priority. AUTO minimizes required modality count, total
steps and fixed modality order. Canonical serialization sorts set-like values/scopes. Step IDs and
fingerprint derive from safe canonical inputs plus rule-set identity.

**Rationale**: replay cannot depend on map/store iteration; closed rules resist prompt injection.

**Alternatives considered**: executable plugin expressions (attack surface); random UUID step IDs
(no stable diff); raw query in fingerprint (privacy leak).

## R-11 — Reason-code grammar

**Decision**: stable uppercase hyphenated `L4-M02-*` codes: `QUERY-AMBIGUOUS`,
`UNSUPPORTED-CAPABILITY`, `UNSUPPORTED-RELATION-PATH`, `PROFILE-MISMATCH`, `FILTER-UNSUPPORTED`,
`POLICY-CONTEXT-UNUSABLE`, `SNAPSHOT-UNUSABLE`, `BUDGET-UNSATISFIABLE`,
`CONTRACT-UNSUPPORTED`. M01 maps them to its envelope; M02 owns no HTTP mapping.

**Rationale**: prefix identifies owner; allowlisted codes avoid resource details.

**Alternatives considered**: L3 codes (wrong owner); free-form exceptions (unstable/leaky).

## R-12 — Evidence and checkpoint truth

**Decision**: CP02/03/04 each have local-candidate and real-integration lanes. Local contract/unit/
property/security passes do not imply real PASS. Real acceptance requires named producer contracts,
target services and one immutable SHA; M02 cannot promote upstream checkpoints.

**Rationale**: constitution principle VI and Layer 4 process require evidence before claims.

**Alternatives considered**: planner DTO pass equals integration PASS; combine evidence across SHAs.
Both are rejected as misleading and non-reproducible.
