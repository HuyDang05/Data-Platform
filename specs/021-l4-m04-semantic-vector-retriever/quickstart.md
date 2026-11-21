# Quickstart: L4-M04 design and future validation

This guide separates design, local-candidate and real checkpoint evidence. Run from repository root
in PowerShell. These commands do not change checkpoint status.

## 1. Pin the workspace

```powershell
git status --short --branch
git log -1 --format='%H %ad %s' --date=iso-strict
Get-Content -Raw .specify/feature.json
uv sync --frozen
```

Expected: active feature is `specs/021-l4-m04-semantic-vector-retriever`. Record exact SHA and dirty
state; uncommitted work is not immutable evidence.

## 2. Validate Phase 1 artifacts

```powershell
uv run python -c "import json,pathlib; from jsonschema import Draft202012Validator; root=pathlib.Path('specs/021-l4-m04-semantic-vector-retriever/contracts'); schemas=sorted(root.glob('*.schema.json')); [Draft202012Validator.check_schema(json.loads(p.read_text(encoding='utf-8'))) for p in schemas]; print(f'schemas={len(schemas)}')"
uv run python -c "import json,pathlib; root=pathlib.Path('specs/021-l4-m04-semantic-vector-retriever/contracts'); [json.loads(p.read_text(encoding='utf-8')) for p in root.glob('examples/*.json')]; print('examples=valid-json')"
uv run python scripts/verify_contracts.py --json
rg -n "NEEDS CLARIFICATIO[N]|\[MODULE I[D]|\[DAT[E]\]" specs/021-l4-m04-semantic-vector-retriever
```

Expected: two schemas and three examples are valid, repository contracts verify, and no placeholder
remains. This is CP00 design evidence only.

## 3. Future local candidate lanes

```powershell
uv run pytest tests/layer4/unit/semantic_retriever -q --no-cov
uv run pytest tests/layer4/contract/semantic_retriever -q --no-cov
uv run pytest tests/layer4/security/semantic_retriever -q --no-cov
uv run pytest tests/layer4/architecture/semantic_retriever -q --no-cov
uv run pytest tests/layer4/performance/semantic_retriever -q -s --no-cov
```

Required observations:

- LEXICAL/DENSE call once and HYBRID calls twice with identical context/depth;
- invalid preparation/profile/filter/binding makes zero search calls;
- ranks/raw scores/path namespaces survive unchanged;
- RRF uses `k=60`, INV08 identity and deterministic chunk-ID tie-break exactly once;
- corrupt/duplicate/conflicting hits reject atomically;
- explicit mode never degrades; only OK-empty is NO_MATCH;
- output is pointer-only and errors/logs/telemetry are canary-free;
- calls, retries, candidate depth, output and deadline remain bounded.

Focused runs use `--no-cov` because project pytest options cover all source and enforce 85%. The
full release gate must run without it.

## 4. Producer-consumer local lane

```powershell
uv run pytest tests/layer4/contract/semantic_retriever tests/layer3/contract/vector_index -q --no-cov
uv run pytest tests/layer3/unit/vector_index tests/layer3/security/vector_index -q --no-cov
```

This proves shape and deterministic fake/local behavior only. It does not prove accepted runtime
query preparation, real pgvector/HNSW, L3-M04 projection authority or full policy pushdown.

## 5. CP03 real lane

Entry requires accepted lexical/dense preparation contracts, M08 PRE context, L3-M04 completed
receipt/projection, isolated PostgreSQL with pgvector, pre-rank filter proofs, fixed v1/v2/revoked/
denied/corrupt fixtures, locked 391 chunks and 26 queries, and one immutable SHA.

```powershell
uv run pytest tests/layer4/integration/semantic_retriever -m integration -k "semantic or lexical or dense or hybrid or snapshot or policy" -q --no-cov
```

Expected: A/B/C IDs and rank differences, R@1/R@5/MRR, HNSW recall against EXACT, correct CURRENT/
PINNED and revocation behavior, zero unauthorized reads, and bounded call/deadline counts. Otherwise
record `local candidate PASS; integration BLOCKED`.

## 6. CP05 composition lane

```powershell
uv run pytest tests/layer4/integration -k "semantic_retriever and composition" -q --no-cov
```

Expected: M07 consumes one candidate per INV08 identity, preserves pointers and never recomputes
M04's RRF or converts similarity into assertion confidence.

## 7. CP06 full gate

```powershell
uv run ruff format --check .
uv run ruff check .
uv run mypy
uv run python scripts/check_architecture.py
uv run python scripts/verify_contracts.py --json
uv run pytest
```

Run real security/race/performance on the same SHA. Record environment, hardware, fixture, policy,
manifest/receipt/projection, profile/model/vocabulary, exact commands/results/skips, cold/warm p50/
p95, branch latency, HNSW metrics and unauthorized-read count. Never aggregate PASS across SHAs.

## Current limitations

- No accepted Layer 4 lexical analyzer/query-weight preparation contract.
- No accepted policy-approved dense query encoder serving contract.
- L3-M04 does not yet reliably expose the L3-M02 projection version required for CURRENT.
- L3-M02 cannot express source/row/field/purpose obligations in its current filter.
- Public search hits expose evidence pointers but no authorized hydration surface.
- Real pgvector/HNSW and locked 391-chunk/26-query evidence remain absent; L4-CP03 is BLOCKED.
