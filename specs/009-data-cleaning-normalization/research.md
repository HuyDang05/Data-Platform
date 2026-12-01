<!-- as-built-note -->
> **Ghi chú as-built (2026-12-01).** Nội dung bên dưới là nghiên cứu và phương án được cân nhắc **ở giai đoạn thiết kế**, giữ lại để trình bày lý do lựa chọn. Những điểm hiện thực khác với thiết kế ban đầu:
>
> - Thêm bộ mapping thương mại riêng cho bộ dữ liệu khóa luận và lineage theo giá trị.
> - Trang soạn JSON chính sách trên UI đã bỏ; chính sách chỉ đọc.
> - Nội dung trang chuyển từ lưu inline sang object store.
>
> Hành vi hiện tại xem [spec.md](spec.md) và [plan.md](plan.md).

<!-- as-built-note -->-end
# Research Decisions — L2-M04 Data Cleaning & Normalization

This Phase 0 artifact resolves technical choices without implementing M04 or promoting checkpoints.

## R-01 — Upstream typed-reference resolution

**Decision**: Preserve M01 `ProcessingStepCommandV1`. Add additive M02/M03 owner-public resolver
requests that accept organization, `consumer_module=L2-M04` and the generic immutable artifact from
M01, then return the existing typed batch reference. M04 builds the existing strict reader request
from that owner response.

**Rationale**: M01's generic artifact lacks manifest/asset and M03 document identity. An owner
resolver closes the gap without a breaking command version or private query.

**Alternatives considered**: M01 command v2 with embedded upstream DTOs (large compatibility blast
radius); free-form metadata (unverifiable); querying upstream tables (constitutional violation).

## R-02 — Immutable policy resolution

**Decision**: Resolve policy by exact organization + M01 workflow policy/version + upstream source/
asset + input kind through an append-only M04 assignment catalog. The resolved normalization and
mapping policy IDs/versions/checksums enter the semantic effect before work starts.

**Rationale**: Current command context carries workflow policy but not M04 mapping checksum. An
immutable assignment keeps v1 compatible and prevents "current policy" drift.

**Alternatives considered**: Mutable current-policy lookup; policy hidden in free-form command data;
using workflow policy itself as mapping policy.

## R-03 — Canonicalization and identity

**Decision**: Register `L2-M04-CANONICAL-JSON-V1`: UTF-8, sorted string keys, compact separators,
significant arrays, typed finite decimals/temporals, no binary float, deterministic omission rules
and domain-separated SHA-256 for fields, events, lineage, observations, units and roots. Operational
timestamps, workers and attempts do not enter semantic identity.

**Rationale**: M04 field states and lineage require their own canonicalization version; M02/M03
versions cannot define M04 semantics.

**Alternatives considered**: Reuse M03 canonicalization; ordinary serializer output; random IDs.

## R-04 — Text pipeline

**Decision**: Apply `Unicode → whitespace → case` in that order, emitting one event per changed
stage. Defaults are NFC, whitespace `PRESERVE`, case `PRESERVE`. NFKC/casefold require explicit
field policy. Unicode database/runtime version enters policy provenance.

**Rationale**: Order changes results; implicit trimming/folding loses evidence and can collide IDs.

**Alternatives considered**: lower/trim defaults; one opaque combined transform; host-locale rules.

## R-05 — Email, phone and customer identifiers

**Decision**: Pin `idna==3.20` for domain IDNA and `phonenumbers==9.0.41` for phone metadata. Email
local-part stays unchanged by default; domain uses a registered IDNA profile. Phone E.164 output
requires explicit international form or policy region evidence. Customer codes use source-specific
grammars and always preserve raw spelling/leading zeros.

**Rationale**: These datasets/algorithms change and therefore must be policy provenance. Phone
parsing without region evidence is ambiguous.

