# Layer 2 integration checkpoints

> **Historical record of formal status, as of the dates written below** (noted 2026-11-26). A `DRAFT`,
> `BLOCKED` or `PENDING` entry means that formal evidence was not produced, not that the code is missing.
> Current behaviour: [system-overview](../../architecture/system-overview.md). Links to `evidence/`
> folders refer to files removed on 2026-11-24 (read them from git history, commit `aaefcdba`).

Checkpoints are integration gates, not modules or feature specifications.

## CP-L2-00 — Contract bridge

Status: **PASS — LOCAL CONTRACT/FIXTURE SCOPE (2026-10-26)**.

Evidence in `evidence/cp-l2-00-contract-bridge-2026-10-26.md` proves one canonical publication
event, a shared producer/consumer fixture, executable MongoDB and Drive reader boundaries,
fail-closed binding/state checks, contract drift verification and management UI regression.

This PASS authorizes creation of the Layer 2 foundation/specification wave against the v1 bridge.
It does not authorize live runtime wiring, mark L2-M01 implemented, promote Layer 1 CP03-v2, or
claim production readiness. Live Atlas/Drive evidence remains pending.

## Checkpoint matrix

| Gate | Scope | Current status | Evidence | Does not claim |
| --- | --- | --- | --- | --- |
| CP-L2-00 | L1→L2 contract bridge | PASS — LOCAL CONTRACT/FIXTURE | `evidence/cp-l2-00-contract-bridge-2026-10-26.md` | live provider acceptance or M01 |
| CP-L2-FND | Layer 2 package/contracts/architecture/migration/fixtures/local sink | PASS — LOCAL FOUNDATION | `evidence/layer2-foundation-2026-10-26.md` | any M01–M08 business behavior or production Layer 3 |
| CP-L2-01 | M01 plus M02/M03 intake paths | IN PROGRESS — LOCAL M01+M02+M03 VERIFIED; LIVE ATLAS/DRIVE/POSTGRES/TRANSPORT AND PRODUCTION CONTENT STORE PENDING | M01/M02 evidence plus `evidence/cp-l2-01-m01-m03-checkpoint-2026-10-27.md` and `evidence/cp-l2-01-m03-document-extraction-2026-10-27.md` | live providers, production persistence/broker/content store or downstream readiness |
| CP-L2-02 | M04 normalized outputs | IN PROGRESS — LOCAL M04 VERIFIED; LIVE/PRODUCTION GATES PENDING | M03 boundary evidence plus `evidence/l2-m04-data-cleaning-normalization-2026-10-28.md` | published contracts, live providers, production persistence/transport/content or downstream acceptance |
| CP-L2-03 | M05/M06/M07 enriched outputs | IN PROGRESS — LOCAL M05+M06+M07 INTERMEDIATE VERIFIED; REAL/LIVE/PRODUCTION GATES PENDING | M05/M06 evidence plus `evidence/l2-m07-chunking-embedding-2026-11-06.md` | real-model acceptance, final review/publication, live providers or production readiness |
| CP-L2-04 | M08 quality/review acceptance | IN PROGRESS — LOCAL CANDIDATE VERIFIED; REAL POSTGRES/LIVE TRANSPORT/LAYER3/LOAD GATES PENDING | `evidence/l2-m08-quality-review-publication-2026-11-06.md` | production or Layer 3 readiness |

The 2026-10-27 M03 evidence adds local deterministic PDF/DOCX/TXT extraction, crash recovery,
reference-only status and sealed-reader compatibility. It intentionally does not promote CP-L2-01:
the live and production blockers in the matrix remain open. It also does not promote CP-L2-02;
that gate requires separate M04 owner implementation and correctness evidence.

The 2026-10-28 M04 evidence adds local deterministic normalization, typed M02/M03 resolution,
citation-preserving document output, checkpoint/recovery, security and bounded-work verification.
CP-L2-02 remains in progress because local fixtures and checkpoint adapters do not satisfy the live
provider, production PostgreSQL/transport/content-store and independent downstream gates.

The 2026-10-29 M05 evidence adds deterministic candidate generation, conflict/threshold decisions,
stable entity snapshots, explicit reviewed transitions, exact replay, isolation and synthetic-gold
evaluation. CP-L2-03 remains in progress because M06/M07, approved gold calibration, live providers
and production persistence/transport/index adapters remain outstanding. CP-L2-04 remains not started.

