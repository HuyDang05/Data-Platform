# L4-M06 CP05 compound evidence

**Status**: BLOCKED - local domain candidates only.
**Baseline SHA**: `97f1409830dd8419acde56b6631a02ec7e8a22a2`

The local completeness rule proves that `NODE_EVIDENCE` cannot satisfy mandatory `RELATION_EVIDENCE`, and that required gaps instruct M07 `DO_NOT_SUPPORT_ASSERTION`. This is not real structured/vector/graph producer evidence.

Candidate command: `.venv\Scripts\python.exe -m pytest tests/layer4/integration/metadata_lineage_retriever/test_cp02_cp05_local_candidates.py -q --no-cov`.

Local verification on 2026-11-22: 73 focused M06 tests and all 344 Layer 4 tests passed; real compound producer evidence remains absent.

Unlock requires real structured, vector, and graph producer fixtures on one immutable SHA, exact node and edge checksums, missing-link cases, M07 decisions, and environment/command/result records.
