# Quickstart: L4-M03 design and future validation

This guide separates design, local candidate and real checkpoint evidence. Run from repository root
in PowerShell. These commands do not change checkpoint status.

## 1. Pin the workspace

```powershell
git status --short --branch
git log -1 --format='%H %ad %s' --date=iso-strict
Get-Content -Raw .specify/feature.json
uv sync --frozen
```

Expected: active feature is `specs/020-l4-m03-structured-data-retriever`. Record exact SHA and dirty
state; uncommitted work is not immutable evidence.

## 2. Validate Phase 1 artifacts

```powershell
uv run python -c "import json,pathlib; from jsonschema import Draft202012Validator; root=pathlib.Path('specs/020-l4-m03-structured-data-retriever/contracts'); schemas=sorted(root.glob('*.schema.json')); [Draft202012Validator.check_schema(json.loads(p.read_text(encoding='utf-8'))) for p in schemas]; print(f'schemas={len(schemas)}')"
uv run python scripts/verify_contracts.py --json
rg -n "NEEDS CLARIFICATIO[N]|\[MODUL[E]|\[DAT[E]\]" specs/020-l4-m03-structured-data-retriever
```

Expected: two schemas are valid, repository contracts verify and no placeholder remains. This is
CP00 design evidence only.

## 3. Future local candidate lanes

```powershell
uv run pytest tests/layer4/unit/structured_retriever -q --no-cov
uv run pytest tests/layer4/contract/structured_retriever -q --no-cov
uv run pytest tests/layer4/security/structured_retriever -q --no-cov
uv run pytest tests/layer4/architecture/structured_retriever -q --no-cov
uv run pytest tests/layer4/performance/structured_retriever -q -s --no-cov
```

Focused runs use `--no-cov` because project pytest options cover all `src/data_platform` and enforce
85%. The full release gate must run without it.

Required observations:

- six directives map one-to-one; missing/contradictory directive makes zero calls;
- exact call count and no hidden fan-out;
- seven states and MONEY/QUANTITY/DECIMAL/DATE/ARRAY/OBJECT round-trip;
- wrong tenant/snapshot/artifact/query/cursor fails atomically;
- unsupported mandatory filter makes zero calls;
- REQUIRED/OPTIONAL and L3 statuses remain distinct;
- deterministic result and canary-free errors/diagnostics.

## 4. Producer-consumer local lane

```powershell
uv run pytest tests/layer4/contract/structured_retriever tests/layer3/contract/curated_store/test_curated_read_v1.py -q --no-cov
uv run pytest tests/layer3/unit/curated_store/test_read_queries.py tests/layer3/security/curated_store/test_tenant_and_reference_isolation.py -q --no-cov
```

This proves shapes/local behavior only. Existing L3 integration uses SQLite and does not prove
>501 retrieval, pre-limit filtering, receipt binding or PostgreSQL grants.

## 5. CP02 real lane

Entry requires accepted M02 directive/full binding, M08 context, L3-M04 head/COMPLETED receipt,
isolated PostgreSQL, accepted L3-M01 pushdown/cursor/binding capability, fixed C/O/T/PARTIAL/v1-v2/
revoked/>501/denied-first fixtures and one immutable SHA.

```powershell
uv run pytest tests/layer4/integration/structured_retriever -m integration -k "structured or snapshot or cursor or pushdown" -q --no-cov
```

Expected: allowed 11th candidate survives denied first ten; match after row 501 is reachable; wrong
receipt/projection/cursor fails; pages never mix snapshots. Otherwise record
`local candidate PASS; integration BLOCKED`.

## 6. CP06 full gate

```powershell
uv run ruff format --check .
uv run ruff check .
uv run mypy
uv run python scripts/check_architecture.py
uv run python scripts/verify_contracts.py --json
uv run pytest
```

Run real E2E/security/race/performance on the same SHA. Record environment, dataset, policy,
manifest/receipt/projection, commands/results/skips, p50/p95, calls/pages and unauthorized-read
count. Never aggregate PASS across SHAs.

## Current limitations

- M02 lacks the structured directive and full CURRENT projection binding.
- L3-M01 body filters are post-501; field/classification/row pushdown is absent.
- L3 cursor lacks policy/principal/purpose binding.
- Current L3 integration/E2E is SQLite; role tests inspect migration text.
- Current performance evidence covers SQLite write paths, not M03 read/pushdown latency.
- L3-CP00/02/03 and real L4-CP02 remain BLOCKED.