The 2026-11-06 M06 checkpoint run records CP-M06-C/D/A/I/S/T local verification. CP-L2-03 is not
promoted because M07, approved calibration, real provider evaluation and live production adapters
remain pending. CP-L2-04 remains not started because M08 final publication is outside M06 ownership.

The 2026-11-06 M07 run adds local contract, deterministic chunk/citation, cache/vector integrity,
security, recovery, bounded-work and fake-provider evidence. CP-L2-03 remains IN PROGRESS because
the pinned real-model smoke is blocked by configuration and live PostgreSQL/object storage/broker
were not exercised. CP-L2-04 remains NOT STARTED: M08 owns required-group acceptance and final
publication, and the M07 fake/intermediate path cannot promote that gate.

The 2026-11-06 M08 run records CP-M08-C/D/A/S as local PASS and CP-M08-I/T as local PARTIAL.
Strict contracts, deterministic quality/review/publication policies, tenant-isolated management V2,
production-like decrypted-plaintext receipt verification and the CP-L2-04 candidate journey pass in
the focused suite (56 tests). CP-L2-04 moves to IN PROGRESS, not PASS: real PostgreSQL concurrency,
live broker/object storage, full repository coverage/load/chaos and a real Layer 3 consumer remain
open. No local/fake result is promoted to production-like or Layer 3 evidence.

## P7 reconciliation - 2026-11-08

P7 reran the repository from the current working tree on HEAD `8c19bc6`. Architecture, contract,
migration lineage, Ruff, mypy, dependency-lock validation, frontend gates and 30 security tests
passed. The focused recovery/publication suite passed 22 tests with one guarded PostgreSQL test
skipped. The whole repository completed 1011 tests with 6 skips, but the mandatory coverage gate
failed at 78.46% against 85%.

CP-L2-03 and CP-L2-04 therefore remain **IN PROGRESS**. P7 could not execute isolated Compose fault
injection because the Docker daemon was unavailable; the Compose topology also lacks a frontend and
S3-compatible object-store service. Real M06/M07 profiles, concrete M06-M08 worker readiness, a
browser surface, live sources/models, PostgreSQL/broker recovery, 100-concurrent SLO, 1-to-4 worker
scaling, chaos, and a real Layer 3 consumer remain unverified. See
`evidence/system-completion/P7.md` and `P7-operations-runbook.md`.

## Status reconciliation - 2026-11-13

The current source contains executable M01-M08 modules. The management capability API now reports
implementation, runtime configuration, worker readiness, local verification and production
evidence independently. M06-M08 are `IMPLEMENTED`; the default process remains `NOT_CONFIGURED`
for their explicit profiles/bindings, and no production completion is claimed. The P7 evidence
above remains an immutable record of that run; current human-readable status is indexed in
`docs/module-status.md`.

## Status reconciliation - 2026-11-20

The development composition now runs M01-M08 end to end under `thesis-m01-m08-v1` (M05 cohort gate
and M06/M07/M08 manual gates). Real runs on the thesis dataset (Supabase PostgreSQL, Redis Cloud,
local encrypted object store, live MongoDB Atlas and Google Drive reads):

* MongoDB (10 collections, 57 360 records): M02 → M04 → M05 → M06 (21 150 deterministic results) →
  M08 PASS, manifest v1 `COMPLETE` (21 170 references).
* Google Drive (120 PDFs): M03 → M04 → M05 → M06 (Gemini `SINGLE_AGENT`, 332 results for review) →
  M07 (391 chunks, lexical + dense) → M08 `REVIEW_REQUIRED`, manifest v1 `PARTIAL` (1 390
  references, 332 `REVIEW_PENDING` omissions).

These are development-profile runs, not owner-supplied production acceptance. CP-L2-01 … CP-L2-04
stay **IN PROGRESS**: the production-like profile for M06-M08, S3 object storage, load/chaos gates,
the 85 % coverage gate (79 % on 2026-11-20) and a real Layer 3 consumer remain open. The thesis M08
workflow publishes an M08 manifest and does not call the V3 publication port. Current design:
`docs/architecture/system-overview.md`.
