# L4-M03 DRAFT V1 contracts

These design contracts are not runtime publication or checkpoint PASS.

| Contract | Producer | Consumers | Purpose |
| --- | --- | --- | --- |
| `data-platform.l4.m03.structured-execution.v1` | M01/M02/M08 orchestration | M03 | One authorized step, directive, binding, capability and budget |
| `data-platform.l4.m03.structured-result.v1` | M03 | M01/M06/M07/M08 | Terminal status, structured hits and safe counters |

`StructuredQueryDirectiveV1` is owned by M02 and embedded here only as the dependency shape M03
requires. Before implementation, M02 must publish/version it and retain CURRENT
`projection_version`. The result schema keeps a tagged Layer 4 payload rather than exposing L3
internal types.

V1 rejects unknown fields. Directive/filter/snapshot/status/state/hit/cursor semantic changes
require V2. Optional safe diagnostics may be additive with producer/consumer tests.

The initial profile forbids cursors and permits a call only when every mandatory capability proof
is SUPPORTED at PRE_LIMIT_PAGE. Examples show exact-entity success and a zero-call filter blocker.
