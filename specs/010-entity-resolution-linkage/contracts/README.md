# L2-M05 Contract Design

These strict Draft 2020-12 schemas are planning artifacts, not published/runtime contracts.

- `entity-resolution-contracts-v1.schema.json`: M05 policy, member, candidate, feature/conflict,
  decision, review requirement, entity snapshot/transition, evaluation, checkpoint and reader.
- `upstream-entity-resolution-input-v1.schema.json`: additive M04 owner-resolver handshake.
- `review-outcome-input-v1.schema.json`: compatibility oracle for a future M08-owned outcome; it
  does not publish or implement M08 behavior.
- `examples/entity-resolution-boundary-v1.json`: deterministic body-free examples.

Scores and thresholds are integer basis points. Unknown fields and closed-union values fail closed.
