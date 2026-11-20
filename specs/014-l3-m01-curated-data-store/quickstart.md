# Quickstart Validation Guide: L3-M01 — Curated Data Store

This guide is the reproducible validation/run sequence for the future implementation. It does not
claim that L3-M01 or L3-CP03 currently exists or passes.

## 1. Prerequisites

- Checkout the exact implementation commit and record `git status --short`.
- Python/uv versions match `pyproject.toml` (`Python 3.12.11`, `uv 0.12.7`).
- CP00–CP02 evidence is available: Layer 3 database capability, M08 manifest route, M04/M05/M06 exact
  readers, L3-M04 registry/reference validation/checkpoint/receipt/current-head behavior.
- A disposable PostgreSQL target is configured through approved secret-file settings. Do not paste a
  DSN, password or token into commands/evidence.
- Deterministic Quang Huy fixtures identify exact organization, manifest IDs/versions/checksums and
  expected per-group counts/roots. Real-provider fixtures remain separately labeled.
- The implementation has added the M01 migration command/config and capability flag named in its
  as-built documentation. If those names differ from this plan, update this guide before claiming PASS.

## 2. Contract preflight

Validate the design schemas before source implementation:

```powershell
uv run python -c "import json, pathlib; [json.loads(p.read_text(encoding='utf-8')) for p in pathlib.Path('specs/014-l3-m01-curated-data-store/contracts').glob('*.schema.json')]"
```

After implementation, validate registry and producer/consumer contracts:

```powershell
uv run python scripts/verify_contracts.py --json
uv run pytest --no-cov -m contract tests/layer3/contract/curated_store
uv run pytest --no-cov tests/layer2/contract/quality_review/test_l3_manifest_reader.py
```

Expected outcomes:

- unknown major versions, wrong tenant/checksum and unauthorized consumer fail closed;
- exact M04/M05/M06 entry-to-reader bindings have positive and negative fixtures;
- M06 `ACCEPTED_ONLY` cannot return rejected/review-pending artifacts;
- no legacy raw-store port appears in the M01 composition.

## 3. Static and architecture gates

```powershell
uv run ruff format --check .
uv run ruff check .
uv run mypy
uv run python scripts/check_architecture.py --json
uv run pytest --no-cov -m architecture tests/layer3/architecture
```

Expected outcomes:

- domain imports no framework/database/worker package;
- M01 imports Layer 2 and L3-M04 only through `public` packages;
- Layer 2 imports no Layer 3 package;
- M01 has no direct catalog/Layer 2 schema access;
- the removed `Layer3ArtifactPortV1/V2`/`Layer3PublicationV3` path is absent from M01 composition.

## 4. Migration and role validation

Run the implementation's module-owned migration command against a fresh disposable database, then run
it again to prove repeatability/check-first behavior. Capture the exact migration head and database
version without credentials.

Required assertions:

1. `layer3_curated` and `alembic_version_l3_m01` are independent from Layer 2/L3-M04.
2. Writer/migration role can perform only required operations in `layer3_curated`.
3. Layer 4 role can select only safe read projections and cannot select base PII tables or perform DML.
4. Layer 2 and other Layer 3 writers cannot mutate M01 tables.
5. A forward corrective migration preserves immutable history; downgrade does not drop business data.

Run the implemented integration tests:

```powershell
uv run pytest --no-cov -m integration tests/layer3/integration/curated_store
uv run pytest --no-cov -m security tests/layer3/security/curated_store
```

If the capability-gated external database is unavailable, report the lane as `BLOCKED`; do not replace
it with a fake PASS.

## 5. Deterministic domain/application scenarios

```powershell
uv run pytest --no-cov -m unit tests/layer3/unit/curated_store
```

The suite must prove:

