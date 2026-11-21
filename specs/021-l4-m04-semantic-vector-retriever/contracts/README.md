# L4-M04 DRAFT V1 contracts

These design contracts are not runtime publication or checkpoint PASS.

| Contract | Producer | Consumers | Purpose |
| --- | --- | --- | --- |
| `data-platform.l4.m04.semantic-execution.v1` | M01/M02/M08 orchestration | M04 | One authorized lexical, dense or hybrid execution with exact capability/binding/budget |
| `data-platform.l4.m04.semantic-result.v1` | M04 | M01/M07/M08 | Terminal status, pointer-only candidates, branch outcomes and one-fusion proof |

The execution request carries transient query text because approved preparation authorities require
it, but prepared lexical terms or dense vectors are never client authority and are never returned.
The result intentionally has no text, snippet, page, line, byte or code-point offset fields.

V1 rejects unknown fields. Identity, authorization, snapshot, score namespace, fusion formula/owner,
status or hydration semantic changes require V2. Optional safe diagnostic fields require explicit
consumer tests. HYBRID must contain one LEXICAL and one DENSE branch; M04 calls L3 separately and
marks fusion `L4_M04_RRF_V1`, `k=60`, `applied_once=true`.

Examples:

- `examples/lexical-execution-v1.json`: valid logical lexical request.
- `examples/hybrid-success-v1.json`: pointer-only fused result with both score namespaces.
- `examples/policy-filter-unsupported-v1.json`: zero-search fail-closed result.

See [producer-dependencies.md](producer-dependencies.md) for dependencies that must be accepted
before real execution can be enabled.
