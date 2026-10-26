# L1-M03 Contract Registry

Most entries remain draft. The 2026-10-26 L1→L2 bridge subset is a local implementation baseline,
not evidence that L1-CP03 passed.

| File | Contract / owner | Consumers |
| --- | --- | --- |
| `validation-result-v1.schema.json` | `ValidationResultV1` + ordered step results / M03 | M01 projection, L5 |
| `discovery-result-v1.schema.json` | `DiscoveryResultV1` / M03 | M01 projection, L5 |
| `technical-discovery-page-v1.schema.json` | converged L1-C05 / M03 consumer | M02 producer, M03 |
| `observed-health-v1.schema.json` | `ObservedHealthV1` / M03 | M01 projection, L5 |
| `source-manifest-v1.schema.json` | `SourceManifestV1` / M03 | Layer 2, L5 |
| `connector-read-reference-v1.schema.json` | lifecycle / M03; capability semantics / M02 | Layer 2, M01/L5 safe projections |
| `m03-publication-fact-v1.schema.json` | publication fact / M03 | M01 publication participant |
| `reference-revoke-outcome-v2.schema.json` | revoke outcome / M03 | M01, L5 |
| `event-envelope-v1.schema.json` | six M03 event types / M03 | Layer 2, L5, audit consumers |
| `asset-read-boundary-v1.schema.json` | MongoDB/Drive content-read boundary / M02 | Layer 2 contract consumers |
| `problem-details-v2.schema.json` | Layer 1 error successor / Layer 1 API owner | API clients, L5 |
| `openapi-management-v1.yaml` | management and Layer 2 control surface / operation owner | L5 and Layer 2 services |

## Compatibility decisions

1. Every candidate rejects unknown root fields and uses an exact schema version literal.
2. L1-C05 is still DRAFT, so its v1 shape converges before baseline. The M02 copy must be replaced by or tested against this owner copy before implementation.
3. `ReferenceRevokeOutcomeV2` is a new major because organization/config/count/reference/version facts become required. Existing v1 stays readable during migration.
4. `ProblemDetailsV2` is a new major because the v1 M01-only error enum cannot represent M03. V2 uses a reviewed Layer 1 catalog version plus a bounded code string.
5. Required-field, enum/state meaning, identifier, or lifecycle changes require a new major. Additive optional fields may remain compatible only after consumer fixtures pass.
6. Examples and negative fixtures are mandatory implementation tasks before maturity can move beyond DRAFT.

## Contract review record

Machine review covers all ten Draft 2020-12 schemas, the six event variants, strict Pydantic
models, local OpenAPI references, version literals, unknown-field rejection, and the canonical
examples in `examples/`. Producer/consumer fixtures confirm that M02 re-exports the M03-owned
L1-C05 page and that M01/Layer 2 boundaries remain serialized versioned objects.

The review does **not** approve publication. M01, M02, and Layer 2 owner acceptance, the
v1-to-v2 rollout window, operational limits, and L1-CP03 are unresolved. Every entry therefore
remains DRAFT even when machine verification passes.

Example inventory: validation and discovery results, technical discovery page, observed health,
inline source manifest, active connector reference, publication fact, revoke outcome v2,
Problem Details v2, and all six event payload/type pairs.

The manifest-published event embeds the existing canonical manifest/reference contracts plus
reviewed asset descriptors. It never embeds MongoDB records or Drive bytes.

## Publication participant boundary

`M03PublicationFactV1` is the serialized fact. The M01-owned application participant validates and applies only M01 state within the composition-supplied transaction. M03 owns orchestration and M03 writes. Neither schema permits repository/ORM/session values.

## Prohibited content

No contract may carry credential material, secret URI, provider session/native object, stack trace, full DSN, authorization/cookie header, business row/document/file content, REST business response, MCP result, or mutable artefact locator.
