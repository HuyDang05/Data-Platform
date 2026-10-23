# Implementation Plan: L1-M02 — Connector & Protocol Adapters

**Branch**: `002-l1-m02-connector-adapters` | **Date**: 2026-10-12 | **Spec**: [spec.md](spec.md)

## Summary

Deliver the business-logic slice of L1-M02: versioned connector contracts, an immutable six-source descriptor catalog, deterministic pre-DRAFT pin selection, exact pin resolution, compatibility decisions, normalized business outcomes, technical metadata models, provider-operation policies, and the public reader boundary. Provider transports, SDKs, real network calls, deployment/runtime environment, security hardening, performance engineering, migrations, and global bootstrap are deferred.

The slice uses deterministic in-process fakes to prove behavior. It may prepare L1-CP02 but cannot mark the checkpoint PASS.

## Scope lock for this plan

### Included

- L1-C03/C04/C05/C10 and supporting v1 contract candidates with strict schemas and ownership.
- Framework-free registry, descriptor, pin, compatibility, cursor, technical-result, and error models.
- Two descriptor-reader operations: select by `source_type + approved major` before DRAFT creation, and resolve by `source_type + exact AdapterPin` afterward.
- Coordinated M01 business-logic change so register/create-config persists the selected exact pin in the same unit of work as the new DRAFT.
- Source-specific pure policies describing permitted validation/discovery operations and canonical technical metadata for all six source types.
- Deterministic unit, contract, architecture, compatibility, and business-journey tests.

### Deferred

- Provider SDK choice and installation; sockets, HTTP/database clients, credentials, TLS, DNS, egress, retries, telemetry, and real provider calls.
- Security implementation/evidence beyond keeping secret/native-payload fields out of public business contracts.
- Latency, concurrency, memory, payload-size, load, soak, and benchmark implementation/evidence.
- Deployment profiles, containers, cloud accounts, production composition, global bootstrap, and environment proof.
- Database schema or migration changes; M02 owns no durable state in this slice.
- M03 run/manifest/reference implementation and Layer 2 ingestion/reader execution.

## Constitution check

| Gate | Result | Plan evidence |
| --- | --- | --- |
| One owning module and no feature-first package | PASS | Production logic lives under `layer1/connector_adapters`; M01 changes remain in M01 and are identified as a coordinated consumer-owned port change. |
| Versioned contract precedes implementation | PASS | `contracts/` contains strict v1 candidates; maturity stays DRAFT until review. |
| Domain remains framework-free | PASS | Domain uses Python value objects/enums/services only; Pydantic mapping is confined to contract code. |
| Cross-module access uses public contracts only | PASS | M01 owns `AdapterDescriptorReader`; M03 owns its future discovery consumer port; M02 owns C03/C04/C10 and implements the ports. |
| Data/migration ownership is explicit | PASS | Registry is immutable composition input; M02 has no tables, repository, or migration in this slice. |
| Secure and recoverable operation | PASS FOR BUSINESS SLICE | Public schemas exclude secret/native-client fields and no external I/O exists. Runtime security, retry, cleanup, and environment evidence remain mandatory future gates and are not claimed. |
| Verification and evidence gates are defined | PASS | Business gates and deferred gates are separated; CP02 remains DRAFT. |

No constitutional exception or ADR is required. The deferred work cannot be bypassed when provider infrastructure or checkpoint completion is planned.

## Technical context

**Runtime/dependencies**: Python 3.12.11; existing standard library, Pydantic 2.13.5, pytest 9.1.1, jsonschema 4.25.1, Ruff 0.16.6, and mypy 2.3.1. No provider dependency is added.  
**Storage/migration namespace**: N/A for L1-M02 business logic; immutable descriptors/factory bindings are injected at composition. Existing M01 persistence stores `adapter_pin` already; no migration is planned.  
**External systems**: Six protocols are represented only by public contracts, pure operation policies, and deterministic gateways/fakes in this slice.  
**Performance budgets**: Existing spec budgets remain future acceptance requirements; no performance implementation or PASS claim is in this plan.  
**Compatibility strategy**: Strict schema `1.0`; unknown fields/enums fail. L1-C02 v1 remains backward-readable with optional `adapter_pin`, while new M01 producer flows always populate it. Making the schema field required needs a future major-version migration.  
**Open technical unknowns**: None. Operational technology choices are intentionally deferred, not unresolved.

## Contract ownership decisions

