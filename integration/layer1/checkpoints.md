# Layer 1 integration checkpoints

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
- L1-CP03: **DRAFT / NOT_IMPLEMENTED** — L1-M03 validation/discovery and immutable manifest handoff.

L1-M01 is implemented against the reviewed CP00 contract baseline and remains disconnected from
the global composition root. Production activation stays gated on real PostgreSQL migration and
concurrency evidence plus separate approval.

