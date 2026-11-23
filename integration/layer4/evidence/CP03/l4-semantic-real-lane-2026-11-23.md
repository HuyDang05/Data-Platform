# CP03 real lexical / dense / hybrid lane (service level)

**Recorded**: 2026-11-23 (Asia/Saigon). **Base HEAD**: `2466398c`; worktree uncommitted, so this
is not an immutable candidate SHA. **Targets**: live Supabase `layer3_vector` (read-only), L2-M07
owned store (read-only), the published file scope `run-lineage:01a1e29f…` (projection v1:
391 chunks, lexical profile `652c4c20…` with 3 693 terms, dense profile `925db0e7…` bge-m3).
No write, migration or mutation was performed.

## Path

M01 → M08 PRE → M06 head (store projection `L3-M02`) → L3-M02 serving-profile catalog →
M02 (`RELEVANT_TEXT`, `DISCOVERY_ONLY`) → L2-M07 query preparation (pinned analyzer/vocabulary or
bge-m3) → L4-M04 → L3-M02 exact search → M04 RRF (HYBRID) → M07 → M08 POST → revalidate → audit.

## Results (`support_agent`, purpose `COMPLAINT_HANDLING`, top_k 5)

| Question | Outcome | Latency |
|---|---|---|
| LEXICAL "đổi cỡ sản phẩm", file + Mongo scopes | 5 chunks; warning `L4_TEXT_INDEX_UNAVAILABLE_FOR_SCOPE` (Mongo has no vector projection) | 3.9 s |
| LEXICAL accent-free "doi co san pham" | 5 chunks (same top documents) | 2.3 s |
| DENSE "khách muốn trả hàng vì giao chậm" | 5 chunks | 2.6 s (warm) |
| HYBRID "hoàn tiền" | 5 fused chunks, each with lexical + dense ranks, RRF k=60 | 3.1 s |
| AUTO "chính sách đổi trả" | lexical + dense fused | 3.0 s |
| LEXICAL "zzqx wkpl" | `NO_MATCH`, warning `L4_M04_LEXICAL_NO_INDEXED_TERMS`, no store call | 1.8 s |
| Mongo scope only | `L4_STORE_UNAVAILABLE` (no text index serves the scopes) | 0.6 s |
| role `guest` / purpose `MARKETING` | `L4_ACCESS_DENIED` | <1 s |

First run (pointer-only): text answers were `INSUFFICIENT_EVIDENCE` because similarity proves
relevance only (L4-M07 claim matrix).

## Hydrated rerun (same day, after `data-platform.l3.m02.chunk-content.v1`)

L3-M02 publishes masked source spans of the hit's exact citation map; L4-M04 hydrates the final
candidates; L4-M07 quotes them as `DOCUMENT_STATEMENT`. Every text question above returned
`PARTIAL` with 5 hydrated quotations (verbatim `SOURCE` spans only, never the generated
"[Ngữ cảnh đã kiểm chứng]" header) and 15–92 `SPAN` citations, in 2.8–4.9 s. Lineage is
`PARTIAL` with `SOURCE_PAGE_LOCATOR_UNAVAILABLE`: the original page/line is not published, so the
answer is labelled narrower rather than `ANSWERED`. Unknown words, Mongo-only scope and denials
are unchanged.

Dense encoder: cold load 30.6 s, warm encode 0.2 s; the API composition now warms it in a
background thread so the first question does not exceed the 30 s M01 deadline.

Scripts (scratchpad, not committed): `l4_step4_feasibility.py`, `l4_step4_real_lane.py`.

## Not covered (keeps CP03 open)

- REST journey through `/api/knowledge/v1/query` (API restart after migration `l3m01_0002`).
- Page/line locators in the original PDF (would lift quotations from PARTIAL to ANSWERED).
- HNSW path (parity gate not passed; EXACT used), PINNED selectors.
