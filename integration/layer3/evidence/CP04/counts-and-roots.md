# CP04 — counts and roots (local synthetic candidate)

Date 2026-11-20 · base `6f13afd6` · uncommitted working tree · SQLite twin + in-memory M07.
Fixture: `tests/layer3/vector_index_support.py::synthetic_documents(391)` — 391 synthetic one-line
documents (no tenant payload/PII), run through the real M07 step and `BuildEmbeddingSets` with the
`Dense1024` TEST_FAKE encoder. **Not the locked real 391-chunk corpus.**

| Quantity | Expected | Actual |
| --- | --- | --- |
| Chunk sets (M08 `CHUNK_SETS` entries) | 391 | 391 artifacts VERIFIED |
| Chunk versions | 391 | 391 |
| Dense vectors (1024-D) | 391 | 391 |
| Lexical vectors | 391 | 391 |
| Lexical term rows | Σ nnz | 22 423 (max nnz/row 62) |
| Vocabulary terms (zero-based ids) | 1 381 | 1 381 |
| Embedding profiles | 2 | 2 |
| Page receipts | 391 + 18 lexical + 4 dense | 413 |
| Artifacts | 393 | 393 VERIFIED, 0 FAILED |
| Memberships after activation | 3 × 391 | 1 173 CURRENT |
| Omitted entries indexed | 0 | 0 (omitted chunk sets are not routed; a corpus set that references them fails `REFERENCE-GAP`) |
| Replay duplicates | 0 | 0 (full re-run: every page `UNCHANGED`) |

Owner roots re-derived by M02 from stored ordered row checksums:

* dense collection root `4b6f6c1cd85870832654b4eb2c5721c2dc770715cb92d02d5553642e3e50543e` — equal
* lexical collection root `ab28592384192d5c633f4aa4117bf52243398ea045c2eb9cc357ccaccb600ba0` — equal
* lexical profile root `eff0f1f1e95f13d2ab00d8b9e81ebd1527244327981997d2c02900cd8519a977`,
  dense profile root `9495e58394fe04523536028d00bc51ee13b77b1e959c8d030504a5e59ee81533`

Each artifact's M02 root is `L3-M02-VECTOR-ROOT-1` over its ordered page roots; owner checksums are
stored unchanged beside it. Timings (local, non-evidence): M07 build 18.9 s, M02 materialization 11.7 s.

Tests: `tests/layer3/e2e/checkpoints/test_cp04_vector_index.py` (5 passed).