| Boundary | Owner | Producer / consumer decision |
| --- | --- | --- |
| L1-C03 `AdapterDescriptorV1` | M02 | M02 produces; M01/M03 consume. |
| `AdapterDescriptorReader` port | M01 | M01 owns select/exact query shape; M02 implements it without exposing registry internals. |
| L1-C04 `TechnicalValidationV1` | M02 | M02 produces normalized validation facts; M03 later consumes and owns run state. |
| L1-C05 `TechnicalDiscoveryV1` and discovery port | M03 | M03 owns the consumer contract; M02 implements it. This plan supplies a review candidate only. |
| L1-C07 reference view | M03 lifecycle, M02 capability interpretation | Reviewed dependency; no lifecycle write by M02. |
| L1-C10 public connector SDK | M02 | Layer 2 consumes; payload is allowed only inside `ReaderPageV1`, never validation/discovery. |
| Error/cursor/compatibility support contracts | M02, except M03 storage of opaque cursor | Stable M02 semantics with no provider-native types. |

## Business flow

1. M01 receives register/create-config input. A caller-supplied pin is checked exactly; otherwise M01 asks its descriptor-reader port to select one ENABLED descriptor for `source_type + approved major`.
2. M02 selection is deterministic: filter source type, major, and eligible status; reject zero or ambiguous candidates; return the exact key/version/checksum fact.
3. M01 constructs the immutable configuration with that pin and persists source/config/audit/outbox/receipt atomically using its existing unit of work. No new DRAFT produced by this flow is unpinned.
4. All later operations resolve `source_type + exact pin`. Version or checksum mismatch fails before a factory is returned; there is no `latest` fallback.
5. Compatibility evaluation returns an explicit decision and reasons without mutating a config, descriptor, run, manifest, or read reference.
6. Technical validation/discovery business services accept provider-neutral inputs and map deterministic gateway facts into C04/C05. Actual gateway transports are deferred.
7. L1-C10 checks reference/config/pin/scope/capability consistency before a reader handle may be opened. Actual payload retrieval is a later Layer 2/provider-infrastructure slice.

## Concrete structure

```text
src/data_platform/layer1/connector_adapters/
├── domain/
│   ├── descriptors.py
│   ├── registry.py
│   ├── compatibility.py
│   ├── technical_metadata.py
│   ├── cursors.py
│   ├── errors.py
│   └── provider_policies/
│       ├── postgresql.py
│       ├── mongodb.py
│       ├── s3_compatible.py
│       ├── google_drive.py
│       ├── rest_openapi.py
│       └── mcp.py
├── application/
│   ├── models.py
│   ├── ports.py
│   ├── select_adapter.py
│   ├── resolve_adapter.py
│   ├── assess_compatibility.py
│   ├── validate_technical_facts.py
│   └── normalize_discovery.py
├── contracts/v1/
│   ├── descriptors.py
│   ├── validation.py
│   ├── discovery.py
│   ├── errors.py
│   ├── compatibility.py
│   └── reader.py
└── composition.py

src/data_platform/layer1/source_registry/
├── application/ports/facts.py              # M01-owned select + exact lookup port
├── application/commands/register_source.py  # coordinated pre-DRAFT selection
└── application/commands/create_config_version.py

tests/layer1/
├── unit/connector_adapters/
├── contract/connector_adapters/
├── architecture/test_connector_adapter_boundaries.py
└── e2e/checkpoints/test_cp02_connector_business_journey.py

specs/002-l1-m02-connector-adapters/
├── plan.md
├── research.md
├── data-model.md
├── contracts/
├── quickstart.md
└── traceability.md
```

No provider `infrastructure/` package is created by this business-logic slice. Existing provider skeletons remain untouched until the deferred provider plan.

## Design artifacts

- [research.md](research.md): decisions and rejected alternatives.
- [data-model.md](data-model.md): framework-free entities, values, invariants, and transitions.
- [contracts/README.md](contracts/README.md): candidate ownership and machine-readable schema index.
- [quickstart.md](quickstart.md): deterministic business validation guide.
- [traceability.md](traceability.md): BR/AC → design → planned test → evidence mapping.

## Delivery sequence

1. Review the contract candidates and register ownership/maturity without promoting a runtime claim.
2. Implement M02 domain values, descriptor catalog, deterministic selection/exact resolution, and compatibility rules.
3. Implement M02 application use cases and provider-neutral ports; add six pure provider-operation/metadata policies.
4. Under M01 ownership, extend `AdapterDescriptorReader` and update register/create-config so the chosen pin is part of the immutable configuration committed in the existing transaction.
5. Add strict contract mappings and consumer fixtures for M01 and future M03/Layer 2 boundaries.
6. Add unit, contract, architecture, compatibility, and deterministic business-journey tests.
7. Record business-logic evidence only. Keep L1-CP02 DRAFT and create follow-up scope for provider infrastructure, security, performance, environment, and production activation.

## Verification strategy

