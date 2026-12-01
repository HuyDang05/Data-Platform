<!-- as-built-note -->
> **Ghi chú as-built (2026-12-01).** Nội dung bên dưới là nghiên cứu và phương án được cân nhắc **ở giai đoạn thiết kế**, giữ lại để trình bày lý do lựa chọn. Những điểm hiện thực khác với thiết kế ban đầu:
>
> - Được nối thật bởi `layer4/wiring/` khi `DATA_PLATFORM_ENABLE_LAYER4_UNIFIED_ACCESS_RUNTIME` bật; composition riêng của module mặc định tắt.
>
> Hành vi hiện tại xem [spec.md](spec.md) và [plan.md](plan.md).

<!-- as-built-note -->-end
# Research: L4-M03 Structured Data Retriever

**Baseline**: `d6b22672ce6507909dcd849433b5f59c9a441020`
**Purpose**: resolve Phase 0 choices while preserving real dependency blockers.

## R-01 - Module shape

**Decision**: stateless `layer4.structured_retriever` with framework-free domain values, one
application use case, strict public V1 DTOs and public-contract translation adapters.

**Rationale**: M03 owns request-time read execution and mapping, not transport or storage.

**Alternatives considered**: logic in M01; persistence/cache/worker; direct L3 repository. These
merge ownership, create revocation risk or violate dependency rules.

## R-02 - Structured query authority

**Decision**: M02 must produce a tagged `StructuredQueryDirectiveV1` for one of six L3 query
families. Absence or contradiction blocks before any call.

**Rationale**: current `RetrievalStepV1` cannot distinguish `GET_ENTITY` from `LIST_RECORDS` or
carry collection/fact/predicate parameters.

**Alternatives considered**: infer from anchor/output; let M03 decide; re-read original request;
broad LIST plus post-filter. All break plan authority or safe pagination.

## R-03 - Full snapshot binding

**Decision**: execution input includes exact full binding with CURRENT `projection_version`, receipt
and checksums. M03 never resolves a head.

**Rationale**: current M02 `PlanBindingV1` drops projection metadata required by L3-M01 CURRENT.

**Alternatives considered**: default projection, M03 head lookup or current-head SQL.

## R-04 - Capability proof

**Decision**: capability names query family, selector, allowlists, filter dimensions,
`PRE_LIMIT_PAGE` enforcement, cursor bindings, response binding and producer checksum. Only
SUPPORTED allows a call.

**Rationale**: naming a dimension does not prove enforcement before limit/page.

**Alternatives considered**: boolean availability; broad fetch then cut; generic predicate string.

## R-05 - Initial pagination

**Decision**: disable incoming/next cursor until full context binding is accepted. Each future page
is a new bounded execution with immutable context.

**Rationale**: current L3 cursor binds org/query/visibility but not policy/principal/purpose.

**Alternatives considered**: raw pass-through; silent reset. Preferred future choices are an outer
L4 cursor or versioned L3 cursor.

## R-06 - Call and budget model

**Decision**: one call/one page initially, effective limit <=100, deadline narrowing and no implicit
retry. Never search until a permitted match appears.

**Rationale**: preserves plan semantics and bounded cost.

**Alternatives considered**: L3 maximum 500, auto-pagination or unbounded transient retries.

## R-07 - Atomic response validation

**Decision**: validate envelope then every item; any organization/correlation/binding/artifact/query
mismatch, contradiction or over-limit page rejects the step.

**Rationale**: returning a trusted subset hides producer integrity failure.

**Alternatives considered**: drop invalid items or translate mismatch to NOT_FOUND.

## R-08 - Hit contract

**Decision**: M03 owns a stable typed Layer 4 hit while consuming public L3 DTOs. Payload variants
preserve producer semantics and mark lineage `UNVERIFIED_REFERENCE`.

**Rationale**: M06/M07 need Layer 4 semantics without depending on L3 internals.

**Alternatives considered**: re-export L3 response; generic JSON; duplicate private DTOs.

## R-09 - Status and necessity

**Decision**: closed M03 statuses distinguish success, authorized no-match, denial, filter gap,
snapshot/cursor/integrity, dependency readiness/failure and budget/deadline. REQUIRED/OPTIONAL is
copied from the plan.

**Rationale**: denial/dependency failure cannot become NO_MATCH.

**Alternatives considered**: empty list for all failures; raw L3 exceptions; retriever-owned degrade.

## R-10 - Ordering and determinism

**Decision**: preserve accepted producer page order and map deterministically. Do not sort across
pages or claim global order before producer pagination semantics exist.

**Rationale**: reordering can change cursor meaning.

**Alternatives considered**: client-side global sort or random hit IDs.

## R-11 - Evidence separation

**Decision**: unit/contract/security/architecture fixtures are local candidate evidence. CP02 needs
real PostgreSQL, accepted M04 head/receipt, >501 and denied-first fixtures on one SHA. CP06 adds full
quality/race/performance gates.

**Rationale**: current L3 integration/E2E uses SQLite and does not prove read pushdown or grants.

**Alternatives considered**: treat the integration marker, SQLite or multi-SHA evidence as PASS.

## R-12 - Error and diagnostic grammar

**Decision**: M03 owns stable `L4-M03-*` codes and safe counters/references; M01 maps transport.
Diagnostics exclude payload, denied IDs, tokens, SQL/table/DSN and secrets.

**Rationale**: allowlisted owner codes are testable and non-enumerating.

**Alternatives considered**: expose L3 codes or free-form exceptions.

## Resolved unknowns and producer blockers

There are no user clarifications. Runtime/module/test choices are resolved. Producer blockers with
fail-closed defaults remain: M02 directive/full binding, M08 obligation mapping, L3 pre-limit
capability, receipt/projection echo, cursor ownership, GET_ENTITY include semantics, relation
direction and safe-error envelope review.
