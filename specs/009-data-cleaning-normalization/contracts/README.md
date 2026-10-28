# L2-M04 Contract Design

These Phase 1 contracts define the planned public boundary; they do not activate or implement M04.

- `normalization-contracts-v1.schema.json` defines immutable policies, closed field states, typed
  values, evidence references, normalized outputs, lineage, observations, checkpoints, and reads.
- `upstream-normalization-input-v1.schema.json` defines the additive M02/M03 owner-resolver
  handshake needed to turn M01's generic artifact reference into an existing typed batch reference.
- `examples/normalization-boundary-v1.json` is a deterministic, body-safe producer/consumer fixture.

All schemas use JSON Schema Draft 2020-12, reject unknown properties, and encode decimals as strings.
Production DTOs remain Python public contracts under the owning module; these schemas are their
design-time compatibility oracle.

