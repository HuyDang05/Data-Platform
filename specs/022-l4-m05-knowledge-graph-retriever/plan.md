# Implementation Plan: L4-M05 - Knowledge Graph Retriever

**Branch**: `022-l4-m05-knowledge-graph-retriever` | **Date**: 2026-11-22 |
**Spec**: [spec.md](spec.md) | **Primary checkpoints**: L4-CP00, L4-CP04, L4-CP05, L4-CP06

## Summary

Create one stateless, framework-free `layer4.graph_retriever` module that executes exactly one
authorized, bounded GRAPH step through L3-M03's public `GraphReadPortV1`. It validates a complete
server-owned plan/policy/snapshot/capability context, maps a tagged NEIGHBORS or PATH directive,
performs at most one public read per attempt, atomically validates the whole topology, preserves
stored direction while deriving traversal orientation, and emits pointer-honest graph candidates.

Delivery is capability-gated. M02 currently drops graph family, target, type allowlists and
direction from the executable step; L3-M04 does not populate the graph projection proof; graph
CURRENT uses manifest checksum rather than opaque head token; most M08 obligations cannot be
pushed before traversal; edge evidence and secure cursor semantics are incomplete; L3-CP05 lacks
real Neo4j evidence. Local contract/domain work may produce local-candidate evidence after CP00,
but real L4-CP04 remains BLOCKED. No private graph access, post-traversal authorization, fabricated
evidence, inferred inverse edge or silent selector/query fallback is permitted.

## Constitution check

- [x] **One owner**: M05 owns graph execution validation, topology admission and candidate mapping;
  M02 plans, M08 authorizes, L3-M03 stores/queries, M04 resolves authority, M06/M07 compose evidence.
- [x] **Contract first**: execution/result schemas and producer dependency decisions precede code.
- [x] **Framework-free domain**: standard-library values/protocols; DTOs stay at boundaries.
- [x] **Public boundaries**: only accepted M02/M08/L3-M03 contracts; no Neo4j, repository, Cypher,
  ORM, L2 or metadata-store internals.
- [x] **Data ownership**: M05 owns no database, migration, cache or durable business state.
- [x] **Safe operation**: exact tenant/policy/snapshot checks, pre-traversal authorization, bounded
  call/retry/deadline and minimized diagnostics fail closed.
- [x] **Evidence before claims**: fake lanes are local candidate only; CP04/05/06 require accepted
  producers and real evidence on one immutable SHA.

### Post-design re-evaluation

PASS with no constitutional exception. DRAFT schemas, framework-free domain and zero-call gates may
start after CP00 review. Executable graph retrieval remains BLOCKED until the decisions in
[contracts/producer-dependencies.md](contracts/producer-dependencies.md) are accepted.

## Technical context

**Runtime/dependencies**: Python 3.12.11; Pydantic 2.13.5; pytest 9.1.1; jsonschema 4.25.1;
ruff 0.16.6; mypy 2.3.1. No new runtime dependency.

**Storage/migration namespace**: N/A. M05 is request-scoped, stateless and cache-disabled.

**External systems**: M02 tagged graph directive/step; M08 server-owned context/filter proofs;
M01 exact binding; L3-M04 authority; L3-M03 public V1 graph read; M06 evidence; M07 candidates.

**Performance budgets**: one graph call per attempt; depth `1..3`, limit `1..100`, port timeout
`10..5000 ms`, retries `0..2`, all inside the original step deadline. Real graph depth<=3 p95
target <=500 ms is measured in the L3 lane; L4 records cold/warm breakdown without assuming pass.

**Compatibility strategy**: strict `data-platform.l4.m05.*.v1` schema `1.0`; unknown fields/major
versions rejected. Query, binding, policy proof, topology, evidence, status or cursor semantic
changes require V2. Additive safe diagnostics require consumer tests.

## Key technical decisions

