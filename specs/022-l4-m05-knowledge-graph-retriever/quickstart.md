# Quickstart: L4-M05 design and future validation

This guide separates design, local-candidate and real checkpoint evidence. Run from repository root
in PowerShell. Commands do not change checkpoint status.

## 1. Pin the workspace

```powershell
git status --short --branch
git log -1 --format='%H %ad %s' --date=iso-strict
Get-Content -Raw .specify/feature.json
```

Expected: feature is `specs/022-l4-m05-knowledge-graph-retriever`; record SHA and dirty state.

## 2. Validate Phase 1 artifacts

```powershell
.venv\Scripts\python.exe -c "import json,pathlib; from jsonschema import Draft202012Validator; root=pathlib.Path('specs/022-l4-m05-knowledge-graph-retriever/contracts'); schemas=sorted(root.glob('*.schema.json')); [Draft202012Validator.check_schema(json.loads(p.read_text(encoding='utf-8'))) for p in schemas]; print(f'schemas={len(schemas)}')"
.venv\Scripts\python.exe -c "import json,pathlib; root=pathlib.Path('specs/022-l4-m05-knowledge-graph-retriever/contracts/examples'); [json.loads(p.read_text(encoding='utf-8')) for p in root.glob('*.json')]; print('examples=valid-json')"
.venv\Scripts\python.exe scripts/verify_contracts.py --json
rg -n "NEEDS CLARIFICATIO[N]|\[MODULE I[D]|\[DAT[E]\]" specs/022-l4-m05-knowledge-graph-retriever
```

Expected: two schemas/four examples validate and no placeholder remains. This is design evidence.

## 3. Future local-candidate lanes

```powershell
.venv\Scripts\python.exe -m pytest tests/layer4/unit/graph_retriever -q --no-cov
.venv\Scripts\python.exe -m pytest tests/layer4/contract/graph_retriever -q --no-cov
.venv\Scripts\python.exe -m pytest tests/layer4/security/graph_retriever -q --no-cov
.venv\Scripts\python.exe -m pytest tests/layer4/architecture/graph_retriever -q --no-cov
.venv\Scripts\python.exe -m pytest tests/layer4/performance/graph_retriever -q -s --no-cov
```

Observe zero-call gaps, exact query shape, typed endpoints, reverse orientation, atomic rejection,
evidence completeness, status/necessity, bounded attempts, disabled cursor and safe diagnostics.

## 4. Producer-consumer local lane

```powershell
.venv\Scripts\python.exe -m pytest tests/layer4/contract/graph_retriever tests/layer3/contract/knowledge_graph -q --no-cov
.venv\Scripts\python.exe -m pytest tests/layer3/unit/knowledge_graph tests/layer3/security/knowledge_graph -q --no-cov
```

This proves local shape only, not accepted directive, binding attestation, policy pushdown, edge
evidence or real Neo4j/current authority.

## 5. CP04 real lane

Requires accepted M02/M08/M04 contracts, real Neo4j, fixed paths, v1/v2/revoked/denied/corrupt
fixtures, filter proofs and one immutable SHA.

```powershell
.venv\Scripts\python.exe -m pytest tests/layer4/integration/graph_retriever -m integration -k "neighbors or path or snapshot or policy or evidence" -q --no-cov
```

Expect typed paths/directions, current/PINNED/revoke behavior, zero unauthorized reads, evidence
honesty, recovery and bounded counts. Otherwise record local PASS/integration BLOCKED.

## 6. CP05 composition lane

```powershell
.venv\Scripts\python.exe -m pytest tests/layer4/integration -k "graph_retriever and composition" -q --no-cov
```

M06/M07 must preserve identity and never promote EDGE_POINTER_MISSING to full assertion support.

## 7. CP06 full gate

```powershell
.venv\Scripts\ruff.exe format --check .
.venv\Scripts\ruff.exe check .
.venv\Scripts\mypy.exe
.venv\Scripts\python.exe scripts/check_architecture.py
.venv\Scripts\python.exe scripts/verify_contracts.py --json
.venv\Scripts\python.exe -m pytest
```

Record environment, SHA, graph/L3 versions, fixture, policy, manifest/receipt/projection, commands,
results/skips, unauthorized-read count, recovery and cold/warm p50/p95. Never combine SHAs or claim
the L3 500 ms target from fake tests.

## Current limitations

- M02 graph step lacks tagged family/target/allowlists/direction.
- L3-M04 projection proof and token attestation are incomplete.
- Most M08 obligations cannot be expressed before traversal.
- Public edges omit evidence pointers; nodes omit artifact version.
- Cursor is not signed/full-context and PATH ignores cursor.
- L3-CP05 and real L4-CP04 remain BLOCKED.
