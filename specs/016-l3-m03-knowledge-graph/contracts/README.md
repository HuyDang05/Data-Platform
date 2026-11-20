# L3-M03 DRAFT contract set

These JSON Schema Draft 2020-12 files define planning targets, not implemented or promoted
contracts.

| File | Contract | Producer → consumer |
| --- | --- | --- |
| `graph-materialization-task-v1.schema.json` | exact M04 route/task | L3-M04 → M03 worker |
| `graph-write-v1.schema.json` | bounded graph page/result | M03 composition → M03 store |
| `graph-visibility-v1.schema.json` | completed-receipt visibility CAS | L3-M04 → M03 |
| `graph-read-v1.schema.json` | bounded neighbors/path | Layer 4 → M03 |
| `semantic-mapping-v1.schema.json` | conditional M06 mapping descriptor | approved contract owner → M03 |

All envelopes reject undeclared fields and unknown majors. Exact examples and Pydantic
schema-parity fixtures must be added before implementation is accepted.

Compatibility:

- optional additive metadata may remain V1 only when identity, canonical roots,
  authorization and visibility semantics are unchanged;
- required fields or changed identity/root/authorization/visibility semantics require V2;
- M05 V2 and M06 V1 consumer allowlist expansion must preserve existing consumers;
- none of these schemas becomes ACTIVE until producer/consumer tests and CP05 contract
  evidence pass.

The M03 root profile is `L3-M03-GRAPH-ROOT-1`.

In `graph-write-v1`, `relation_version` is bound to the owning M05 sealed batch version
because M05 V2 relation refs do not yet expose a separate per-relation version.
