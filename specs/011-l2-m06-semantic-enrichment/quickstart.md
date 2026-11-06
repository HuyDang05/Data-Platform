# Quickstart Validation Guide — L2-M06

This is the reproducible local validation path for the implemented M06 intermediate capability.
Local PASS does not imply real-provider or production acceptance.

## Prerequisites

- Python `3.12.11` and `uv 0.12.7`.
- Local PostgreSQL and Redis configured through supported secret references.
- Fresh database upgraded through `l2w4_0001` and the planned M06 revision.
- Frozen MongoDB-record and Drive PDF text-layer/DOCX/TXT fixtures.
- Model modes additionally require pinned endpoint, secret ref, model/tokenizer/profile digests, cost
  ceiling and calibration receipt. Never put credentials in commands or environment examples.

## 1. Validate planning contracts now

```powershell
Get-ChildItem specs/011-l2-m06-semantic-enrichment/contracts/*.schema.json |
  ForEach-Object { Get-Content -Raw $_.FullName | ConvertFrom-Json | Out-Null }
```

Expected: every schema parses as JSON. Parse success alone does not promote a contract.

## 2. Baseline gates

```powershell
.venv\Scripts\ruff.exe check src tests
.venv\Scripts\mypy.exe src tests
.venv\Scripts\pytest.exe tests/architecture -q --no-cov
```

Expected: baseline stays green and M06 domain imports no framework/provider/private module internals.

## 3. Contract and deterministic domain

```powershell
.venv\Scripts\pytest.exe tests/layer2/contract/semantic_enrichment -q --no-cov
.venv\Scripts\pytest.exe tests/layer2/unit/semantic_enrichment -q --no-cov
```

Expected: strict unknown-field/version rejection; unchanged V1 fixtures; exact owner mappings; and
`T06-01..T06-09` including MISSING, OPEN conflict, three-valued conditions, event-time policy,
fabricated evidence rejection and `SEMCONF-1`.

Feature coverage gate:

```powershell
.venv\Scripts\pytest.exe -q tests/layer2/unit/semantic_enrichment -o addopts='' `
  --cov-config=specs/011-l2-m06-semantic-enrichment/coverage.ini `
  --cov=src/data_platform/layer2/semantic_enrichment/domain --cov-branch `
  --cov-report=term-missing --cov-fail-under=85
```

Verified result: 23 passed; domain branch coverage 89.96%.

## 4. Migration, persistence and recovery

```powershell
.venv\Scripts\pytest.exe tests/layer2/integration/semantic_enrichment -q --no-cov
.venv\Scripts\pytest.exe tests/layer2/unit/semantic_enrichment -q -k "recovery or idempotency or fence" --no-cov
```

Expected: a fresh database reaches the M06 head, only `m06_*` tables are added, duplicate logical
effects remain zero, crash recovery has committed RPO 0, and stale generation/fence/review cannot
mutate artifacts. If implementation uses an existing repository migration helper, replace the
illustrative Alembic command with that exact helper rather than inventing configuration.

## 5. Security and bounds

```powershell
.venv\Scripts\pytest.exe tests/layer2/security/semantic_enrichment -q --no-cov
.venv\Scripts\pytest.exe tests/layer2/performance/semantic_enrichment -q --no-cov
```

Expected: negative authorization 100%; checksum/ACL failures fatal and non-retryable; no secret,
body, prompt or unmasked restricted PII in messages/logs/errors; every configured limit fails
explicitly without silent truncation.

## 6. Rule-only boundary journey

```powershell
.venv\Scripts\pytest.exe tests/layer2/e2e/checkpoints/test_cp_l2_04_m06_boundary.py -q --no-cov
```

Expected: frozen MongoDB and Drive fixtures resolve through public exact readers, seal deterministic
semantic roots, preserve conflicts/evidence, and expose only accepted/human-reviewed artifacts.
M08 final publication is not claimed.

## 7. Review and model journeys

```powershell
.venv\Scripts\pytest.exe tests/layer2/e2e/checkpoints/test_cp_l2_04_m06_review.py -q --no-cov
.venv\Scripts\pytest.exe tests/layer2/e2e/checkpoints/test_cp_l2_04_m06_model.py -q --no-cov
```

Expected: `T06-10..T06-14` pass. Missing model configuration is
`BLOCKED_CONFIGURATION`, injection cannot widen tools/network/thresholds, and unknown provider
effect remains `UNCERTAIN_PROVIDER_EFFECT` with conservative accounting.

## 8. Frozen evaluation and evidence

Run all three modes on the same corpus/split and pins. Record precision/recall/F1, evidence
coverage/exactness, unsupported claims, invalid citations, condition/modality/temporal accuracy,
review/correction/rework, latency, RSS, tokens/cost and provider errors. Promotion requires the
thresholds in [spec.md](spec.md); otherwise remain `REVIEW_ONLY`.

The evidence file under `integration/layer2/evidence/` must record commit, environment, exact roots,
commands, results, skips and blockers. Local/fake evidence must be labeled and cannot claim production
acceptance.

Recorded local evidence: [semantic implementation](../../../integration/layer2/evidence/l2-m06-semantic-enrichment-2026-11-05.md)
and [three-mode evaluation](../../../integration/layer2/evidence/l2-m06-semantic-evaluation-2026-11-05.md).

