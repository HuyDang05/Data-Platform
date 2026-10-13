# L1-M02 Business Contract Candidates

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

## Phase limitation

The schemas cover business shape and compatibility. Provider transport, secrets, TLS/egress, retry execution, telemetry, numeric resource enforcement, performance, deployment, and environment evidence are deferred. Review must not promote these candidates or CP02 based only on this directory.
