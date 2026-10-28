# L2-M05 local implementation evidence

Captured on 2026-10-29 (Asia/Saigon) against base commit
`c2f425defeb0518b4b41321c8fa71732ea116b3d`; the working tree contains the M05 implementation and
its previously prepared specification artifacts. This file name follows the dated task artifact.

## Scope and immutable inputs

- Contract/spec root: `specs/010-entity-resolution-linkage`.
- Input owner: M04 `NormalizationBatchReferenceV1`; the additive resolver verifies organization,
  artifact kind/version and exact terminal root.
- Policy/gold roots in tests are deterministic local fixtures. They are not production assignments
  or an approved business gold dataset.
- The future M08 reviewed-outcome schema remains a non-published compatibility oracle.

## Commands and results

- `python -m mypy ...entity_resolution ...resolve_normalization_batch_reference.py ...reader.py`:
  success, 87 source files.
- `python -m ruff check ...`: success.
- Targeted M05 contract/unit/integration/security/performance/e2e suite: 30 passed.
- `python -m pytest --no-cov --basetemp=.tmp/pytest-m05-full -q`:
  762 passed, 3 skipped; the skips predate M05 and are not counted as M05 acceptance.
- `python -m pytest --basetemp=.tmp/pytest-m05-cov -q`:
  762 passed, 3 skipped, total branch coverage 85.51%, required threshold 85%.

## Deterministic evaluation fixture

The local gold adapter verifies disjoint calibration/held-out cluster identifiers and exact integer
counts. The exercised fixture produced TP=1, FP=0, TN=1, FN=0 in its positive-path test; additional
unit vectors cover TP/FP/TN/FN = 1/1/1/1, precision=5000 bp and recall=5000 bp. These synthetic
figures prove reproducibility only. They do not promote the baseline 0.90/0.70 thresholds.

## Safety and ownership evidence

Tests cover tenant-keyed indexes, organization-scoped persistence, body-free SQL/outbox projection,
checksum-addressed staging, bounded candidates, fatal-conflict precedence, exact review binding,
membership conservation, acyclic supersession, crash resume and global-runtime non-activation.
M05 contains no LLM decision path. Auto-link is closed by default and review consumption requires a
published exact-version M08 capability.

## Residual gates

Live PostgreSQL, real broker transport, production content/index adapters, approved provider data,
segment-calibrated gold datasets, M08 publication and M06/M07 downstream acceptance remain open.
Therefore CP-L2-03 advances only to **IN PROGRESS — LOCAL M05 VERIFIED**. CP-L2-04 remains not
started and no production-readiness claim is made.
