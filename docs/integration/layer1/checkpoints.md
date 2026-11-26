# Layer 1 integration checkpoints

> **Historical record of formal status, as of the dates written below** (noted 2026-11-26). A `DRAFT`,
> `BLOCKED` or `PENDING` entry means that formal evidence was not produced, not that the code is missing.
> Current behaviour: [system-overview](../../architecture/system-overview.md). Links to `evidence/`
> folders refer to files removed on 2026-11-24 (read them from git history, commit `aaefcdba`).

Status: **L1-M01 MODULE-LOCAL LOGIC VERIFIED**. Checkpoints verify integration; they do not own
production code and are not Spec-Kit modules.

- L1-CP00: **PASS / GO FOR IMPLEMENTATION (2026-10-11)** — reviewed contract graph fixes M03 read-reference
  lifecycle ownership, M02 reader capability, M01 revoke authority through durable intent,
  Layer 1 Problem Details ownership, canonical organization/principal/roles access context,
  exact-version M03 publish facts, and Disable `202/PENDING`. Machine verification passed for 13
  schemas and 11 registry entries; evidence is in `evidence/l1-cp00-source-registry.md`.
- L1-CP01: **PASS FOR BUSINESS LOGIC / ENVIRONMENT PROOF PENDING (2026-10-11)** — create, replay,
  publish, version, disable, correlated revoke outcome and archive passed through deterministic
  public ports. Real PostgreSQL migration and transaction-race proof remains deferred under the
  current environment scope; see `evidence/l1-cp01-source-registry.md`.
- L1-CP02: **DRAFT / BUSINESS_LOGIC_ONLY VERIFIED (2026-10-12)** — strict contracts, immutable
  catalog, exact pinning, pure six-source policy, cursor/reader invariants, and deterministic journey
  passed. Provider integration, environment, security hardening, performance, migrations, global
  bootstrap, deployment, and production activation remain pending; this is not checkpoint PASS.
- `L1-CP03-v1 — Legacy PostgreSQL`: **SUPERSEDED / HISTORICAL / NOT PASS FOR CURRENT SCOPE**.
  Its PostgreSQL evidence remains regression/reference evidence only.
- `L1-CP03-v2 — Thesis-Core Operational E2E`: **NOT PASS / PENDING_EXTERNAL (2026-10-24)**.
  MongoDB and feature-gated Google Drive now have automated UI-to-handoff paths; repository branch
  coverage is 85.10% and the deterministic quality gates pass. Owner-controlled live Atlas and
  Drive journeys plus live restart/outage/backup recovery evidence are still missing. DynamoDB,
  Cassandra, S3-compatible and SharePoint remain BETA/view-only and the nine extended connectors
  remain catalog/read-only. See `evidence/l1-final-release-gate-2026-10-24.md`.

The global composition exposes capability-gated management reads, durable runs, candidates,
publication and handoff. Production Google Drive activation stays fail-closed pending the external
evidence and separate approval. This is a release candidate, not CP03-v2 completion.

The 2026-10-24 closure rerun is `READY_FOR_FINAL_COMMIT` against base
`9e6baf4ab6ab6e110485ee3bc9abd56a30ebb4b2`. Automated backend/frontend/security gates pass, but
Docker services, owner credentials, supported-Node release sign-off and CP-L1-A through CP-L1-F
live evidence are unavailable in the current environment. This does not change the checkpoint
decision.

