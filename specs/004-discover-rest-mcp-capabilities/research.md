# Research — F003 REST API and MCP Capability Discovery

**Feature**: [F003 specification](./spec.md)

**Date**: 2026-09-18

**Status**: Complete — no unresolved technical clarifications

## 1. Existing Layer 1 Baseline

### Decision

Extend the F002 connector registry, source/configuration/scope unions, operation workflow,
`CompleteDiscoverySnapshot`, catalog repository and v2 API implementation. Introduce a shared
v3 public contract only where closed v2 enums/shapes cannot represent REST/MCP capabilities.
Keep `/api/v1`, `/api/v2` and queue task v1.0 unchanged.

### Rationale

The repository already has:

- source types `POSTGRESQL` and `PDF_COLLECTION`;
- immutable configuration/scope versions and connection-test gate;
- a connector registry and credential-resolver registry;
- asynchronous operation tasks carrying references only;
- provider-neutral atomic snapshot publication;
- canonical asset identity, fingerprint, immutable metadata versions, issues and provenance;
- tenant-scoped source/run/asset queries.

F003 needs new union branches, capability metadata and richer lifecycle/result projections,
not a second workflow. A v3 API is necessary because v2 uses closed source, asset, result and
run-state enums. Changing those schemas in place would violate compatibility.

### Alternatives Considered

- **Create REST/MCP-specific tables and endpoints**: rejected because it duplicates the shared
  registry/run/catalog and violates F003 and the constitution.
- **Mutate v2 closed enums in place**: rejected because existing exact-contract regression
  tests promise v2 compatibility.
- **General arbitrary dictionaries everywhere**: rejected because it removes contract
  validation and moves protocol rules into consumers.

## 2. Delivery Sequence

### Decision

Plan one feature with three implementation slices:

1. shared v3 source/run/asset and generic snapshot extensions;
2. F003A OpenAPI discovery;
3. F003B MCP capability discovery and tool policy.

Each protocol slice has an independent fixture and end-to-end test. Both use the same shared
publication path.

### Rationale

REST and MCP are independently demonstrable, while the source/run/versioning foundation is
common. Building REST first exercises generic operation metadata and snapshot drift before
adding protocol negotiation and tool policy.

### Alternatives Considered

- **Two disconnected features**: rejected because it encourages duplicated contracts.
- **Implement both adapters before any vertical result**: rejected because it delays feedback.
- **MCP first**: viable, but REST has a simpler fixture and de-risks generic schema
  canonicalization/publication sooner.

## 3. OpenAPI Profile and Validation

### Decision

Support OpenAPI Description **3.1.1** for F003. Add
`openapi-spec-validator==0.8.5` for document-level validation. Move pinned
`PyYAML==6.0.3` to runtime and parse with a strict safe loader that rejects duplicate/non-string
mapping keys, non-finite numbers and unsupported tags. Keep `jsonschema==4.25.1`, declare the
already-resolved `referencing==0.37.0` directly because the resolver imports it for JSON Schema
2020-12 `$id`/`$anchor` semantics, and do not add `openapi-core` because F003 never validates
or unmarshals live business requests/responses.

### Rationale

`openapi-spec-validator` 0.8.5 supports OAS 3.1 and Python 3.12, and accepts the repository's
existing `jsonschema==4.25.1` pin. Version 0.9.0 was rejected because it requires
`jsonschema>=4.26.0`, which would force an unrelated foundation upgrade. The validator checks
specification structure without introducing a runtime business-operation client. OAS 3.1
aligns Schema Objects with JSON Schema 2020-12 and covers all gold-fixture contract metadata.

Official references:

