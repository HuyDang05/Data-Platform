# L1-M02 Business Contract Candidates

## Connector catalog delta (2026-10-15)

- `connector-definition-v1.schema.json` defines one visible connector product definition.
- `connector-catalog-v1.schema.json` requires exactly 15 definitions at the aggregate boundary;
  domain/model validation additionally enforces the exact key set and 6/9 partition.
- `connector-capability-decision-v1.schema.json` carries the backend-computed action decision and
  stable safe denial code/reason.
- Existing adapter descriptor/source config v1 meanings are unchanged. Legacy values remain
  readable; `MCP_SERVER` is historical and not a sixteenth catalog entry.
- Maturity is `DRAFT / BUSINESS_LOGIC_ONLY`; these contracts do not imply an API route, provider
  implementation, AVAILABLE connector, production activation or checkpoint PASS.

These strict JSON Schema `1.0` files are the reviewed business-logic implementation baseline from
the 2026-10-12 A/A clarification outcome. They are not published runtime contracts and are not
evidence that L1-CP02 has passed. L1-C05 remains an M03-owned DRAFT consumer candidate.

| File | Contract / owner | Intended consumers |
| --- | --- | --- |
| `adapter-descriptor-v1.schema.json` | L1-C03 `AdapterDescriptorV1` / M02 | M01, M03, release tooling |
| `adapter-descriptor-request-v1.schema.json` | M01-owned descriptor-reader request fixture | M02 port implementation and M01 consumer tests |
| `technical-validation-v1.schema.json` | L1-C04 `TechnicalValidationV1` / M02 | M03 |
| `technical-discovery-v1.schema.json` | L1-C05 `TechnicalDiscoveryV1` / M03 | M02 producer, M03 manifest mapping |
| `provider-cursor-v1.schema.json` | `ProviderCursorV1` semantics / M02 | M03 opaque storage and M02 adapters |
| `normalized-adapter-error-v1.schema.json` | `NormalizedAdapterErrorV1` / M02 | M03 and Layer 2 mapper |
| `adapter-compatibility-report-v1.schema.json` | `AdapterCompatibilityReportV1` / M02 | M01, M03, release tooling |
| `public-connector-sdk-v1.schema.json` | L1-C10 / M02 | Layer 2 |

Positive fixtures live under `examples/` with matching base names. Contract tests must also generate wrong-source, wrong-version, wrong-checksum, unknown-field/enum, ambiguous-selection, null-pin history, payload-in-discovery, and cross-boundary cursor negatives.

## Wave S2 decisions encoded

1. M01 owns `AdapterDescriptorReader`; M02 implements both `SELECT_FOR_NEW_CONFIG(source_type, required_major)` and `GET_EXACT(source_type, adapter_pin)`.
2. Selection returns exactly one ENABLED descriptor or fails. Exact lookup never substitutes another version/checksum.
3. L1-C02 v1 stays backward-readable with a nullable pin, while every new M01 DRAFT produced by the target flow contains the selected exact pin.
4. M03 owns C05 and its consumer port; the C05 file here is a review candidate supplied for convergence.
5. M02 owns C10. Business payload is permitted only in `ReaderPageV1.items` for Layer 2. C04/C05 never carry payload.
6. All candidates reject unknown root fields and unknown v1 enum values. Breaking meaning/required-field changes require a new major and migration decision.

## Operational PostgreSQL extension — 2026-10-14

A later user-approved slice added a PostgreSQL-only operational producer without changing CP02:

- `ConnectorOperationV1` carries endpoint, scope, exact pin and `credential_ref_id`, but never
  credential material;
- `FileCredentialResolver` resolves only the configured opaque reference from a git-ignored file;
- `PostgreSQLOperationalAdapter` implements the M03 `ConnectorPort` shape and returns
  `TechnicalValidationV1` / M03-owned `TechnicalDiscoveryPageV1`;
- discovery covers relations/views, columns/defaults, primary/foreign/unique constraints and
  indexes using only `information_schema` and `pg_catalog`;
- provider failures are normalized for authentication, network/DNS/timeout, metadata permission
  and TLS outcomes.

This is module-local PostgreSQL functionality. M03 run persistence, worker orchestration, global
composition, other providers, CP02 promotion and CP03 status remain unchanged.

## Original business-slice limitation

The original schemas covered business shape and compatibility. The PostgreSQL extension above now
covers its narrow provider transport and local file-backed credential resolution. Egress policy,
retry orchestration, telemetry, numeric resource enforcement, performance, deployment, other
providers and checkpoint promotion remain deferred. Review must not promote CP02 based only on
this directory.

## Wave B configuration candidate

`wave-b-config-v1.schema.json` defines the provider-neutral DynamoDB, Cassandra and SharePoint
configuration boundary. It requires TLS and an opaque credential UUID and rejects common raw-secret
fields. It is `DRAFT`; the adapters remain `BETA`/VIEW-only until live conformance is retained.