**Alternatives considered**: stdlib IDNA 2003 only; handwritten global phone rules; punctuation
stripping or numeric coercion. Sources: [idna 3.20](https://pypi.org/project/idna/3.20/),
[phonenumbers 9.0.41](https://pypi.org/project/phonenumbers/9.0.41/).

## R-06 — Temporal values

**Decision**: Use typed `DATE`, `LOCAL_TIME`, `LOCAL_DATETIME`, `OFFSET_DATETIME`, `INSTANT` and
`DURATION` values. Parse only field format/locale allowlists. Named-zone conversion uses stdlib
`zoneinfo` with pinned `tzdata==2026.5`; DST gaps/overlaps require explicit rule or stay invalid/
ambiguous. Preserve raw representation, zone, offset and resolution event.

**Rationale**: Host timezone/database makes replay environment-dependent.

**Alternatives considered**: host timezone/locale; guessing day/month; treating all values as UTC.
Source: [tzdata 2026.5](https://pypi.org/project/tzdata/2026.5/).

## R-07 — Decimal, currency and units

**Decision**: Use exact finite decimals with policy separators, exponent/scale and rounding mode.
Currency requires an explicit versioned ISO-code rule; a bare ambiguous symbol stays unresolved.
Units use versioned canonical codes and exact affine formula `(value × multiplier) + offset`, with
dimension checks. No live exchange-rate or unit service exists in MVP.

**Rationale**: Binary floats, implicit locale and multiplicative-only conversion produce false
valid values.

**Alternatives considered**: float; runtime locale parser; currency inference from other rows;
generic conversion library defining contract meaning.

## R-08 — Closed null/value states

**Decision**: Model `VALID`, `MISSING`, `EXPLICIT_NULL`, `EMPTY`, `UNKNOWN`, `INVALID`, `REDACTED`
as a discriminated union. Non-valid states carry no normalized value. Empty subtype and raw evidence
remain explicit. A derived default is a separate field with contributors/rule, never an overwrite.

**Rationale**: Nullable scalars collapse business-distinct evidence.

**Alternatives considered**: one null; status string beside an arbitrary value; automatic default.

## R-09 — Transformation lineage

**Decision**: Store a deterministic acyclic graph: source nodes, normalized-field nodes and ordered
rule edges with before/after checksums. Derived contributors sort by canonical source identity/path.
Events and observations never carry raw PII/body; the lineage root is part of output checksum.

**Rationale**: Full auditability without duplicating sensitive values into operational metadata.

**Alternatives considered**: final value plus policy ID; human text log; random event IDs; batch-only
lineage.

## R-10 — Drift and review

**Decision**: New/missing/type-changed/mixed/unmapped/ambiguous input emits safe, versioned
observations. Policy may allow complete `REVIEW_REQUIRED` output with preserved evidence, but it
cannot report fully mapped or silently drop content. M08 owns review outcome.

**Alternatives considered**: fail every drift; silent ignore; M04 approving quality.

## R-11 — Dedupe and replay

**Decision**: Delivery semantic key includes tenant, typed upstream identity/checksum, both policy
checksums and output kind. Same-policy replay reuses receipt. New-policy replay creates a successor.
Within-source duplicate assessment only annotates deterministic groups scoped to one source/asset;
no collapse/survivorship.

**Alternatives considered**: command ID dedupe; key without policy; cross-source comparison; merge.

## R-12 — Checkpoints, persistence and visibility

**Decision**: Record checkpoints use batch+next record ordinal; document checkpoints use M03 cursor+
next reading order; terminal checkpoints bind sealed root. Stage content first, then atomically commit
unit receipt, field index, events, observations, successor checkpoint and outbox. PostgreSQL
`m04_*` stores safe metadata; content port stores values/units/roots. Public read is terminal-only.

**Rationale**: Recovery needs private durable work while consumers require complete-only visibility.

**Alternatives considered**: mutable cursor; bodies in SQL/messages; publish each unit; direct Layer
3 write.

