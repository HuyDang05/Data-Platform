# L4-M07 CP04 graph evidence

**Status**: local candidate PASS; real graph/Neo4j lane BLOCKED.

Local tests preserve relation ID/version/checksum and source→target direction. A relation without
public edge evidence emits `L4-M07-EDGE-EVIDENCE-MISSING`, receives only `CONTEXT_ONLY`, and cannot
borrow node evidence or derive priority.

The candidate does not prove a real Neo4j target, published L3-M03 edge evidence, or an accepted
M05/M06 handoff. D-03, D-04, D-05, and D-08 keep CP04 BLOCKED.
