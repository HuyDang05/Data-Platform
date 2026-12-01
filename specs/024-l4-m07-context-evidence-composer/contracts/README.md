# L4-M07 contract design

These Draft 2020-12 schemas define the provisional M07 boundary:

- `compose-request-v1.schema.json`: M01-assembled input from M02/M08/M03-M06.
- `composed-context-v1.schema.json`: redaction-addressable provisional output for M08 POST/M01.

Both contracts are DRAFT. Registration or schema validation does not enable runtime capability or
change a checkpoint. Unknown fields and major versions are rejected. Canonical identity,
support/citation semantics, content status, execution disposition, redaction address, score meaning
or locator meaning changes require V2. Optional safe diagnostics may remain V1 only with affected
producer/consumer tests.

The request envelope records producer contract versions/checksums and carries their public result as
an opaque boundary payload. Executable consumer tests must validate each payload against the exact
registered M03-M06 schema before invoking M07. M07 domain objects never import producer internals.

Examples:

- `compose-request-hybrid-v1.json`: M04 HYBRID handoff with single-owner fusion proof.
- `exact-order-answered-v1.json`: accepted fact with exact support.
- `missing-edge-insufficient-v1.json`: graph relation remains insufficient when edge evidence is absent.

See `producer-dependencies.md` for gates that must close before capability enablement.
