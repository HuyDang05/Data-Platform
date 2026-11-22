# Quickstart: verify the L4-M06 design

This quickstart validates the DRAFT contracts and local implementation pre-gates. It must not be reported as real checkpoint evidence.

## 1. Validate schemas and examples

From the repository root, use the project environment:

```powershell
.venv\Scripts\python.exe -c "import json,pathlib; from jsonschema import Draft202012Validator; root=pathlib.Path('specs/023-l4-m06-metadata-lineage-retriever/contracts'); [Draft202012Validator.check_schema(json.loads(p.read_text(encoding='utf-8'))) for p in root.glob('*.schema.json')]; print('schemas: ok')"
```

The executable mapping now lives in `tests/layer4/contract/metadata_lineage_retriever/test_v1_schema_parity.py` and validates all four schemas and six examples.

## 2. Verify architecture before enabling composition

```powershell
rg -n "sqlalchemy|psycopg|pymongo|fastapi|requests" src/data_platform/layer4/metadata_lineage_retriever/domain
rg -n "layer3\..*(infrastructure|_repository)|\.infrastructure\." src/data_platform/layer4/metadata_lineage_retriever
```

Both searches must be empty. M06 may consume only public versioned contracts through declared ports.

## 3. Focused test commands

```powershell
.venv\Scripts\python.exe -m pytest tests/layer4/unit/metadata_lineage_retriever -q --no-cov
.venv\Scripts\python.exe -m pytest tests/layer4/contract/metadata_lineage_retriever -q --no-cov
.venv\Scripts\python.exe -m pytest tests/layer4/security/metadata_lineage_retriever -q --no-cov
.venv\Scripts\python.exe -m pytest tests/layer4/architecture/metadata_lineage_retriever -q --no-cov
.venv\Scripts\python.exe -m pytest tests/layer4/integration/metadata_lineage_retriever -q --no-cov
.venv\Scripts\python.exe -m pytest tests/layer4/performance/metadata_lineage_retriever -q --no-cov
```

Real CP02/CP05/CP06 evidence additionally requires live L3-M04/Postgres-backed producers, M01/M02/M07/M08 consumers, immutable SHA, commands, results, dataset identity and p50/p95 measurements. Fake adapters and schema validation do not unlock capability.

Latest local pre-gate on 2026-11-22: 73 focused M06 tests passed, all 344 Layer 4 tests passed, M06 coverage was 90%, Ruff and mypy passed, and `scripts/verify_contracts.py --json` reported `status=passed`. The pytest cache warning is a sandbox write-permission warning, not a test failure.

## 4. Rollout and rollback

Ship the package with capability disabled. Enable per producer/version only after every applicable D-01..D-10 unlock test passes. Roll back by disabling the capability and retaining closed NOT_READY/UNSUPPORTED responses; no data migration rollback exists because M06 owns no persistence.
