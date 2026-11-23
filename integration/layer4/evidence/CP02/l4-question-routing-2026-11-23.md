# Step 6: free-text questions, identity lookup, one-intent routing

**Recorded**: 2026-11-23 (Asia/Saigon). **Base HEAD**: `a28bc476`; worktree uncommitted (steps 5
and 6), so this is not an immutable candidate SHA. **Targets**: live Supabase `layer3_curated` /
`layer3_catalog` (read-only), L2-M05 durable store (read-only), Neo4j AuraDB (read-only).
The first run performed no write. Afterwards, with user approval, curated revision `l3m01_0003`
(the database was already at `l3m01_0002`) and the lookup backfill were applied to Supabase.

## What was built

- **L3-M01 lookup index** (owner of the business identifiers):
  - `domain/lookup_keys.py`: one normalization for writer and reader — NAME accent-folded
    (exact or prefix), CODE upper-case, EMAIL/PHONE SHA-256 (never stored in clear).
  - `m01_record_lookup_keys` (record keys by M04 output checksum) and `m01_member_output_refs`
    (member → entity type + M04 output checksum), revision `l3m01_0003`.
  - Writers fill both tables on every page (bulk and single-page paths, insert-or-ignore). Member
    refs travel as `CuratedWriteRequestV1.member_output_refs`, beside the items, so the item root
    of entity pages already committed does not change.
  - Public `LOOKUP_ENTITY` query: returns `CANONICAL_ENTITY` items visible in the bound manifest;
    a key only names the entity types whose identifying fields it came from (a buyer name on an
    order record names the CUSTOMER, never the ORDER).
  - `scripts/backfill_l3m01_lookup_keys.py` (dry run by default) for rows written before
    `l3m01_0003`; member checksums are read back from the sealed L2-M05 batches.
- **L4 wiring**:
  - `understanding.py`: rule-based Vietnamese reading (accent-folded cues) → one intent
    (ENTITY / RELATIONSHIP / PROVENANCE / TEXT) and at most one identity (`ent_…`, code, e-mail,
    phone, cue-introduced or quoted name). Explicit modes win (GRAPH, LINEAGE, LEXICAL/DENSE/HYBRID).
  - `identity.py`: resolves the identity with L3-M01 under the request's own CURRENT bindings and
    server-derived store roles; one → planned anchor (scopes narrowed to where it was found),
    none → `NO_MATCH` (`L4_IDENTITY_NOT_FOUND`), several → `NEEDS_DISAMBIGUATION`
    (`L4_IDENTITY_AMBIGUOUS`, candidates not listed). E-mail/phone lookups need PII access.
  - `structured_query` accepts a business code as well as `ent_…`.
  - M01: `RetrievalPlan.needs_disambiguation`; an empty plan is composed as NO_MATCH /
    NEEDS_DISAMBIGUATION without calling any retriever.

## Real data checks (read-only)

- Backfill dry run: 71 679 record keys derived from L3-M01, 27 848 member refs read from L2-M05.
- Join check: 12 400 of 12 514 distinct member output checksums match a curated record checksum.
  Customer `ent_d96ceaaa…` resolves from `QH-CUST-003399` / name `lan vu`.
- Synthetic names repeat a lot (1 364 names name one entity, 413 name two, … "Thành Đặng" names
  10): name questions will often be `NEEDS_DISAMBIGUATION`; codes are unique.

| Question (support_agent, Mongo scope unless noted) | Outcome | Latency |
|---|---|---|
| "Khách hàng ent_d96ceaaa… có thông tin gì?" | ENTITY → `PARTIAL`, `customer.order_count = 2` | 8.2 s |
| "Các đơn hàng của khách ent_d96ceaaa…" | RELATIONSHIP → `ANSWERED`, 2 `PLACED` paths + fact | 6.2 s |
| "đơn hàng nào bị trả" in GRAPH mode | `L4_INVALID_REQUEST` (no identity) | 0.6 s |
| "chính sách đổi trả hàng…" (both scopes) | TEXT → `L4_DEADLINE_EXCEEDED`: this script did not warm bge-m3 (30 s cold load); the API warms it at start (CP03) | 31.7 s |
| "Khách QH-CUST-003399 là ai" | lookup tables absent (`l3m01_0003` not applied) → now a safe `L4_DEPENDENCY_UNAVAILABLE` (first run surfaced a raw driver error; fixed) | — |

## After `l3m01_0003` + backfill (user-approved writes)

`alembic -c alembic-layer3-curated.ini upgrade head`: `l3m01_0002 -> l3m01_0003`.
`scripts/backfill_l3m01_lookup_keys.py --apply`: 71 679 keys and 12 886 member refs stored
(27 848 refs read; the same member appears in several M05 batches), 331.5 s.

| Question (Mongo scope unless noted) | Outcome | Latency |
|---|---|---|
| "Khách QH-CUST-003399 là ai" (both scopes, support_agent) | code → `ent_d96ceaaa…` → `PARTIAL`, `customer.order_count = 2` (scopes narrowed to where it was found) | 7.5 s |
| "khách QH-CUST-003399 đã đặt những đơn nào" | RELATIONSHIP → `ANSWERED`, 2 `PLACED` paths | 7.7 s |
| `structured_query` CUSTOMER `QH-CUST-003399` | `PARTIAL` | 3.9 s |
| "đơn QH-ORD-0006657 thế nào" | ORDER resolved → `INSUFFICIENT_EVIDENCE` (entity without facts/lineage) | 5.3 s |
| name "Lan Vũ" / "Thành Đặng" | `NEEDS_DISAMBIGUATION` (`L4_IDENTITY_AMBIGUOUS`; 2 and 10 customers) | 1.4–1.5 s |
| "Khách hàng Nguyễn Văn Zed" | `NO_MATCH` (`L4_IDENTITY_NOT_FOUND`) | 1.6 s |
| e-mail, support_agent (no PII) | `L4_ACCESS_DENIED` | 0.6 s |
| e-mail `kh001139@…`, data_steward | `ent_015bbbc9…` → `PARTIAL` | 5.9 s |
| phone `+84 9000 1138` / `0900 011 38`, data_steward | same customer → `PARTIAL` | 2.8–3.0 s |

## Still open

- REST journey; text questions measured in the API process (dense warm-up).
- One intent per question: compound questions (entity + text in one answer) are not planned.
- A name alone (no cue word, no quotes) is not recognized as a name.