- Unit tests cover duplicate/conflicting registration, selection ambiguity, exact checksum resolution, status behavior, compatibility reasoning, cursor binding, error taxonomy, and six provider policies.
- Contract tests validate all schemas/examples, unknown-field/enum rejection, historical L1-C02 null-pin readability, and mandatory pin production for new flows.
- Architecture tests enforce framework-free domain, no provider SDK imports, no M01/M03 internal imports, and reader/discovery separation.
- M01 business tests prove selection occurs before DRAFT construction and pin/config persistence is atomic in the existing unit of work.
- A deterministic CP02 business journey proves pin → exact resolution → normalized validation/discovery → close using fakes; its result is preparation evidence, not checkpoint PASS.
- Security, performance, real-provider integration, migration/environment, and deployment suites are explicitly not run or claimed in this phase.

## Risks and rollback

- **M01 ownership drift**: M02 must not edit M01 persistence semantics independently; coordinated changes are reviewed by the M01 owner and tested through the M01-owned port.
- **Optional pin confusion**: keep v1 schema backward-readable but enforce non-null for newly created domain objects; a future v2 migration is the only route to schema-required.
- **Selection ambiguity**: fail closed when more than one eligible descriptor exists for a source type/major; no highest-version heuristic.
- **C05 ownership drift**: schema remains M03-owned review candidate; M02 cannot promote it unilaterally.
- **Reader leakage into Layer 1**: public reader payload models exist only for Layer 2 consumption; no Layer 1 use case invokes them.
- **False checkpoint claim**: business evidence is labeled `BUSINESS_LOGIC_ONLY`; CP02 stays DRAFT until deferred gates pass.
- **Rollback**: remove M02 composition bindings and revert the coordinated M01 port/producer change while preserving existing v1 records. No M02 data rollback or destructive migration exists.

## Post-design constitution re-check

The artifact set preserves one module owner, versioned public boundaries, framework-free domain logic, consumer-owned cross-module ports, and explicit no-storage ownership. Deferral is visible and non-bypassable: the plan neither performs provider I/O nor claims security, performance, environment, production, or CP02 completion.

## 2026-10-15 Catalog and capability-policy implementation delta

### Technical context and scope

- Extend the existing Python 3.12 modular-monolith code only; add no provider SDK, network call,
  frontend package, database table or migration.
- L1-M02 owns a framework-free immutable `ConnectorDefinitionCatalog` and a separate existing
  `AdapterCatalog`/binding registry.
- Publish a new `ConnectorDefinitionV1` machine contract plus examples. Preserve existing adapter
  descriptor v1 and legacy M01 source/config v1 fixtures as readable compatibility inputs.
- M01 consumes an M01-owned policy protocol implemented by an M02 facade. M01 does not import M02
  domain or infrastructure.
- M03 owns eligibility and manifest enforcement; only the minimal consumer delta is made there.
- Initial runtime status for every definition is non-AVAILABLE. PostgreSQL's executable demo binding
  stays a regression fixture and is not joined to the external PostgreSQL catalog definition.

### Constitution check

| Principle | Decision |
| --- | --- |
| Module-first | M02 owns catalog/policy; M01 and M03 receive only consumer deltas |
| Contract-first | JSON Schema/example and compatibility decision precede domain/application code |
| Dependency direction | Framework-free domain; consumer-owned protocols; facades implement ports |
| Data ownership | No new persistence or cross-module repository access |
| Secure/recoverable | Denials are safe; no provider I/O/secret material; changes are additive |
| Evidence before claims | Tests and evidence precede task completion; CP02/CP03 stay NOT PASS |

No constitution exception or ADR is required.

## 2026-10-22 runtime-registry delta

Provider construction is selected by an immutable exact-pin registry entry. Each entry binds the
connector key, adapter key/version/checksum, configuration schema/parser, credential resolver,
factory, policy and cleanup callback. MongoDB is executable through its factory. Google Drive
metadata is contract-locked at 1.0.0 but its factory is executable only when both the development
flag and an injected client factory are present; production defaults remain fail-closed. Common
orchestration imports neither PyMongo nor a Google SDK.

### Delivery sequence

1. Add catalog/action/eligibility vocabulary contracts and compatibility examples.
2. Implement immutable 15-definition catalog invariants and pure allowed-action policy.
3. Add list/detail/evaluate application services and M01 consumer-port facade.
4. Guard M01 register/create-config/publish commands before adapter/provider work.
5. Add M03 eligibility vocabulary and publication guard without activating workers.
6. Add contract, unit, architecture, negative API and legacy-regression tests.
7. Update registry/traceability/evidence and keep all runtime statuses non-AVAILABLE.

### Rollback

All changes are additive except command guard injection. Rollback removes the catalog facade/guard
from composition and restores the previous constructors while retaining v1 contract/history files.
No data rewrite or database rollback exists. The PostgreSQL operational store is outside this change.

### Post-design constitution re-check

The design retains one owner for every concept, keeps domain logic framework-free, uses public
consumer ports across M01/M02, adds no cross-module storage, and makes completion dependent on
machine contracts and negative tests. All gates pass at design time.
