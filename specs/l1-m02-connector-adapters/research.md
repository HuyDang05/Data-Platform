<!-- as-built-note -->
> **Ghi chú as-built (2026-12-01).** Nội dung bên dưới là nghiên cứu và phương án được cân nhắc **ở giai đoạn thiết kế**, giữ lại để trình bày lý do lựa chọn. Những điểm hiện thực khác với thiết kế ban đầu:
>
> - Kế hoạch ban đầu bao nhiều connector hơn; hiện thực tập trung MongoDB và Google Drive.
> - Bổ sung reader v2 cho tài sản đã phát hành để phục vụ Layer 2 và truy vết lineage.
>
> Hành vi hiện tại xem [spec.md](spec.md) và [plan.md](plan.md).

<!-- as-built-note -->-end
# Phase 0 Research — L1-M02 Connector & Protocol Adapters

**Date**: 2026-10-12  
**Status**: Complete for business-logic planning; no unresolved clarification remains.

## R01 — Delivery boundary

**Decision**: Implement only contracts and deterministic business/application logic in this phase. Represent provider interaction through fakes and provider-neutral ports.

**Rationale**: The user explicitly deferred environment, security, and performance work. A no-I/O slice can still prove ownership, pinning, registry, compatibility, and metadata semantics without making operational claims.

**Alternatives considered**: choose/install six provider SDKs now (out of scope); create placeholder transport adapters (would look implemented without evidence); postpone all M02 work (unnecessary because core logic is independently testable).

## R02 — Module shape

**Decision**: Create `data_platform.layer1_integration.m02_connector_adapters` as the owning module with domain, application, contracts, and composition packages. Do not build production logic in the historical generic `layer1/adapters` skeleton.

**Rationale**: Matches the constitution’s module-first rule and the proven M01 package shape.

**Alternatives considered**: one package per provider as separate modules (fragments ownership); generic Layer 1 domain/application folders (ambiguous owner); microservices (violates modular-monolith baseline).

## R03 — Registry state and persistence

**Decision**: Model the adapter registry as an immutable catalog of reviewed descriptor/factory bindings injected at composition. L1-M02 owns no database tables or migrations in this slice.

**Rationale**: Descriptor identity is release/configuration input, not mutable business data. An immutable catalog makes selection and exact resolution deterministic and keeps environment work deferred.

**Alternatives considered**: registry database (adds state/migrations); runtime plugin scanning (non-deterministic supply-chain boundary); mutable global singleton (test/order leakage).

## R04 — Pre-DRAFT selection and exact lookup

**Decision**: The M01-owned `AdapterDescriptorReader` exposes two requests: `select_for_new_config(source_type, required_major)` and `get_exact(source_type, adapter_pin)`. M02 implements both. Selection requires exactly one eligible descriptor; exact lookup compares key, full version, checksum, and source type.

**Rationale**: This implements both user-selected option A decisions: M01 owns its consumer port, and M01 selects/persists a pin before creating a DRAFT. Separate operations prevent an exact lookup from silently acting like version selection.

**Alternatives considered**: public query service owned by M02 (rejected option B); M01 infrastructure projection bridge (rejected option C); highest-version-wins (implicit upgrade/ambiguity); source-type-only lookup (cannot prove pin integrity).

## R05 — L1-C02 compatibility

**Decision**: Keep L1-C02 v1.0 syntactically backward-compatible: historical payloads may omit/null `adapter_pin`. Change the M01 producer/domain invariant so every new register/create-config flow emits and persists an exact pin. A schema-level required field needs a future v2 migration.

**Rationale**: Optional-to-required in the existing schema would be breaking. Producer strengthening is compatible for current consumers while meeting the target flow without an environment migration.

**Alternatives considered**: mutate v1 required list (breaking); immediately introduce v2 and migrate storage (outside this phase); allow new unpinned DRAFTs (violates resolved decision).

## R06 — Status and compatibility behavior

**Decision**: ENABLED is selectable for new configs; DEPRECATED may resolve only when already pinned and returns a warning; DISABLED is never selected and rejects new work. Compatibility is a pure report with decision `COMPATIBLE`, `DEPRECATED`, or `INCOMPATIBLE` plus stable reasons.

**Rationale**: Separates registry fact from lifecycle action. M03 remains responsible for existing reference/grace behavior.

