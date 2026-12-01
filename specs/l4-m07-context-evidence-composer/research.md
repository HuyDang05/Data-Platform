<!-- as-built-note -->
> **Ghi chú as-built (2026-12-01).** Nội dung bên dưới là nghiên cứu và phương án được cân nhắc **ở giai đoạn thiết kế**, giữ lại để trình bày lý do lựa chọn. Những điểm hiện thực khác với thiết kế ban đầu:
>
> - Được nối thật bởi `layer4/wiring/` khi `DATA_PLATFORM_ENABLE_LAYER4_UNIFIED_ACCESS_RUNTIME` bật; composition riêng của module mặc định tắt.
>
> Hành vi hiện tại xem [spec.md](spec.md) và [plan.md](plan.md).

<!-- as-built-note -->-end
# Research: L4-M07 Context & Evidence Composer

**Baseline**: local `7f9385f698d9cd7f9002d3ef952c309006b8fe61`; remote GitHub `97f1409830dd8419acde56b6631a02ec7e8a22a2`
**Purpose**: resolve Phase 0 choices without converting DRAFT producer gaps into assumed APIs.

## R-01 - One stateless owner

**Decision**: create `data_platform.layer4_access.m07_context_evidence_composer` with domain, application,
public V1 and adapter boundaries; no database, migration, durable state or cache.

**Rationale**: request-time composition cannot become truth detached from policy/snapshot bindings.

**Alternatives considered**: grow the root composition file, persist answers or add a cache.

## R-02 - One pure use case

**Decision**: `ComposeEvidence` performs validation, canonicalization, dedupe, support mapping,
conflict grouping, status, ordering and fingerprinting. It has no outbound fetch port.

**Rationale**: M03-M06 own retrieval; M07 fetches would hide producer gaps and violate deadlines.

**Alternatives considered**: per-modality composers, hydration port or M07 orchestration.

## R-03 - Two strict public contracts

**Decision**: publish `data-platform.l4.m07.compose-request.v1` and
`data-platform.l4.m07.composed-context.v1` with forbidden unknowns, tagged unions, bounded collections
and coherence validation.

**Rationale**: M01/M08 need a stable provisional handoff distinct from the client response.

**Alternatives considered**: dictionaries, producer DTO re-export or pre-POST public response.

## R-04 - Public DTO adapters

**Decision**: adapters accept only versioned public M02-M06/M08 DTOs. Domain values do not import
producer types; the request schema records producer contracts/checksums.

**Rationale**: keeps ownership and drift at explicit boundaries.

**Alternatives considered**: private domain/repository imports, duplicate DTOs or direct L3 reads.

## R-05 - Full versioned identity

**Decision**: identity includes organization, scope, exact manifest/artifact, evidence kind, public
ID/version/checksum and kind discriminator. Collapse only identical immutable content.

**Rationale**: text, name, rank and score cannot identify evidence safely.

**Alternatives considered**: text hash, subject/name, score proximity or newest-wins.

## R-06 - M04 owns fusion

**Decision**: validate `FusionProofV1(owner=L4_M04_RRF_V1,k=60,applied_once=true)`, preserve named
ranks/scores and never call fusion code.

**Rationale**: current M04 contract/code resolve the old ownership discrepancy.

**Alternatives considered**: M07 re-fusion, raw score addition or total confidence.

## R-07 - Explicit assertion/support graph

**Decision**: assertions, support links, citations and source refs are separate typed objects. A
versioned claim profile defines mandatory/optional links and maximum wording strength.

**Rationale**: a citation supports a specific assertion, not every claim about its subject.

**Alternatives considered**: result-level citations, source-name linking or any nonempty chain.

## R-08 - Conflict versus integrity

**Decision**: accepted value/field-state conflicts are retained. Identity/checksum/citation/snapshot
contradictions terminate as integrity failures. Non-overlapping validity is history; scopes remain
separate.

**Rationale**: business disagreement must remain visible while corrupt identity cannot be merged.

**Alternatives considered**: highest score/confidence, newest-wins or warning-only behavior.

## R-09 - Status precedence

**Decision**: authority, integrity, deadline and required-dependency guards precede content status;
then ambiguity, valid empty, insufficient support, optional degradation and answered are evaluated.

**Rationale**: denial/outage can never become NO_MATCH or ANSWERED.

**Alternatives considered**: generic PARTIAL, exception mapping or HTTP status inside M07.

## R-10 - Finite templates and POST addresses

**Decision**: templates consume validated assertions only. Every sensitive occurrence has a typed
redaction address for M08 POST. V1 uses no LLM.

**Rationale**: prevents wording amplification, prompt injection and nested leakage.

**Alternatives considered**: free-form narrative, regex-only masking or top-level-only masking.

## R-11 - Portable determinism

**Decision**: canonical JSON UTF-8, sorted keys, canonical arrays, explicit typed values and SHA-256
with contract namespace/version prefix. Exclude runtime timing/timestamps.

**Rationale**: Python repr/hash is not portable.

**Alternatives considered**: native hash, insertion order or producer bytes.

## R-12 - Gated rollout

**Decision**: default disabled. Enable accepted producer/context/POST versions only after applicable
checkpoint evidence. Rollback disables composition.

**Rationale**: schemas/fakes do not prove real authority, masking or store behavior.

**Alternatives considered**: import-based readiness, permissive fallback or multi-SHA evidence.

## Resolved unknowns and remaining blockers

No implementation-choice clarification remains. D-02 through D-08 are recorded in
`contracts/producer-dependencies.md`; they gate capabilities and do not authorize other-module edits.
