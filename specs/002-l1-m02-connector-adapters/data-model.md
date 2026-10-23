# Data Model — L1-M02 Connector & Protocol Adapters

**Status**: Business-logic design; no persistence or migration.  
**Ownership**: L1-M02 owns the values and services below except the explicitly named M01/M03 contracts.

## Aggregate and value model

### AdapterDescriptor

Immutable public identity with `schema_version`, `adapter_key`, semantic `adapter_version`, `source_type`, `checksum`, `status`, supported config/manifest/protocol versions, capability set, and minimum runtime version. Optional deprecation information never changes pin identity.

Rules:

- key/version/checksum/source type form an exact immutable identity;
- one descriptor represents one reviewed implementation package;
- unknown status/capability/version syntax is rejected;
- factory/client/secret/endpoint/provider-native values are never public fields.

### AdapterBinding

Internal composition value containing one `AdapterDescriptor` plus a factory token/callable. It is not serializable and never crosses the M02 boundary. The descriptor is the public fact; the binding is implementation detail.

### AdapterCatalog

Immutable domain service built from `AdapterBinding` values.

Indexes:

- exact identity: `(source_type, adapter_key, adapter_version, checksum)`;
- selectable family: `(source_type, major_version)`.

Construction rejects duplicate exact identities, the same key/version with multiple checksums, descriptor/binding mismatch, and ambiguous ENABLED candidates for one selectable family.

Operations:

- `select_for_new_config(source_type, required_major)` returns the only ENABLED descriptor or a stable failure;
- `resolve_exact(source_type, pin)` returns the exact binding, including DEPRECATED when already pinned, but rejects DISABLED for new work;
- `describe_exact(...)` returns only the public descriptor fact;
- `assess_compatibility(...)` returns a report and changes no state.

### AdapterPin

Reuses the M01 public value: `key`, full semantic `version`, and `checksum`. It is embedded in every newly produced M01 configuration DRAFT. A pin is never updated; a different pin requires a new config version.

### DescriptorSelectionRequest

Ephemeral request with `source_type` and `required_major`. It exists only before a DRAFT is built. Selection failure leaves no persisted config.

### AdapterCompatibilityReport

Immutable result with exact pin, descriptor identity, decision, dimension results, stable reason codes, and warnings. Dimensions cover source type, key/version/checksum, config schema, manifest schema, protocol revision, runtime floor, status, and required capability. The report cannot mutate or recommend an implicit upgrade.

### TechnicalValidationResult

Provider-neutral result for one operation: adapter identity, source/config identifiers, outcome, validated capability facts, optional normalized error, and deterministic evidence facts. It contains no M03 run transition or provider-native response.

### TechnicalStructurePage

M03-owned contract value produced by M02. It contains adapter/source/config/run bindings, one canonical page of technical items, deterministic ordering metadata, and an optional `ProviderCursor`. Item kinds are a closed union:

- relational relation/column/constraint/index metadata;
- Mongo collection/view/validator/index metadata;
- object/file entry metadata;
- OpenAPI operation/schema descriptors;
- MCP resource/tool/prompt descriptors.

No item contains rows, documents, object bytes/text, REST business responses, or MCP execution results.

### ProviderCursor

Opaque continuation value with schema version, adapter pin, source/config/run identifiers, cursor kind, opaque value, and integrity checksum. Equality/binding validation is deterministic. It is not an ingestion checkpoint and has no persistence owned by M02.

### NormalizedAdapterError

Immutable error with code, category, retryability, safe message, operation, attempt, cause fingerprint, and optional safe provider status. Categories and codes are closed for v1. Native exception, headers, query text, body, credential, and provider objects are not fields.

### ReaderOpenRequest / ReaderHandle / ReaderPage

L1-C10 control values owned by M02. `ReaderOpenRequest` carries an M03-owned reference view plus exact adapter/config/scope/capability bindings. `ReaderHandle` freezes those bindings. `ReaderPage` may contain business payload only for Layer 2; it is a distinct type from `TechnicalStructurePage`.

## Relationships

- `AdapterCatalog` contains many `AdapterBinding`; each binding contains exactly one descriptor.
- `AdapterPin` identifies exactly one binding within a catalog snapshot.
- One source/config version embeds one pin; M02 stores neither source nor config.
- A compatibility report compares one pin/request context with one descriptor.
- Validation/discovery outputs reference one exact pin and one source/config; M03 stores/interprets them later.
- A provider cursor belongs to exactly one adapter/source/config/run/kind tuple.
- A reader handle derives from exactly one active read-reference view and cannot broaden its scope.

## Invariants