- seven M04 states round-trip exactly, including `EMPTY` subtype and no value for non-`VALID` states;
- one stable entity identity supports multiple versions/memberships;
- only published accepted M06 facts materialize;
- same page replay returns the prior result and checksum conflict does not overwrite;
- missing classification/evidence/source reference fails closed;
- lower/stale visibility command cannot replace a newer projection;
- a visibility command with receipt state other than `COMPLETED` is contract-invalid;
- cursor/auth/visibility bindings cannot be reused across tenant or query.

## 6. CP03 end-to-end scenarios

Run the deterministic checkpoint test:

```powershell
uv run pytest --no-cov -m e2e tests/layer3/e2e/checkpoints/test_cp03_curated_store.py
```

### Scenario A — Customer 360 from Mongo outputs

1. Route exact `NORMALIZED_RECORDS`, `ENTITY_RESOLUTION` and accepted `SEMANTIC_ARTIFACTS` entries.
2. Write bounded pages and compare per-group accepted count/root.
3. Activate visibility using the exact completed M04 receipt/head command.
4. Read a customer with multiple orders/tickets and verify IDs, members, relations, facts and evidence.

Expected: no entity clone, 100% expected membership/provenance and zero rejected/pending fact.

### Scenario B — PDF elements and cross-source mentions

1. Route `NORMALIZED_TEXT` for the 120-PDF fixture and exact mention/entity artifacts.
2. Read elements by document and reading-order cursor.
3. Resolve returned evidence/source pointers through L3-M04.

Expected: text checksum, hierarchy, page/span/citation and Mongo entity link match; source bytes are not
stored in M01.

### Scenario C — v1 PARTIAL to v2 review successor

1. Materialize v1 with omissions and complete every actually published entry.
2. Confirm v1 can receive L3 receipt `COMPLETED` while business completeness remains `PARTIAL`.
3. Materialize v2 with approved successor, rejected candidate and removed entry.
4. Activate v2 and query current plus authorized pinned v1.

Expected: approved fact current, rejected fact absent, removed entry historical only, shared entity not
globally tombstoned.

### Scenario D — crash/replay/conflict

1. Inject failure after an M01 page commit but before L3-M04 checkpoint/receipt acknowledgement.
2. Resume the same exact page and finish the artifact.
3. Replay the manifest, then submit a same-identity/version page with another checksum.

Expected: replay duplicates = 0, final roots/counts equal uninterrupted baseline, conflicting write fails
closed and current data remains unchanged.

### Scenario E — permissions

Exercise cross-tenant IDs/cursors/references, insufficient role, unauthorized historical pin and raw PII
base-table access.

Expected: every negative case is denied without existence/payload leakage; safe responses retain
classification for Layer 4 policy.

## 7. Performance and query-plan evidence

Run the implemented performance lane separately from fast tests:

```powershell
uv run pytest --no-cov -m performance tests/layer3/performance/curated_store
```

Capture:

- exact commit, database version, hardware/network and worker/page configuration;
- queue/read/write/verify/total timing, median and p95;
- per-group item counts/roots, retry/duplicate counts and peak memory;
- query plans for organization + collection/business key, entity/version, source asset, manifest and
  current membership;
- evidence that page/bulk behavior has no per-item N+1 queries.

Compare measured results with the PoC targets. A miss is a quantitative blocker/report, not a reason to
remove correctness or security checks.

## 8. Full repository gate

```powershell
uv run pytest
```

The repository branch-coverage threshold remains 85%. Skips/xfails/placeholders do not satisfy CP03.

## 9. Evidence handoff

Store sanitized outputs under `integration/layer3/evidence/CP03/` and update:

- `integration/layer3/contract-registry.md` with actual contract maturity;
- `integration/layer3/checkpoints.md` with PASS/BLOCKED and remaining external acceptance;
- module README/as-built docs with exact migrations, roles and commands;
- [traceability.md](traceability.md) with implementation file/test/evidence links.

Before marking CP03 PASS, verify every BR/AC/NFR row has evidence, every current object has a resolvable
reference path, and no source payload, secret or unrestricted PII was copied into the evidence pack.
