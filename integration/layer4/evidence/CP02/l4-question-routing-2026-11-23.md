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

## REST journey (2026-11-24)

`python -m data_platform.bootstrap api` with `.env` only (Layer 2/3/4 runtimes on, roles `support_agent`,
organization `thesis-org`); bearer = local dev token. Curated store at `l3m01_0004`. Timed after the
dense warm-up finished (~60 s after start).

| Request | Result | Time |
|---|---|---|
| `GET /capabilities` | 200 | 70 ms |
| customer code, both scopes | 200 `PARTIAL`, 36 facts, email/phone masked | 6.3 s |
| customer relationship | 200 `ANSWERED`, facts + 2 `PATH` | 4.9 s |
| ticket code | 200 `PARTIAL`, 26 facts, email/phone masked | 5.4 s |
| text question, file scope | 200 `PARTIAL`, 5 chunks, 85 citations | 3.9 s |
| repeated name / unknown code | 200 `NEEDS_DISAMBIGUATION` / `NO_MATCH` | 1.4 s |
| e-mail without PII role / other organization | 403 `L4_ACCESS_DENIED` | 0.6 s / 15 ms |
| no token / bad token / invalid body | 401 / 401 / 422 | < 10 ms |

Found and fixed through REST: the record `statement` repeated a masked e-mail/phone in clear text
(the `value` was masked) and `masked_fields` was always empty. `wiring/policy.py` now masks the
statement beside any masked value and reports the masked pointers; no raw e-mail/phone remains in any
response. Right after start, requests run ~1.5x slower while bge-m3 loads (the first relationship
question once hit the 5 s graph step timeout) and the first text question took 27 s.

## Still open

- Start-up: wait for the dense warm-up before serving users (UI readiness in Layer 5).
- One intent per question: compound questions (entity + text in one answer) are not planned.
- A name alone (no cue word, no quotes) is not recognized as a name.
