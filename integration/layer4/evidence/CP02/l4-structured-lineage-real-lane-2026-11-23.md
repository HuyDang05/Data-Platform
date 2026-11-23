# CP02 real structured + lineage lane (service level)

**Recorded**: 2026-11-23 (Asia/Saigon). **Base HEAD**: `2466398c`; worktree uncommitted, so this
is not an immutable candidate SHA. **Targets**: live Supabase `layer3_curated` / `layer3_catalog`
(read-only), the two published heads (file scope `run-lineage:01a1e29f…`, Mongo scope
`run-lineage:01a1e2a0…`). No write, migration or mutation was performed.

## What ran

| Lane | Path | Result |
|---|---|---|
| M08 PRE | owner policy file `config/layer4/access-policy.json` → `PreAuthorize` | ALLOW_WITH_MASKING; denied purpose and ungranted scope DENY |
| M06 authority | L3-M04 `resolve_serving_head` → `L3M04SnapshotAuthority` | both scopes SUCCEEDED with projection versions (file `{L3-M01:1, L3-M02:1}`, Mongo `{L3-M01:1}`); REVALIDATE STILL_ELIGIBLE |
| M03 | L3-M01 public read with the M06 tuple | facts, document elements (with text), entity, relations, members OK; stale projection / wrong checksum → SNAPSHOT_MISMATCH; no grant → ACCESS_DENIED |
| M06 lineage | L3-M04 lineage read anchored on the artifact | chains PARTIAL: only gap `SOURCE_REFERENCE_PARTIAL` (Layer 1 provider UNRESOLVED) |
| M01 journey | `ExecuteKnowledgeQuery` with `layer4.wiring` (M08→M06→M02→M03→M06→M07→M08 POST→revalidate→audit) | customer `ent_d96ceaaa…`: PARTIAL, `customer.order_count = 2` + entity record, 6.8 s (2 scopes) / 3.5 s (Mongo); unknown entity NO_MATCH; denials concealed |

Scripts (scratchpad, not committed): `l4_step1_real_lane.py`, `l4_step2_real_lane.py`,
`l4_step3_real_lane.py`.

## Not covered (keeps CP02 open)

- REST journey through `/api/knowledge/v1/query` (requires the API restart after migration
  `l3m01_0002` and the L4-M01 enable flag + cursor key file).
- `LIST_RECORDS` by source reference took ~29 s without expression indexes (migration
  `l3m01_0002` written, not applied).
- Audit and quota are process-local development adapters.
