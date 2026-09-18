# F002 Acceptance Report

**Executed**: 2026-09-18  
**Feature**: F002 — Discover PDF/File Collection  
**Source revision**: `b13ae2d75d04ac1a8cf2e999bf917b10c22d7518`

## Result

PASS for the Phase 10 acceptance gate.

- Reviewed contracts: 12 F002 operations, 36 schemas, 118 local references, one valid
  operation-task example inherited from the authoritative F001 v1.0 contract.
- Compatibility: queue schema v1.0 unchanged; F001 `/api/v1` and F002 `/api/v2` surfaces are
  version-isolated.
- Full non-E2E suite: 375 passed, 16 environment-specific tests skipped, 3 E2E tests deselected,
  87.91% branch-aware coverage (minimum 85%).
- F002 acceptance demo: 2/2 E2E tests passed for register → access → discover → query →
  lifecycle.
- Static gates: frozen lock, Ruff lint/format, mypy (228 files), architecture checks, and
  contract verification passed.

## Expected versus actual

- Fixture v1 expected 13 synthetic objects; actual 13 verified.
- Fixture v1 manifest SHA-256 expected and actual:
  `70bc1f43fcf9d724acff164f80d596a344a1d59c27423fc75cb5fe52de292ac4`.
- Fixture v2 expected 13 synthetic objects; actual 13 verified.
- Fixture v2 manifest SHA-256 expected and actual:
  `c13514adea492ede04b4dc388d9800671bd3b2f3ae905c354358b09d5c7cece1`.
- Expected F002 queue compatibility: unchanged v1.0; actual: unchanged.
- Expected no content extraction: actual demo and fixture reports both returned
  `content_extraction=false`.
- Expected acceptance stages: register, access, discover, query, lifecycle; actual: all stages
  completed.

## Evidence

- `artifacts/f002/junit-verify-f002-e2e.xml`
- `artifacts/junit-f002-full.xml`
- F002 demo run ID: `2fe08a09-7f50-467b-8e2b-2e778633785f`

## Environment note

The local Docker API was unavailable. The successful full-suite command therefore honored the
repository's explicit skip policy for 15 Docker-gated integration tests; one additional
POSIX-only permission test was skipped on Windows. All F002 integration tests selected by the
standard suite ran and passed. No credentials, signed URLs, PDF bytes, or extracted content are
included in this report.
