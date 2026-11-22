# Quickstart: validate the L4-M07 design

This guide validates Phase 1 artifacts and defines future implementation pre-gates. It does not
claim any real Layer 4 checkpoint PASS.

## 1. Pin the candidate

```powershell
git rev-parse HEAD
git status --short
Get-Content .specify/feature.json
uv sync --frozen
```

Record SHA, dirty state, environment and fixture/profile/policy/manifest identities with evidence.

## 2. Validate schemas and examples

```powershell
.venv\Scripts\python.exe -c "import json,pathlib; from jsonschema import Draft202012Validator; root=pathlib.Path('specs/024-l4-m07-context-evidence-composer/contracts'); [Draft202012Validator.check_schema(json.loads(p.read_text(encoding='utf-8'))) for p in root.glob('*.schema.json')]; print('schemas: ok')"
.venv\Scripts\python.exe scripts/verify_contracts.py --json
```

Executable contract tests must validate each producer payload in the request against its exact
registered M03-M06 schema/checksum before invoking M07.

## 3. Architecture and placeholder checks

After implementation:

```powershell
rg -n "sqlalchemy|psycopg|pgvector|neo4j|pymongo|fastapi|requests|httpx" src/data_platform/layer4/context_evidence_composer/domain
rg -n "layer[23]\..*(infrastructure|repository)|\.infrastructure\." src/data_platform/layer4/context_evidence_composer
rg -n "TODO|FIXME|pass$|NotImplementedError" src/data_platform/layer4/context_evidence_composer tests/layer4/*/context_evidence_composer
rg -n "reciprocal_rank|RRF_K|def .*fuse" src/data_platform/layer4/context_evidence_composer
```

All searches must be empty. M07 has no store, network, fusion or private-module dependency.

## 4. Focused tests

```powershell
.venv\Scripts\python.exe -m pytest tests/layer4/unit/context_evidence_composer -q --no-cov
.venv\Scripts\python.exe -m pytest tests/layer4/contract/context_evidence_composer -q --no-cov
.venv\Scripts\python.exe -m pytest tests/layer4/security/context_evidence_composer -q --no-cov
.venv\Scripts\python.exe -m pytest tests/layer4/architecture/context_evidence_composer -q --no-cov
.venv\Scripts\python.exe -m pytest tests/layer4/integration/context_evidence_composer -q --no-cov
.venv\Scripts\python.exe -m pytest tests/layer4/performance/context_evidence_composer -q --no-cov
```

Expected pre-gates: AC01-AC21 pass; factual assertions are supported or omitted/insufficient;
HYBRID has one M04 fusion proof and zero M07 fusion; 100 replays are identical; wrong authority or
revocation yields zero eligible content; nested PII canaries are POST-addressable and absent from
diagnostics.

## 5. Producer/consumer and checkpoint candidates

Run compatibility with M02-M06 public suites and the accepted M08 context/POST handoff. Mutate major
version, binding, pointer-only content, edge evidence, mandatory lineage, checksum, necessity,
policy and head.

- CP02 local: exact structured+lineage, support or INSUFFICIENT_EVIDENCE.
- CP03 local: lexical/dense duplicate, one candidate, no re-fusion.
- CP04 local: direction preserved; node evidence cannot prove an edge.
- CP05 local: conflicts/conditional wording preserved; all sensitive copies POST-addressable.

Without real producers/M08 POST, report `local candidate PASS; integration BLOCKED`.

## 6. Full gate

```powershell
.venv\Scripts\python.exe -m ruff format --check src tests
.venv\Scripts\python.exe -m ruff check src tests
.venv\Scripts\python.exe -m mypy src
.venv\Scripts\python.exe scripts/verify_contracts.py --json
.venv\Scripts\python.exe -m pytest -q
```

Real CP06 also requires four modalities, CURRENT/PINNED, v1->v2, revoke/policy race, PARTIAL
manifest, outages, leak scan, >=85% branch coverage and p50/p95 compose/POST breakdown on one SHA.

## 7. Rollout and rollback

Ship disabled. Enable accepted producer/context/POST versions only after gates. Rollback disables
M07 and retains safe NOT_READY/UNSUPPORTED behavior. There is no data/migration rollback.