- [OpenAPI Specification 3.1.1](https://spec.openapis.org/oas/v3.1.1)
- [openapi-spec-validator 0.8.5](https://pypi.org/project/openapi-spec-validator/0.8.5/)

### Alternatives Considered

- **OpenAPI 3.2.1**: rejected for this slice because the user selected 3.1.1 and broader profile
  support adds compatibility cases without improving the demo.
- **openapi-core**: rejected because request/response runtime processing is out of scope.
- **Hand-written structural validation only**: rejected because incomplete OAS validation
  would silently accept unreliable catalogs.

## 4. OpenAPI Document Acquisition

### Decision

Represent the document location as a closed union:

- managed object/file reference resolved by an existing internal reference port; or
- approved HTTPS URL fetched through a dedicated metadata-document fetch port.

Use `httpx==0.28.1`, already pinned for development, as the direct HTTP implementation and move
it to runtime dependencies for F003. The fetcher returns bytes, final approved origin,
media type, checksum and retrieval provenance. It never exposes a generic HTTP client to the
domain or follows an unapproved redirect.

### Rationale

A narrow fetch port separates source policy from parsing and makes the no-business-call
invariant testable. Managed references and HTTPS URLs need the same byte/document envelope
after acquisition.

### Alternatives Considered

- **Pass arbitrary URL/file path into parser libraries**: rejected because library-controlled
  retrieval bypasses scope and reference policy.
- **Store raw OpenAPI bytes in source configuration**: rejected because configuration should
  contain references and large payloads should remain outside queue/public records.
- **Build a generic crawler**: rejected as explicitly out of scope.

## 5. Bounded `$ref` Resolution

### Decision

Implement a small OpenAPI-specific reference graph resolver around URI resolution, complete
parsed documents, JSON Pointer and JSON Schema 2020-12 base-URI/anchor handling. All document
loads go through the approved fetch port. Reference Objects and Schema Object `$ref` are
handled separately: Reference Object siblings are limited to OAS-defined summary/description
overrides, while Schema `$ref` keeps applicable adjacent JSON Schema keywords. Conflicting
local/referenced Path Item fields make the result incomplete because OAS leaves the behavior
undefined. Use finite document count, total byte, reference-edge and depth budgets. Track
visited `(absolute_document_uri, fragment)` nodes; represent circular edges as references
rather than recursively inlining them.

Resolution outcomes are:

- `RESOLVED_LOCAL`;
- `RESOLVED_EXTERNAL`;
- `CIRCULAR`;
- `UNRESOLVED`;
- `BLOCKED`;
- `BUDGET_EXCEEDED`.

An unresolved schema affecting an operation makes that operation/run incomplete; it is never
silently omitted.

### Rationale

Full dereferencing is not required to catalog an operation and is unsafe for circular schemas.
A graph preserves provenance and produces deterministic finite metadata. Keeping acquisition
behind a policy port allows redirects/external origins to be constrained independently.

### Alternatives Considered

- **Blind recursive dereference**: rejected because circular references can recurse forever and
  repeated schemas inflate metadata.
- **Ignore all external references**: rejected because allowed external references are an
  acceptance requirement.
- **Use parser-provided network loading**: rejected because it cannot enforce the project
  fetch boundary consistently.

## 6. REST Operation Identity and Canonicalization

### Decision

Normalize an operation identity as:

```text
tenant + source + "API_OPERATION" + uppercase HTTP method + normalized path template
```

Path normalization requires a leading slash and preserves path case, percent encoding,
repeated/trailing slashes and template variable names. A separate collision key replaces
template variable names with placeholders; equivalent templated paths such as `/users/{id}`
and `/users/{name}` are invalid rather than silently merged. Duplicate normalized method/path
is an integrity error. `operationId` is optional alias metadata; duplicate aliases create
warnings only.

Canonical metadata sorts unordered collections such as tags, content types, response codes and
security alternatives while preserving semantic order for parameter arrays and tuple-like
schemas. F003 metadata uses RFC 8785/JCS bytes via `rfc8785==0.1.4`, identified as
`sha256-jcs-f003-v1`, before SHA-256 hashing. Provenance/observation fields are excluded.
Existing F001/F002 fingerprint serialization remains byte-for-byte unchanged.

### Rationale

Method/path is the stable protocol-level address identified by the spec. `operationId` is
frequently absent or renamed. Deterministic ordering prevents YAML/JSON serialization order
from creating false versions.

### Alternatives Considered

- **Identity by operationId**: rejected by the specification and duplicate/missing fixtures.
- **Identity by full server URL**: rejected because source ID already scopes the service and
  server declarations may change independently.
- **Fingerprint raw document text**: rejected because formatting/order changes are not
  meaningful contract drift.

## 7. REST Scope and Metadata Shape

### Decision

Use immutable `API_OPERATION` scope rules with effect, optional path pattern, method set and
tag set. At least one ALLOW rule is required; matching DENY wins. An operation matches a rule
when every populated selector matches.

Store service-level metadata once on the discovery result/snapshot reference. Each operation
asset stores:

- normalized method/path and optional alias;
- summary, description, tags and deprecated status;
- parameters by location and requiredness;
- request body content types and schema documents;
- response status/content/schema documents;
- security requirements referencing scheme names;
- callback/webhook declarations as inert metadata;
- document-location and reference-resolution provenance.

### Rationale

Closed selectors satisfy the stated scope without a policy DSL. Keeping service declarations
out of every generic field avoids duplication, while each asset retains enough protocol
metadata and source provenance to stand alone.

### Alternatives Considered

- **Create an API service DataAsset**: deferred because DataSource plus snapshot metadata is
  sufficient for the current business outcome.
- **One asset per schema/component**: rejected because F003 catalogs operations, not a general
  schema registry.

## 8. MCP SDK and Profile

### Decision

Use official `mcp==1.29.0`, pinned without CLI extras. This SDK line directly targets MCP
protocol revision **2025-11-25**. Use only client session operations required for
initialization and `resources/list`, resource-template listing and `tools/list`. Prompt
support is recorded from advertised capabilities only; prompts are not listed or expanded.

Official references:

- [MCP lifecycle 2025-11-25](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle)
- [MCP transports 2025-11-25](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)
- [MCP Python SDK 1.29.0](https://pypi.org/project/mcp/1.29.0/)

### Rationale

The official SDK implements Streamable HTTP and stdio framing, lifecycle and typed protocol
messages. Version 1.29.0 is the maintenance line aligned directly with the selected revision,
so it avoids taking on the v2 API transition centered on the 2026 protocol. An adapter-level
profile gate still rejects any negotiated revision other than 2025-11-25. Implementing
JSON-RPC framing and transport from scratch would cost time and increase compatibility risk.

### Alternatives Considered

- **Custom MCP client**: rejected for speed and protocol correctness.
- **SDK v2.2.0**: deferred because it primarily targets revision 2026-07-28 and introduces a
  larger API/dependency transition than the selected profile requires.
- **MCP revision 2026-07-28**: rejected because the selected profile is 2025-11-25 and the newer
  stateless lifecycle materially changes adapter behavior.

## 9. MCP Transport Configuration

### Decision

Use closed configuration branches:

- `MCP_STREAMABLE_HTTP`: approved HTTPS endpoint plus `credential_ref`;
- `MCP_TRUSTED_STDIO`: allowlisted `server_definition_ref` resolving to executable and fixed
  arguments owned by platform configuration.

User requests never contain a shell command. The resolver returns a structured executable path
and argument list directly to the MCP transport without shell interpretation.

### Rationale

This supports the required remote transport and trusted local demo while keeping process
execution outside business input.

### Alternatives Considered

- **Arbitrary command string**: rejected by the feature requirements.
- **Remote HTTP only**: viable for production but would omit the required trusted local demo.
- **Support legacy SSE transport**: rejected because F003 scopes remote transport to Streamable
  HTTP.

## 10. MCP Pagination and Snapshot Consistency

### Decision

List each capability kind to completion using returned opaque cursors, with independent
item/page counters and duplicate-cursor detection. Capture server identity/profile at start and
compare stable capability evidence where available. A relevant resource/tool
`list_changed` notification observed during enumeration, disconnect, repeated cursor,
configured-limit hit, duplicate identity or malformed integrity-critical item produces an
incomplete result. Cursors are never persisted across sessions.

Incomplete runs persist a safe run summary/issues but do not call canonical snapshot
publication. Valid observations need not be staged in F003.

### Rationale

The current catalog has atomic complete-snapshot publication but no staging catalog. Not
publishing incomplete results is the smallest behavior that preserves last-known-good and
prevents false missing.

### Alternatives Considered

- **Publish valid items from a partial listing**: rejected because it changes the current
  snapshot without complete evidence.
- **Add staging tables**: deferred because no acceptance outcome requires querying staged
  capability assets.

## 11. MCP Identity and Canonical Metadata

### Decision

Use these identity branches:

```text
resource: tenant + source + "MCP_RESOURCE" + "RESOURCE" + exact canonical URI
template: tenant + source + "MCP_RESOURCE" + "TEMPLATE" + exact URI template
tool:     tenant + source + "MCP_TOOL" + canonical tool name
```

Names are trimmed and validated but not inferred or renamed. Same tool name on another source
is a different asset. Canonical metadata stores server/profile provenance, resource MIME/
annotations, template kind, tool input/output schemas, annotations, risk, execution policy and
policy version. Descriptions remain inert untrusted strings.

### Rationale

Source ID distinguishes servers. Kind prevents a concrete resource and template sharing a URI
from colliding. Schema/policy remains versioned metadata rather than identity.

### Alternatives Considered

- **Identity by display title/description**: rejected as mutable.
- **Global tool name identity**: rejected because servers independently own name namespaces.
- **Separate asset type for templates**: rejected because the shared contract can represent
  template kind within `MCP_RESOURCE`.

## 12. Tool Risk and Execution Policy

### Decision

Evaluate a deterministic internal policy; no LLM or name/description heuristics:

1. explicit destructive or non-read-only annotation, or internal deny classification:
   `SIDE_EFFECTING` plus `HUMAN_APPROVAL_REQUIRED` (or stronger deny);
2. missing relevant annotations, malformed/conflicting annotations, or policy evidence
   conflict: `UNKNOWN` plus `DENY_AUTO_INVOKE`;
3. `readOnlyHint=true`, `destructiveHint=false`, schema passes validation, tool is in the
   source allowlist and internal policy allows it: `READ_ONLY_CANDIDATE` plus
   `READ_ONLY_ALLOWED`.

`READ_ONLY_ALLOWED` is catalog eligibility only. No F003 application port exposes `call_tool`.
Fingerprint includes risk, execution policy and policy-configuration version.

### Rationale

Server annotations are untrusted hints. Requiring both metadata and internal policy satisfies
default deny while still producing useful future-governance state. Omitting an invocation port
creates a structural testable boundary beyond runtime conditionals.

### Alternatives Considered

- **Trust `readOnlyHint` alone**: rejected because server metadata is not a security boundary.
- **Infer safety from names/descriptions**: rejected as non-deterministic and unsafe.
- **Mark every tool `UNKNOWN`**: safe but rejected because the gold read-only-candidate outcome
  would not be demonstrated.

## 13. Shared Run State and Partial Results

### Decision

Extend the shared domain/persistence state machine with `STARTING`, `PARTIAL_SUCCESS`,
`CANCEL_REQUESTED`, `CANCELLED` and `TIMED_OUT`, while preserving existing v1/v2 projections.
F003 execution uses:

- `SUCCEEDED` only after complete atomic publication;
- `PARTIAL_SUCCESS` for useful counts/issues when integrity/listing is incomplete;
- `FAILED` for invalid documents/protocol/capability failure;
- existing finite retry/deadline behavior for transient failures;
- cancellation/timeout terminal paths that never publish late callbacks.

### Rationale

The feature specification explicitly requires these shared states, but current code exposes
only queued/running/succeeded/failed. A shared extension is smaller and more correct than
protocol-specific status flags.

### Alternatives Considered

- **Encode partial as succeeded-with-warning**: rejected because incomplete snapshots must not
  be mistaken for publishable evidence.
- **Leave new states only in the API schema**: rejected because persistence/domain transitions
  would disagree with the contract.

## 14. Canonical Publication and Lifecycle Compatibility

### Decision

Generalize F002 `CompleteDiscoverySnapshot` counters and issue subject from file-specific names
to provider-neutral capability names. Add REST/MCP metadata branches to existing DataAsset and
MetadataVersion tables. Preserve legacy rows and identifiers.

Internally retain existing `NOT_OBSERVED` for the first missing observation to avoid rewriting
F001/F002 history; public v3 projects it as `MISSING`. Add `DEPRECATED` for assets exceeding
the policy threshold (default three consecutive complete absences), with
`consecutive_missing_count`. v1/v2 continue exposing their existing status vocabulary.

### Rationale

This gives F003's required lifecycle vocabulary without breaking historical contracts.
Generalizing snapshot values/repository publication avoids one publication method per source
type.

### Alternatives Considered

- **Create separate REST/MCP asset/version tables**: rejected as a parallel canonical model.
- **Rename all historical `NOT_OBSERVED` values**: rejected as unnecessary compatibility risk.
- **Keep only NOT_OBSERVED forever**: rejected because F003 requires an observable missing/
  deprecated progression.

## 15. Change Classification

### Decision

Store a top-level change category plus deterministic subjects:

- `ADDED`, `REMOVED`;
- `TYPE_CHANGED`;
- `SCHEMA_CHANGED`;
- `SECURITY_CHANGED`;
- `POLICY_CHANGED`;
- `METADATA_CHANGED`.

REST schema/body/parameter/response differences map to schema/type categories; security
requirements map to security; deprecated/title/tag/description to metadata. MCP schemas map to
schema, policy/risk to policy, MIME/annotation/title/description to metadata. Before/after
values are canonical JSON fragments.

### Rationale

The categories match the feature language and remain protocol-neutral. Subjects keep enough
specificity without expanding the enum for every field.

### Alternatives Considered

- **JSON Patch only**: rejected because users need business-readable categories.
- **One enum per possible field**: rejected because it would couple the common model tightly to
  every protocol version.

## 16. Persistence Migration

### Decision

Create one Layer 1 expand migration after the F002 head:

- expand source/configuration/scope/asset/state checks for new closed branches;
- add protocol/profile and generic issue/reference fields where current columns are
  file-specific;
- add `consecutive_missing_count` and status/provenance fields required for missing/deprecated;
- keep metadata details in closed, versioned JSON documents in current configuration,
  scope and metadata-version payloads;
- preserve all existing IDs/fingerprints and v1/v2 projections.

Downgrade must refuse while F003 source/assets exist unless explicit cleanup is performed.

### Rationale

The current polymorphic tables already store source-specific closed documents. An expand
migration is the smallest change and avoids protocol tables that duplicate catalog ownership.

### Alternatives Considered

- **New schema/database**: rejected because Layer 1 owns the existing operational catalog.
- **One table per protocol metadata type**: rejected for the current scale; schemas are read as
  immutable version documents and queried mainly by asset type/policy.

## 17. Public Contract

### Decision

Publish `/api/v3` as the shared source/run/asset surface with closed discriminated unions for
all four source families and five asset types. Add filters for risk/execution policy and an
asset-version comparison endpoint. Keep operation task schema v1.0 byte-for-byte because it
already carries only tenant/source/run/correlation references.

### Rationale

v3 is required by closed v2 compatibility. A shared surface prevents REST/MCP-only endpoint
families. The queue message does not need source type or credentials because workers load
pinned state by ID.

### Alternatives Considered

- **Extend `/api/v2` in place**: rejected as a breaking schema change.
- **Add source-specific APIs**: rejected because consumers should query one catalog.
- **Create queue v2**: rejected because no new worker input is required.

## 18. Fixture and Test Strategy

### Decision

Use:

- static managed OpenAPI YAML/JSON fixtures with version variants and a fake approved fetcher;
- a local MCP fixture server built with the pinned SDK, exposing counters for list/read/call;
- domain tests for scope, identity, canonicalization, fingerprint, diff and tool policy;
- contract tests for v3 plus exact v1/v2/task-v1 regressions;
- migration/repository integration tests for mixed source types and atomic publication;
- independent REST and MCP end-to-end flows;
- focused invariant tests for reference boundary, credential redaction, tenant concealment and
  zero forbidden invocations.

Do not add production load, HA, dashboard, broad transport, full OAuth, exhaustive network
hardening or environment support suites.

### Rationale

This test mix gives direct evidence for the business output and forbidden-call counts while
respecting the request to prioritize product behavior over surrounding work.

### Alternatives Considered

- **Mock all protocol interactions**: rejected because framing/pagination and forbidden-call
  evidence need a real fixture boundary.
- **Use public APIs/MCP servers in CI**: rejected because fixtures would be non-deterministic.
- **Build complete security/operations suites**: deferred; only constitution-blocking
  invariants directly touched by F003 remain.

## 19. Resolved Technical Context

No `NEEDS CLARIFICATION` remains:

- runtime: Python 3.12.11 modular monolith, API plus Celery worker;
- OAS profile/dependency: 3.1.1 and `openapi-spec-validator==0.8.5`;
- MCP profile/dependency: 2025-11-25 and `mcp==1.29.0` without CLI extras;
- HTTP acquisition: `httpx==0.28.1` behind a metadata fetch port;
- canonical fingerprint: `rfc8785==0.1.4`, algorithm `sha256-jcs-f003-v1`;
- reference registry: direct `referencing==0.37.0` plus strict runtime PyYAML;
- persistence: current Layer 1 PostgreSQL schema, one expand migration;
- contract: shared `/api/v3`, existing task schema v1.0;
- delivery: shared foundation, F003A REST, F003B MCP;
- no business API call, resource read or tool invocation path.
