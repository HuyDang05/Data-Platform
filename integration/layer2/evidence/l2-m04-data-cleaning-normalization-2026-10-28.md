# L2-M04 Data Cleaning & Normalization evidence — 2026-10-28

## Scope and identity

- Base commit: `e4a7e20606c414839cbacd862648b6fcf5b15ef4`.
- Evidence tree: dirty implementation worktree (not committed); `git status --short` is the authoritative inventory. No commit or published-contract claim is made by this file.
- Environment: Windows, Python 3.12.11, uv 0.12.7.
- Pinned provenance: `idna==3.20`, `phonenumbers==9.0.41`, `tzdata==2026.5`.
- Contract maturity: DRAFT / local deterministic verification.

Fixtures bind immutable M02 raw-envelope and M03 sealed-document references, source/asset identity,
policy checksums, document/parser lineage where applicable, and checksum-addressed content. They do
not contain live Atlas, Drive, PostgreSQL, broker or production content-store evidence.

## Reproducible results

| Quickstart command group | Result |
| --- | --- |
| contract/cleaning_normalization | 5 passed |
| unit/cleaning_normalization | 13 passed |
| integration/cleaning_normalization | 7 passed |
| security + performance/cleaning_normalization | 3 passed |
| e2e/checkpoints filtered by `m04 or cp_l2_02` | 5 passed, 9 deselected |
| architecture boundaries + Layer 2 foundation | 21 passed |

Full repository gate: **732 passed, 3 skipped, 2 warnings**, coverage **85.34%** (required 85%).
The three skips pre-existed in provider-dependent Layer 2 integration coverage and are not counted
as M04 acceptance. Ruff passed on changed surfaces; mypy passed on 70 M04/owner-resolver files.

## What local evidence proves

- strict policies, closed null/value states, record/artifact, lineage, observation, checkpoint and terminal reader contracts;
- deterministic checksums, same-input/same-policy dedupe, and append-only policy replay;
- pinned text/identifier/temporal/numeric/currency/unit normalization;
- citation, document element, reading order and table/cell identity preservation;
- source-scoped annotate-only duplicate candidates, with no cross-source entity merge;
- complete-only visibility, checkpoint recovery and redelivery reuse;
- tenant isolation and exclusion of raw/document bodies from status, audit and metadata;
- no LLM, business-meaning assignment or Layer 3 write; global activation remains off.

## Remaining live blockers

This advances CP-L2-02 to **IN PROGRESS — LOCAL M04 VERIFIED**, not PASS. Live Atlas/Drive owner
reads, PostgreSQL persistence/migration, real transport, production content storage, operational
load/deadline evidence and independent downstream M06 trace verification remain required. Local
in-memory repositories and checksum content stores are checkpoint adapters, not production claims.
