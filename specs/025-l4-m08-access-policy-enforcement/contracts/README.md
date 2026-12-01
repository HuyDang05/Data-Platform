# L4-M08 DRAFT Contract Set

These JSON Schemas are design artifacts for review at CP00. They do not declare runtime readiness.
All schemas use JSON Schema 2020-12, reject unknown fields, use canonical lowercase
`sha256:<64-hex>` checksums and carry explicit `schema_version: "1.0"`.

| Schema | Purpose |
|---|---|
| `policy-decision-v1.schema.json` | immutable policy snapshot identity and PRE decision |
| `authorized-query-context-v1.schema.json` | server-issued authority passed through lossless adapters |
| `enforcement-v1.schema.json` | producer capability proof, hit decision and POST result |
| `revalidation-audit-v1.schema.json` | final release/retry/deny and safe audit projection |

## Compatibility

- Missing/unknown fields, enum states and malformed identifiers fail validation.
- Consumers may accept only the exact major version they implement.
- Additive diagnostics still require DTO/schema parity tests. Changes to decision, filter, action,
  final-status or retry semantics require V2.
- Current owner-specific checksum spellings are normalized only inside adapters; M08 contracts expose
  the canonical form.
- An M08 adapter must reject any mandatory obligation it cannot represent in a consumer contract.

## Security notes

Schemas intentionally exclude executable predicates, protected payloads, raw queries, credentials,
endpoints and free-text errors. Schema validation is necessary but not sufficient: fingerprint,
checksum, provenance, deadline and authority checks remain domain behavior.
