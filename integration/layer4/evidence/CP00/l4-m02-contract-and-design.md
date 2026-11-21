# L4-M02 CP00 contract and design record

Recorded 2026-11-21 (Asia/Saigon) against repository HEAD
`d6b22672ce6507909dcd849433b5f59c9a441020`; the implementation worktree is uncommitted, so this is
not an immutable release candidate.

- Contract DTO/schema parity and examples: PASS (`8 passed`).
- Reviewed V1 caps: 4 scopes, 16 steps, 4 dependencies/step, concurrency 4, top-k 20, page 100,
  graph 3 hops/100 nodes, lineage 100 items/12 edges/fan-out 20.
- Stable terminal/warning reason codes are owned by `L4-M02-*`; diagnostics contain codes only.
- Architecture: stateless pure planner, public-contract adapters, no DB/repository/HTTP/worker.
- Compatibility: strict unknown-field rejection; semantic changes require V2.

Status: **local contract/design PASS; CP00 external acceptance BLOCKED**. Blockers are accepted M08
context, L3-M02 profile metadata, M03/M04 CURRENT graph token mapping, heterogeneous pushdown, and
the absent `DocumentMention -> Order` relation.
