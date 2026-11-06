# Quickstart validation — L2-M08 Quality Validation & Review Workflow

Guide này mô tả các gate phải runnable sau implementation. Hiện tại đây là validation design, không
phải bằng chứng tests đã tồn tại hoặc pass.

## Prerequisites

- Python 3.12.11 và dependencies đã sync từ lockfile.
- PostgreSQL test database cho migration/concurrency/failpoints.
- Encrypted object-store adapter và non-secret key reference cho production-like V3 bridge.
- Synthetic org-test-A/org-test-B, frozen/injectable clock.
- Exact quality/profile/access/retention refs đã publish; thiếu config phải fail closed.

Không dùng business data/credentials, production model calls hoặc development receipt làm Layer 3
evidence.

## 1. Parse design schemas

```powershell
Get-ChildItem specs/013-l2-m08-quality-review-publication/contracts/*.json |
  ForEach-Object { .venv\Scripts\python.exe -m json.tool $_.FullName > $null }
```

Expected: all JSON parses. Contract tests sau này còn phải validate Draft 2020-12 và examples.

## 2. Contract and architecture gates

```powershell
.venv\Scripts\python.exe -m pytest tests/layer2/contract/quality_review -m contract
.venv\Scripts\python.exe -m pytest tests/architecture/test_boundaries.py -m architecture
```

Expected: unknown/unsupported major rejects; V1/V2 predecessor fixtures pass; V2 acknowledgement
cannot validate as V3 receipt; no framework/private-owner imports.

## 3. Deterministic quality/review gates

```powershell
.venv\Scripts\python.exe -m pytest tests/layer2/unit/quality_review -m unit
```

Expected: T08-01..04/08/19/20 pass; blocker beats 9900; ERROR/empty denominator never pass; NEVER
cannot be overridden; third content rework is not enqueued.

## 4. Migration and PostgreSQL concurrency

```powershell
.venv\Scripts\python.exe scripts/dev.py verify
.venv\Scripts\python.exe -m pytest tests/layer2/integration/quality_review -m integration
```

Expected: fresh/current upgrade adds only `m08_*`; two reviewers yield one accepted decision;
lease/cancel/stale/lost-receipt scenarios are deterministic without sleeps.

## 5. Publication V3 recovery

```powershell
.venv\Scripts\python.exe -m pytest tests/layer2/integration/publication -m integration
```

Expected: missing/extra/wrong-org/checksum/size receipt blocks PUBLISHED; post-commit timeout queries
same key; failpoints produce one logical object/manifest/event; production-like receipt verifies
decrypted plaintext and is not labelled `LAYER3`.

## 6. Security and management v2

```powershell
.venv\Scripts\python.exe -m pytest tests/layer2/security/quality_review -m security
.venv\Scripts\python.exe -m pytest tests/layer5/contract tests/layer5/integration
```

Expected: cross-tenant IDs do not leak; trusted principal/role/scope enforced; patch paths bounded;
events/status/errors have no secret/body/vector/unmasked restricted PII; 202 differs from applied.

## 7. End-to-end checkpoint candidate

```powershell
.venv\Scripts\python.exe -m pytest tests/layer2/e2e/checkpoints/test_cp_l2_04_quality_publication.py -m e2e
```

Expected: early M05 review has no deadlock; owner successor reevaluates; optional embeddings can
produce explicit PARTIAL while missing required group fails; correction/head CAS, revoke and audit
chains complete; M01 finishes only after exact published manifest verification.

## 8. Project quality and evidence

```powershell
.venv\Scripts\python.exe -m ruff check src tests
.venv\Scripts\python.exe -m mypy src tests
.venv\Scripts\python.exe -m pytest
```

Record exact commit, environment, fixtures/profile roots, commands, durations and blockers in
`integration/layer2/evidence/l2-m08-*.md`. Development, production-like and future Layer 3 evidence
must remain separate. No checkpoint promotion follows from this PLAN alone.
