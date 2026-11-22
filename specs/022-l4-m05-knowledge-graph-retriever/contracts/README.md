# L4-M05 DRAFT V1 contracts

These design contracts are not runtime publication or checkpoint PASS.

| Contract | Producer | Consumers | Purpose |
| --- | --- | --- | --- |
| `data-platform.l4.m05.graph-execution.v1` | M01/M02/M08 orchestration | M05 | Authorized tagged graph step, exact binding, proofs and budget |
| `data-platform.l4.m05.graph-result.v1` | M05 | M01/M06/M07/M08 | Terminal status, graph candidates and safe counters |

`GraphQueryDirectiveV1` is M02-owned and embedded only as the required dependency shape. M02 must
publish/version it before implementation. Binding/capability fields represent accepted producer
evidence; they do not invent L3 response fields.

V1 rejects unknown fields. Query/binding/filter/topology/evidence/status/cursor semantic changes
require V2. Initial V1 forbids cursors unless a signed full-context capability is accepted.
