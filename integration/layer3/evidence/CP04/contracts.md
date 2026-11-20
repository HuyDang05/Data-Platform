# CP04 — CP01 M07 V2 producer/consumer compatibility

Date 2026-11-20 · base `6f13afd6` · uncommitted working tree · local only.

## M07 `ChunkEmbeddingMaterializationReaderV2` (DRAFT 2.0, additive; V1 unchanged)

Producer: `src/data_platform/layer2/chunking_embedding/application/queries/read_materialization.py`
behind `AuthorizedMaterializationReaderV2` (`ChunkingEmbeddingRuntime.materialization_reader()`).
Consumer: `src/data_platform/layer3/vector_index/infrastructure/adapters/m07_materialization.py`.

| Check | Result |
| --- | --- |
| Six operations over a real in-memory M07 run (chunks, lexical set, 1024-D dense set) | PASS |
| Post-mask text opens with SHA-256 = `text_checksum`; no e-mail/phone PII in opened text | PASS |
| Chunk-set root `L2-M07-CHUNK-SET-ROOT-1` re-derived (incl. `excluded:` identities) | PASS |
| Dense root `L2-M07-DENSE-ROOT-1` and lexical root `L2-M07-LEXICAL-ROOT-1` re-derived | PASS |
| Public root functions equal private M07 algorithms (collection roots, profile fingerprint) | PASS |
| Wrong tenant / version / checksum, foreign cursor, wrong payload ref, profile mismatch | fail closed (PASS) |
| One-bit dense corruption, corrupted chunk checksum | `ROOT-MISMATCH` (PASS) |
| V1 exports, `VectorPayloadHandleV1`, protected `DocumentChunkV1.text` unchanged | PASS |
| Schema ↔ DTO field parity for the six V2 messages | PASS (`scripts/verify_contracts.py`) |

Command: `uv run pytest --no-cov tests/layer2/contract/chunking_embedding` → 16 passed (includes
the pre-existing M07 contract tests).

## M02 V1 contracts (DRAFT 1.0)

`uv run python scripts/verify_contracts.py --json` → `passed`, 70 schemas.
`uv run pytest --no-cov tests/layer3/contract/vector_index` → 18 passed (schema/DTO parity, examples,
unknown field/major rejection, replay/conflict, search modes/selectors/filters, visibility CAS).

## M08 route status

M02 never reads M08. `PublishedManifestReaderV2` (read-by-ID, consumer L3-M04) exists; there is no
M08 list-head/published-since contract and no L3-M04 router, so exact routes are produced only by
tests. **CP01 for M02: DRAFT (local producer/consumer PASS; external owner acceptance outstanding).**