**Alternatives considered**: boolean `enabled` (loses deprecation semantics); registry mutates references (wrong owner); automatic repin (breaks immutability).

## R07 — C05 ownership

**Decision**: M03 owns `TechnicalDiscoveryV1` and its consumer port; M02 implements the port and maps provider facts to that contract. The schema in this feature directory is a convergence candidate, not unilateral M02 baseline.

**Rationale**: The consumer owns the application port and manifest-facing needs. This prevents M02 from importing M03 internals or defining M03 run state.

**Alternatives considered**: M02 owns port and DTO (provider-driven contract); shared owner (violates single ownership); generic unversioned dictionaries (not contract-first).

## R08 — C10 payload classification

**Decision**: M02 owns L1-C10. Open/close/reference/cursor/error envelopes are metadata/control. Business payload is legal only in `ReaderPageV1.items` delivered to Layer 2. No validation/discovery type can contain that field.

**Rationale**: Gives Layer 2 a stable public boundary while making the Layer 1 no-business-read rule structurally testable.

**Alternatives considered**: share C05 page types with the reader (payload leakage); provider-native page objects (coupling); place reader inside Layer 2 (loses connector capability owner).

## R09 — Six-provider business representation

**Decision**: Each source type has a pure permitted-operation policy and canonical metadata normalizer. Transport gateways and provider SDK mappings are deferred.

**Rationale**: Operation allowlists and metadata semantics are business rules and can be tested without network access.

**Alternatives considered**: one generic dictionary policy (weak typing); implement transport and policy together (blocks independent logic tests); omit provider distinctions (cannot meet BR07–BR12).

## R10 — Error and cursor semantics

**Decision**: Use strict `NormalizedAdapterErrorV1` and `ProviderCursorV1`. Cursor binds to adapter/source/config/run/kind and is opaque to M03. Errors carry stable code/category/retryability but no native exception fields.

**Rationale**: Consumers need deterministic branching and safe resume semantics independent of SDK choice.

**Alternatives considered**: raw exceptions (provider coupling); free-form error dictionaries (unstable); unbound cursor string (cross-run/config replay risk).

## R11 — Verification and checkpoint status

**Decision**: Produce unit, contract, architecture, compatibility, and deterministic business-journey evidence labeled `BUSINESS_LOGIC_ONLY`. Keep L1-CP02 DRAFT.

**Rationale**: The constitution forbids completion claims without relevant integration/security/performance evidence. Those gates are deferred by scope.

**Alternatives considered**: mark CP02 PASS using fakes (false claim); skip a deterministic journey (weak cross-boundary proof); run unavailable environment gates (scope violation).

## Deferred decisions

Provider SDKs, transport/client lifecycle, secret resolver implementation, TLS/egress policy mechanics, retry timing, telemetry, numeric resource enforcement, benchmarks, deployment, and production activation are intentionally deferred. They are not open technical questions for this business-logic plan.

## R12 — Catalog versus executable binding

**Decision**: Maintain an immutable 15-definition catalog separately from the executable adapter
binding registry. Neither collection derives or mutates the other.

**Rationale**: Product visibility, thesis scope, evidence-backed runtime readiness and executable
code are independent facts. Conflating them made PostgreSQL and legacy source types appear usable.

**Alternatives considered**: extend `AdapterCatalog` with placeholder factories (fake capability);
derive cards from bindings (cannot show catalog-only items); store duplicate lists per consumer
(drift and violates single source of truth).

## R13 — Initial runtime status

**Decision**: All 15 definitions begin non-AVAILABLE in this work package. Existing PostgreSQL code
is a legacy regression binding, not evidence for the external PostgreSQL product card.

**Rationale**: No new provider conformance evidence is produced here, and PostgreSQL is catalog-only.

**Alternatives considered**: mark six core connectors AVAILABLE from scope alone (false readiness);
mark PostgreSQL AVAILABLE because demo I/O exists (scope violation).

## R14 — Legacy compatibility

**Decision**: Preserve v1 six-type deserialization and define a deterministic read-only mapping to
catalog keys. New action authorization always uses the catalog policy and never the old enum alone.

**Rationale**: Historical data remains readable without allowing legacy product semantics to leak
into new commands.

**Alternatives considered**: rewrite historical rows (destructive); silently redefine v1 enum
semantics (breaking); remove MCP history (loss of readability).
