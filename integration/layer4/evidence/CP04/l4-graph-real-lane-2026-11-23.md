# CP04 real graph lane (service level)

**Recorded**: 2026-11-23 (Asia/Saigon). **Base HEAD**: `a28bc476`; worktree uncommitted, so this
is not an immutable candidate SHA. **Targets**: Neo4j AuraDB (L3-M03, read-only) and live Supabase
(read-only) for the Mongo scope `run-lineage:01a1e2a0…` and the file scope `run-lineage:01a1e29f…`.
The first run performed no write. The edge-evidence rerun below followed graph migration
`l3m03_0004_relation_evidence_refs`, applied to AuraDB with user approval (the only write).

## Changes that made the lane executable

- L4-M05 sends `current_token = manifest_checksum` (what L3-M03 binds CURRENT reads to), not the
  opaque M04 head token; `graph_projection_version` is informational (L3-M03 has no projection
  version in its read contract). M02 `current_graph_token_compatible` is enabled with the graph.
- Wiring: `TYPED_RELATIONSHIP` = STRUCTURED (anchor exists in the curated snapshot) → GRAPH
  `NEIGHBORS` of that anchor, 5 s graph timeout (first AuraDB read > 1 s), `edge_evidence = MISSING`.
- L4-M07: one GRAPH_RELATION claim per stored edge (`subject = relation_id`; two `PLACED` edges of
  one customer collided on one assertion id before); producer warnings are relayed as
  `L4-M07-UPSTREAM-…` instead of breaking composition.

## Results

| Question (GRAPH, customer `ent_d96ceaaa…`) | Outcome | Latency |
|---|---|---|
| Mongo scope, `data_steward` | 2 `PLACED` edges → 2 orders (matches `customer.order_count = 2`); `INSUFFICIENT_EVIDENCE` with `EDGE_EVIDENCE_MISSING` | 6.0 s |
| both scopes, `support_agent` | `L4_DEADLINE_EXCEEDED` in the STRUCTURED step (unindexed `LIST_FACTS`; migration `l3m01_0002` not applied) | 9.1 s |
| unknown customer | `NO_MATCH`, graph not called | 5.6 s |
| denied purpose / unmapped role / ungranted scope | `L4_ACCESS_DENIED` | <1 s |

Direct L3-M03 neighbor read: 0.26–0.37 s warm.

## Edge evidence (same day, option A approved by the user)

L3-M03 now persists the relation `EvidencePointerV1.reference_ids` it always received (the sealed
L2-M05 relation record) on `GraphRelationVersion` / `GraphDeferredRelation`, and publishes them as
`GraphEdgeV1.evidence_reference_ids` (additive, default empty). Graph migration `l3m03_0004`
backfilled rows written earlier with exactly that value (`[relation_id]`, only where absent):
8 934 / 8 934 relation versions and 1 236 / 1 236 deferred relations. L4-M05 maps the ids and the
wiring capability reports `edge_evidence = PUBLIC_POINTERS`; an edge without a pointer still
stays a gap.

| Rerun (customer `ent_d96ceaaa…`) | Outcome | Latency |
|---|---|---|
| both scopes, `support_agent` | `ANSWERED`: 2 `PLACED` PATH results (lineage COMPLETE, no gap) + `customer.order_count = 2` + entity | 7.8 s |
| Mongo scope, `data_steward` | `ANSWERED`, same 4 results | 4.4 s |
| unknown customer | `NO_MATCH` | 5.1 s |
| denied purpose / unmapped role / ungranted scope | `L4_ACCESS_DENIED` | <1 s |

The both-scopes question finished inside the deadline this time; the unindexed `LIST_FACTS` step
remains the latency risk until `l3m01_0002` is applied.

## Open (keeps CP04 open)

- Structured-step latency until the `l3m01_0002` indexes exist.
- REST journey.
