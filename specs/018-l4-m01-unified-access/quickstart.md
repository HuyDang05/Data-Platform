# Quickstart: Validate L4-M01 Unified Access

This guide validates contracts and checkpoint lanes. It does not mark a checkpoint PASS. Commands
that target future M01 source/tests become runnable only after their delivery task is implemented.

## 1. Pin the workspace

```powershell
git status --short --branch
git log -1 --format='%H %ad %s' --date=iso-strict
Get-Content -Raw .specify/feature.json
```

Expected: active feature directory is `specs/018-l4-m01-unified-access`; the evidence record uses
the exact commit and records any working-tree changes.

## 2. Validate planning contracts now

```powershell
.venv\Scripts\python.exe -c "import json,pathlib; [json.loads(p.read_text(encoding='utf-8')) for p in pathlib.Path('specs/018-l4-m01-unified-access/contracts').rglob('*.json')]; print('JSON OK')"
```

After the M01 schemas are added to the executable registry:

```powershell
.venv\Scripts\python.exe scripts/verify_contracts.py --json
```

Expected: all JSON parses; Draft 2020-12 schemas and examples validate; unknown fields/major
versions fail in focused contract tests. Registry success is DRAFT/local evidence only.

## 3. CP00 contract and architecture lane

```powershell
.venv\Scripts\python.exe scripts/check_architecture.py
.venv\Scripts\python.exe -m pytest tests/layer4/contract/unified_access -q
.venv\Scripts\python.exe -m pytest tests/layer4/architecture -q
```

Expected:

- no M01 import from another module's domain/application/infrastructure or store driver;
- public V1 runtime models match the schemas/examples and OpenAPI candidate;
- contract registry records producer, consumer, version and DRAFT maturity;
- no capability or checkpoint is promoted by this lane.

## 4. CP01 local ingress and policy-boundary lane

```powershell
.venv\Scripts\python.exe -m pytest tests/layer4/unit/unified_access -q
.venv\Scripts\python.exe -m pytest tests/layer4/security/unified_access -q
.venv\Scripts\python.exe -m pytest tests/layer4/integration/unified_access/test_cp01_fake_boundary.py -q
```

Required observable assertions:

- anonymous, forged organization/role/scope/purpose, PRE DENY and unavailable policy produce zero
  L3 head/store calls;
- PRE occurs before head resolution and POST/revalidation before audit/release;
- no fake business content is released at CP01;
- top-k/page/query/scope/deadline/response limits reject before expensive calls;
- required branch failure never returns ANSWERED; optional loss is PARTIAL only from the plan;
- cursor tamper/cross-context reuse is rejected before planning;
- canary values are absent from response, error, audit and cursor;
- audit failure withholds an allowed response but does not alter a denial;
- identical fixtures produce identical boundary status/warnings/mapping.

Record this lane as `local candidate PASS; integration BLOCKED` until its real policy/identity
authority is accepted.

## 5. CP02 structured plus lineage lane

Prerequisites:

- L4-M08 public decision/context contract accepted;
- L3-M01 curated read and L3-M04 head/receipt/lineage producer-consumer tests pass;
- M02/M03/M06/M07 minimal public contracts exist;
- real test environment and fixed manifest/receipt/source fixture are recorded.

```powershell
.venv\Scripts\python.exe -m pytest tests/layer4/contract/unified_access -q
.venv\Scripts\python.exe -m pytest tests/layer4/integration/unified_access/test_cp02_structured_lineage.py -q
.venv\Scripts\python.exe -m pytest tests/layer4/e2e/checkpoints/test_cp02_unified_access.py -q
```

Expected: exact customer/order/ticket result uses one pin per scope, returns correct citations, never
mixes v1/v2, fails closed on wrong checksum/revocation/policy change and distinguishes NO_MATCH from
INSUFFICIENT_EVIDENCE. If any prerequisite remains DRAFT/BLOCKED, do not call CP02 PASS.

## 6. Full quality and CP06 lane

```powershell
.venv\Scripts\ruff.exe format --check src tests
.venv\Scripts\ruff.exe check src tests
.venv\Scripts\mypy.exe --strict src tests
.venv\Scripts\python.exe scripts/check_architecture.py
.venv\Scripts\python.exe scripts/verify_contracts.py --json
.venv\Scripts\python.exe -m pytest
```

Then run the capability-specific real-target, security, recovery and performance suites. Evidence
must record one immutable SHA, exact environment/corpus/policy/manifest, commands/results, p50/p95,
skips and blockers. CP06 requires zero unauthorized leaks and measured p95 targets; selected unit or
synthetic runs cannot promote it.

## 7. Rollback smoke

Disable the M01 ingress/capability configuration, restart the application composition, and verify:

- knowledge endpoint returns safe unavailable/not-found behavior;
- Layer 3 heads and projections are unchanged;
- no audit/request body or secret appears in logs;
- re-enabling requires policy/head readiness recheck and the accepted smoke lane.
