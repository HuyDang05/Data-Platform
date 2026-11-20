# L3-M01 Contract Design

These schemas define the machine-verifiable V1 boundary for Curated Data Store implementation.
They remain **DRAFT** after local registry and producer/consumer tests pass; external CP01/CP02
acceptance and CP03 promotion are still required before any contract may be described as published.

| Schema | Owner → consumer | Purpose |
| --- | --- | --- |
| `curated-write-v1.schema.json` | L3-M01 → Layer 3 materialization composition | Bounded exact page write and deterministic result |
| `curated-read-v1.schema.json` | L3-M01 → Layer 4/approved L3 readers | Authorized current or pinned historical query |
| `curated-visibility-v1.schema.json` | L3-M04 → L3-M01 | Activate/revoke M01-local current projection after authoritative receipt/head transition |

## Compatibility

- Additive optional fields may remain V1 only when canonical checksum semantics and authorization do
  not change.
- New required fields, altered identity/root semantics, relaxed tenant/reference checks or changed
  visibility meaning require V2 and a migration/dual-consumer decision.
- Unknown major/schema versions fail closed.
- `additionalProperties` is false at public envelopes and DTOs. Extension maps are explicitly named.
- Contracts carry references and processed values only; source files/raw Mongo bodies/secrets are forbidden.
- Adding `L3-M01` to existing consumer enums and adding optional projection fields is additive. Changing
  existing defaults or making those projection fields required is breaking and requires a new major.

## Upstream dependencies

The schemas do not replace owner contracts. Composition must prove exact bindings to:

- M04 normalization V2 pages and field/value/evidence contracts;
- M05 resolution V2 pages, snapshots, members and relations;
- M06 semantic V1 accepted-only pages/artifacts/payloads;
- M08 published manifest V2 as routed and registered by L3-M04;
- L3-M04 reference-validation and completed-receipt/head authority.

Required Layer 2 consumer additions are owned and versioned in their producer modules. L3-M01 must not
copy their DTOs into its private boundary or bypass them with database access.

## Root semantics

The write schema records the owner page checksum plus an M01 materialized-item root. Implementation
must publish one canonicalization profile ID and test vectors before the contract is promoted. A root
computed with an unknown profile is rejected. The only V1 profile is
`L3-M01-CURATED-ROOT-1`: canonical UTF-8 JSON, sorted object keys, preserved array order, no insignificant
whitespace, SHA-256 lowercase hexadecimal. The page root binds organization, manifest/version,
artifact/version, page key, ordered item identities/versions/checksums and the owner page checksum.

## Blocking checkpoints

- **CP01**: M04 normalized value/state, classification, evidence, locator and source-asset contracts must
  be accepted by their producer owner.
- **CP02**: M05 entity/member/relation and M06 accepted semantic artifact contracts, plus M08 published
  manifest reads, must be accepted by their producer owners.

Local compatibility tests prove candidate interoperability only. They do not waive either blocker or
authorize M01 to read Layer 2 tables directly.