1. Validate context -> prove capabilities -> map once -> call once -> atomically validate -> emit.
2. Require M02-owned `GraphQueryDirectiveV1`; never infer lost semantics from text/step output.
3. Receive a full M01/M04-resolved binding; M05 does not call head authority or choose latest.
4. CURRENT maps to manifest-checksum token only with accepted projection/binding attestation.
5. PINNED requires exact identity plus M08 history permission/reason before the graph call.
6. Every mandatory obligation needs `SUPPORTED_PRE_TRAVERSAL`; otherwise zero calls.
7. Initial profile disables cursors and rejects PATH cursor until a signed full binding exists.
8. A narrow M05 application port isolates domain/application from L3 DTOs.
9. Validate envelope and all nodes/edges/paths atomically; one conflict rejects the execution.
10. Preserve stored source/target; derive FORWARD/REVERSE from ordered path nodes.
11. Candidate identity uses binding plus ordered nodes and relation ID/version/checksum.
12. Missing edge pointer is `EDGE_POINTER_MISSING`, never fabricated.
13. Only READY-empty is NO_MATCH; all other statuses remain failures/gaps.
14. REQUIRED/OPTIONAL comes from the plan; local fakes cannot promote checkpoints.

## Concrete structure

```text
src/data_platform/layer4/graph_retriever/
├── __init__.py
├── README.md
├── composition.py
├── domain/{errors.py,values.py,bindings.py,capabilities.py,topology.py,candidates.py,execution.py}
├── application/{ports.py,retrieve_graph.py}
├── public/v1/{common.py,retrieval.py,__init__.py}
└── adapters/{m02_plan.py,m08_context.py,l3_graph.py}

tests/layer4/{unit,contract,security,architecture,integration,performance}/graph_retriever/
specs/022-l4-m05-knowledge-graph-retriever/
integration/layer4/evidence/{CP00,CP04,CP05,CP06}/
```

## Design artifacts

- [research.md](research.md): decisions, blockers and rejected alternatives.
- [data-model.md](data-model.md): immutable values, topology and execution states.
- [contracts/](contracts/): DRAFT schemas, examples and producer decisions.
- [quickstart.md](quickstart.md): reproducible design, local and real-gate validation.
- [traceability.md](traceability.md): FR -> design -> test -> checkpoint.

## Delivery sequence

1. Review CP00 producer decisions; publish no runtime capability while proofs are open.
2. Have M02 version/publish tagged graph directive and full binding handoff.
3. Register DRAFT M05 schemas/examples and runtime parity tests.
4. Implement framework-free bindings, filter proofs, typed topology and terminal states.
5. Implement M02/M08 adapters with zero-call gaps and PINNED history checks.
6. Implement L3 public adapter, status normalization and one bounded use case.
7. Implement atomic topology validation, orientation, identity/dedupe and honest candidates.
8. Add disabled-by-default composition and architecture/security/contract tests; keep CP04 BLOCKED.
9. After producer acceptance, run real L3-M03/L3-M04/Neo4j isolation/recovery/latency.
10. Prove M05-to-M06/M07 handoff at CP05 and full CP06 on one immutable SHA.

## Risks and rollback

- **Lost M02 semantics**: require tagged directive; zero-call until accepted, never infer.
- **Authorization leak**: require pre-traversal proof; no broad-read/post-filter fallback.
- **Snapshot drift**: full binding plus producer attestation; no latest/current fallback.
- **Topology corruption**: atomic membership/endpoint/adjacency/cycle/checksum validation.
- **Direction inversion**: reverse-path tests preserve stored direction and separate orientation.
- **Evidence overclaim**: explicit completeness; no citation/source fabrication.
- **Cursor replay**: cursor off until signed full-context contract; invalid cursor never reset.
- **Outage/deadline**: bounded retry only for declared transient failures.
- **Diagnostics**: safe codes/checksums/counts only; canary security tests.
- **Rollback**: disable M05 capability; no persistence or migration rollback.
