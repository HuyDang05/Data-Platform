# Data Model: L4-M05 Knowledge Graph Retriever

M05 owns immutable request-time values, validated graph candidates and terminal results only. It
owns no persistence, migration or cache. Public V1 DTOs map to framework-free domain values.

## Relationship overview

```text
GraphExecutionRequestV1
├── GraphStepRefV1 + AuthorizedGraphContextV1
├── CurrentGraphBindingV1 | PinnedGraphBindingV1
├── GraphQueryDirectiveV1 (NEIGHBORS | PATH)
├── GraphFilterProofV1 [1..N] + GraphCapabilityProofV1
└── GraphExecutionBudgetV1
          |
          v
Capability decision -- gap/mismatch/deadline --> zero-call terminal result
          |
          v supported
GraphPortRequest -> GraphPortOutcome -> atomic topology validation
          |
          v
GraphEvidenceCandidateV1 [0..100] -> GraphRetrievalResultV1
```

## GraphExecutionRequestV1

| Group | Rule |
| --- | --- |
| contract/schema | `data-platform.l4.m05.graph-execution.v1` / `1.0` |
| plan/step | exactly one GRAPH step; necessity/failure coherent |
| authorization | server-owned principal/org/roles/purpose/policy/scopes/obligations |
| binding | exact CURRENT proof or exact authorized PINNED identity/reason |
| directive | tagged NEIGHBORS/PATH with exact anchors, allowlists and direction |
| proofs | unique proof for every mandatory pre-traversal dimension |
| capability | producer version/checksum, selector/query, binding/evidence/cursor states |
| budget | depth 1..3, limit 1..100, timeout 10..5000, deadline, retry 0..2 |

NEIGHBORS forbids a target; PATH requires one. Initial V1 rejects cursor unless capability declares
a signed full-context profile; PATH cursor remains unsupported.

## Snapshot bindings

| Mode | Required fields | Rule |
| --- | --- | --- |
| CURRENT | org/scope, manifest ID/version/checksum, receipt ID/checksum, head token, L3-M03 projection version, attestation ref | graph selector uses manifest checksum only after accepted proof |
| PINNED_MANIFEST | org/scope, exact manifest identity/checksum, history reason and permission ref | no CURRENT fallback |

The binding never changes during execution. Result carries the accepted binding; response
attestation remains explicit producer evidence.

## GraphQueryDirectiveV1

- NEIGHBORS or PATH; exact anchor and target only for PATH;
- unique nonempty entity/relation allowlists and OUTGOING/INCOMING/BOTH;
- no raw text, Cypher, name lookup or executable expression.

## Filter and capability proofs

Dimensions: ORGANIZATION, SCOPE, ENTITY_TYPE, RELATION_TYPE, DIRECTION, ASSET, SOURCE, DOCUMENT,
DOCUMENT_TYPE, CLASSIFICATION, FIELD, ROW_POLICY, PURPOSE. States:
`SUPPORTED_PRE_TRAVERSAL`, `UNSUPPORTED`, `UNPROVEN`, `NOT_READY`. Every mandatory dimension has
one proof and all must be supported. Capability records selector/query support, producer checksum,
binding attestation, edge-evidence state and cursor profile.

## Candidate values

`GraphNodeCandidateV1` preserves stable ID/type, snapshot checksum, artifact ID/checksum, optional
producer artifact version, membership and evidence IDs. Missing version stays incomplete.

`GraphEdgeCandidateV1` preserves relation ID/type/version/checksum, original typed source/target,
membership and public evidence IDs. Traversal orientation is separate.

`GraphEvidenceCandidateV1` contains one edge/two nodes for NEIGHBORS or 1..3 edges/2..4 nodes for
PATH. Identity is binding plus ordered node identities and ordered relation ID/version/checksum.
Topology is adjacent, cycle-free, allowlisted and orphan-free. Evidence completeness is COMPLETE,
NODE_POINTERS_ONLY, EDGE_POINTER_MISSING or LINEAGE_PENDING. It carries no fact confidence,
inverse relation or business decision.

## GraphRetrievalResultV1

| Field | Rule |
| --- | --- |
| status | closed set; only READY-empty becomes NO_MATCH |
| references | request/plan/step/policy/binding/producer checksums |
| candidates | only for SUCCEEDED; max 100 |
| outcome | one branch outcome with attempts/calls/producer status |
| cursor | absent unless full-context capability accepted |
| warning/error | safe and consistent with status/necessity |
| metrics | optional safe latency; never authorization evidence |

## Execution state machine

```text
RECEIVED -> VALIDATING_CONTEXT -> CHECKING_CAPABILITIES
             | invalid/gap/deadline -> TERMINAL (zero calls)
             v supported
MAPPING -> READING -> VALIDATING_RESPONSE -> NORMALIZING_TOPOLOGY
                                      -> SUCCEEDED | NO_MATCH

Other terminals: DENIED | NOT_READY | FAILED | UNSUPPORTED_RELATION_PATH
POLICY_FILTER_UNSUPPORTED | VISIBILITY_MISMATCH | TENANT_MISMATCH
INTEGRITY_MISMATCH | EVIDENCE_GAP | CURSOR_INVALID
DEADLINE_EXCEEDED | BUDGET_EXHAUSTED | CANCELLED
```

Retry never changes policy, binding, directive or budget. M08 POST/final status stay external.

## Determinism and minimization

- Canonicalize set-like values; preserve validated producer path order.
- Exclude timestamps/latency from deterministic equality.
- Never serialize raw query, denied IDs, graph properties, Cypher, internal IDs or source content.
- Fingerprints contain safe contract/policy/binding/directive checksums, never secrets.
