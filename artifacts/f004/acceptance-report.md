# F004 Acceptance Report

**Executed**: 2026-09-19  
**Feature**: F004 — Retrieve Documentation Context (L1-M06)  
**Source revision**: `36eb7dfcd98318ff3c3f9e0dda7c2c3634fcfaac` (working tree includes Phase 9 polish)

## Result

PASS for Phase 9 polish and F004 P1 completion (US1–US4, US6 plus US5 versioning).

- Reviewed contracts: 5 F004 `/api/v4` operations, 16 schemas, 44 local references, one
  `Layer1OperationTaskV2` example; queue v1.0 unchanged; `/api/v1`–`/api/v3` remain
  version-isolated.
- Full non-E2E suite: 551 passed, 16 skipped, 14 E2E deselected, 85.61% branch-aware
  coverage (minimum 85%).
- F004 E2E: 4/4 passed (index A/B/C, retrieve gold queries, citations/no-result/ACL,
  rerun/version/fail-reindex).
- Independent index and retrieve demos both passed from verified gold fixtures.
- Eval gold P1: Hit@3 (`ma_nv`) = 1.0; Precision@8 labeled mean (queries 2 and 4) = 1.0;
  query 5 `NO_RESULT`; query 6 `ACCESS_FILTERED`; retrieval method `LEXICAL_ONLY`;
  classification fields 0; `target_asset_version` present.
- Static gates: Ruff format/check, mypy (336 files), architecture checks, and contract
  verification passed.
- Migration head: `f004_0004`.

## Expected versus actual

- Fixture set `p1` checksums in `infra/fixtures/docs/gold-queries.json` match on disk.
- Index demo (F004A) expected INDEXED snapshots for A/B/C plus versioning/fail-reindex
  last-known-good; actual: `f004-index-e2e` 2 passed.
- Retrieve demo (F004B) expected gold queries 1–2, 4–6, citations, lexical-only warning;
  actual: `f004-retrieve-e2e` 2 passed.
- Hit@3 exact identifier expected 1.0; actual 1.0.
- Precision@8 labeled mean expected ≥ 0.75; actual 1.0.
- No-result expected empty evidence + `CONTEXT_NOT_FOUND` / `NO_RESULT`; actual
  `query_5_status=NO_RESULT`.
- Restricted corpus expected access filtering without leaking chunks; actual
  `query_6_status=ACCESS_FILTERED`.
- Semantic classification proposals expected 0; actual `classification_proposals=0` and
  eval `classification_fields=0`.
- Embedding disabled expected `LEXICAL_ONLY` + `SEMANTIC_INDEX_UNAVAILABLE`; actual
  `lexical_only=true`.

## Success-criteria trace

| Criterion | Evidence |
| --- | --- |
| SC-001 same checksum + policy → 0 duplicate versions | `tests/e2e/test_f004_index_versioning.py`, index demo |
| SC-002 gold citations resolve; no fake pages | retrieve E2E + `tests/unit/layer1/test_f004_citation.py` |
| SC-003 exact-id Hit@3 | eval Hit@3 = 1.0; gold query 1 |
| SC-004 Precision@8 labeled ≥ 0.75 | eval labeled mean = 1.0 |
| SC-005 no unauthorized / superseded default hits | gold query 6 ACCESS_FILTERED; tenant tests |
| SC-006 failed reindex keeps last-known-good | versioning E2E |
| SC-007 no-result empty evidence | gold query 5 NO_RESULT |
| SC-008 target asset version + policy versions | eval `target_asset_version_present` |
| SC-009 demo index A + retrieve `ma_nv` | `f004-demo --flow index` then `--flow retrieve` |
| SC-010 0 classification proposals | demo and eval reports |
| SC-011 interactive retrieve (not a P1 infra SLO) | in-process retrieve demos complete in < 2s |

## Evidence

- `artifacts/f004/eval-p1.json` (local; gitignored except this report)
- `artifacts/f004/junit-verify-f004-index-e2e.xml`
- `artifacts/f004/junit-verify-f004-retrieve-e2e.xml`
- Index demo verification run ID: `cc54b0bb-565f-4d09-97ec-1b1927e962f1`
- Retrieve demo verification run ID: `04be6e37-10e0-4c0e-b93e-f7c21421acf8`

## Environment note

The local Docker API was not required for gold-fixture demos; they reuse in-process F004
E2E and catalog helpers. Sixteen quality-suite tests remain skipped under the repository
skip policy (Docker-gated F000/F002 integration plus one POSIX-only permission test on
Windows). No document bytes, secrets, or raw chunk dumps are included in this report.
OCR, OpenAPI document indexing, and live embeddings remain out of P1.