1. New M01 DRAFT creation never completes without an exact pin.
2. Exact resolution never falls back to source type, latest, nearest version, or another checksum.
3. Selection has exactly one result; zero and multiple eligible descriptors are errors.
4. ENABLED may be selected; DEPRECATED may only honor an existing pin; DISABLED cannot start new work.
5. Compatibility evaluation and resolution are side-effect free.
6. Technical validation/discovery models and reader payload models are disjoint.
7. Cursor binding mismatch fails; no silent restart occurs.
8. M02 never changes M01 config state, M03 run/manifest/reference state, or Layer 2 ingestion state.

## Logical transitions

### Descriptor status interpretation

`ENABLED → DEPRECATED → DISABLED` is supplied by reviewed catalog configuration, not mutated by this module at runtime. M02 interprets the snapshot:

- ENABLED: selectable and exactly resolvable;
- DEPRECATED: not selected for new configs; an existing exact pin resolves with warning under reviewed policy;
- DISABLED: not selected; new work fails. Existing-reference grace action belongs to M03.

### New configuration pin flow

`request without pin → SELECTED exact descriptor → DRAFT persisted with pin`.

Any selection/validation/unit-of-work failure ends with no new DRAFT. `DRAFT(unpinned)` is not a state produced by the target flow.

### Reader flow

`open request → binding checks → handle OPEN → zero or more pages → CLOSED`.

Reference expiration/revocation prevents a new page at the reviewed safe boundary. The business slice models this state machine but does not perform provider I/O or M03 lifecycle writes.

## M01 compatibility change

L1-C02 v1 remains able to deserialize historical missing/null pins. M01 register/create-config application logic obtains the descriptor before constructing `SourceConfiguration`, then commits the exact pin with the immutable DRAFT using the existing transaction. No column/table/migration change is required because M01 already stores `adapter_pin`.

The M01 consumer port owns these shapes conceptually:

```text
select_for_new_config(source_type, required_major) -> AdapterDescriptorFact
get_exact(source_type, adapter_pin) -> AdapterDescriptorFact | None
```

`AdapterDescriptorFact` replaces boolean `enabled` with the closed status and includes capabilities/compatibility facts needed by M01. M01 never receives a factory.

## No-storage decision

L1-M02 business logic owns no durable entity, table, repository, unit of work, or migration namespace. Catalog construction is composition-time input. Future operational work may introduce packaging/configuration mechanics only after a separate ownership and environment plan; it must not turn M02 into owner of M01/M03 state.

## 2026-10-15 Catalog model delta

### ConnectorDefinition

Immutable product definition with `key`, localized names, provider, `project_scope`,
`runtime_status`, `native_category`, native capabilities, accepted data kinds,
`adapter_available`, optional config-schema version, safe icon reference, summary, allowed actions
and disabled reason.

### ConnectorDefinitionCatalog

Immutable mapping of exactly 15 unique definitions. Construction validates the exact key set, 6/9
scope partition, data-kind rules, action consistency and safe initial availability.

### ConnectorCapabilityDecision

Pure result for `(connector_key, action, requested_data_kind, compatible_binding)` containing
`allowed`, stable `code`, safe `reason` and the server-computed action set. Denial is the default.

### LegacySourceTypeMapping

Read-only mapping: `POSTGRESQL→postgresql`, `MONGODB→mongodb`,
`S3_COMPATIBLE→s3-compatible`, `GOOGLE_DRIVE→google-drive`,
`REST_OPENAPI→rest-api`; `MCP_SERVER` maps to hidden historical identity and never a catalog entry.

### AssetEligibility

Closed values `ELIGIBLE`, `NEEDS_REVIEW`, `OUT_OF_SCOPE`. Publication accepts only ELIGIBLE assets
or assets promoted by an authorized, audited review decision. Unknown file structure defaults to
NEEDS_REVIEW.

### Invariants

1. Catalog keys equal the approved 15-key set exactly.
2. THESIS_CORE count is six; CATALOG_ONLY count is nine.
3. Catalog-only definitions have no accepted thesis data kinds or mutation actions.
4. Mutation requires THESIS_CORE + AVAILABLE + compatible binding + accepted target data kind.
5. Adapter presence never changes runtime status; catalog presence never creates a binding.
6. No definition is AVAILABLE in this work package.

## Provider-normalized asset node (2026-10-23)

`ProviderAssetNode` contains stable provider identity, connector key, node kind, optional parent
identity, display name/path, normalized UTC timestamps and nullable technical metadata. Drive node
kinds are drive/root, folder and file; MongoDB node kinds are database, collection and index.
Container nodes participate in hierarchy but are not publishable file assets. No node contains
document, object or file content.

`AssetEligibilityDecision` contains the closed state, stable reason and policy version
`asset-eligibility-v1`. The decision is based on provider metadata/MIME, never filename extension.
