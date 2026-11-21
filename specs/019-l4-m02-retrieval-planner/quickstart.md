# Quickstart Validation: L4-M02 Retrieval Planner & Router

This guide validates the design artifacts now and defines the evidence lanes to run after
implementation. It does not mark a checkpoint PASS.

## 1. Prerequisites

- Checkout the exact implementation candidate SHA and record it.
- Python 3.12.11 and the repository environment are installed.
- For local design/contract validation, no database or external service is required.
- For real CP02/03/04/06 lanes, use the accepted L3/M08 targets and credentials supplied by their
  owners; never place secrets in commands, fixtures or evidence.

```powershell
git rev-parse HEAD
uv sync --frozen
```

Expected baseline for this plan: `d6b22672ce6507909dcd849433b5f59c9a441020`. A later implementation
SHA is valid only when all evidence records that exact SHA.

## 2. Validate design contracts now

Validate every example against `PlanningDecisionV1`:

```powershell
uv run python -c "import json, pathlib; from jsonschema import Draft202012Validator; root=pathlib.Path('specs/019-l4-m02-retrieval-planner/contracts'); schema=json.loads((root/'planning-decision-v1.schema.json').read_text(encoding='utf-8')); validator=Draft202012Validator(schema); files=sorted((root/'examples').glob('*.json')); [validator.validate(json.loads(p.read_text(encoding='utf-8'))) for p in files]; print(f'validated={len(files)}')"
```

Expected: `validated=3` and exit code 0.

Validate both schemas are themselves valid draft 2020-12 schemas:

```powershell
uv run python -c "import json, pathlib; from jsonschema import Draft202012Validator; root=pathlib.Path('specs/019-l4-m02-retrieval-planner/contracts'); files=sorted(root.glob('*.schema.json')); [Draft202012Validator.check_schema(json.loads(p.read_text(encoding='utf-8'))) for p in files]; print(f'schemas={len(files)}')"
```

Expected: `schemas=2`.

Check forbidden design drift:

```powershell
rg -n "DocumentMention.*Order|DOCUMENT_MENTION_TO_ORDER" specs/019-l4-m02-retrieval-planner
rg -n "NEEDS CLARIFICATIO[N]|\[MODUL[E]|\[branc[h]\]|\[DAT[E]\]" specs/019-l4-m02-retrieval-planner/spec.md specs/019-l4-m02-retrieval-planner/plan.md specs/019-l4-m02-retrieval-planner/research.md specs/019-l4-m02-retrieval-planner/data-model.md specs/019-l4-m02-retrieval-planner/traceability.md
```

Expected: the first command finds only the documented unsupported-path decision; the second finds no
unresolved template or clarification marker.

## 3. Local CP02 candidate after implementation

Run only M02-owned lanes first:

```powershell
uv run pytest tests/layer4/unit/retrieval_planner -q
uv run pytest tests/layer4/contract/retrieval_planner -q
uv run pytest tests/layer4/security/retrieval_planner -q
uv run pytest tests/layer4/architecture/retrieval_planner -q
uv run pytest tests/layer4/performance/retrieval_planner -q
```

The local fixture set must prove:

- exact order produces one REQUIRED STRUCTURED step;
- ambiguous customer produces zero steps and `L4-M02-QUERY-AMBIGUOUS`;
- denied-source canaries occur zero times in plan/diagnostics;
- same-scope bindings never mix and rejected PINNED never becomes CURRENT;
- plan DAG has at most 16 steps, four dependencies per step and no cycle/orphan;
- randomized input ordering produces byte-equivalent normalized decisions;
- injection strings create no SQL/Cypher/executable expression;
- PDF-order mention returns `L4-M02-UNSUPPORTED-RELATION-PATH`;
- maximum-fixture planner p95 is measured against the 20 ms candidate target.

Record this only as `local candidate PASS; integration BLOCKED` while real dependencies remain
DRAFT/BLOCKED.

## 4. Producer/consumer contract lane

Run schema parity and registered consumer tests:

```powershell
uv run python scripts/verify_contracts.py --json
uv run pytest tests/layer4/contract/retrieval_planner tests/layer3/contract/metadata_lineage/test_v1_schema_parity.py tests/layer3/contract/curated_store/test_curated_read_v1.py -q
```

Expected: M02 rejects unknown fields/major versions; examples match DTOs; no internal Layer 3 import
is introduced. This does not prove a real store.

## 5. CP02 real structured + lineage lane

Entry requirements:

- accepted M08 policy context or controlled server-owned versioned seed;
- real L3-M04 CURRENT head with completed receipt and eligible pin;
- real L3-M01 curated read plus L3-M04 lineage consumer contracts;
- exact tenant/scope/checksum fixture and no raw source data in evidence.

Run the future targeted integration lane:

```powershell
uv run pytest tests/layer4/integration/retrieval_planner -m integration -k "structured or lineage or snapshot" -q
```

Expected: exact order plan preserves policy/pin/filter; lineage step uses exact reference; denied,
revoked, checksum-mismatched or mixed-scope inputs yield non-plans. CP02 can be PASS only if the
producer/consumer calls reach the real accepted targets on the recorded SHA.

## 6. CP03 text-mode lane

Entry requirements:

- accepted server-owned analyzer/vocabulary and encoder/model/profile descriptor;
- L3-M02 filter dimensions prove pre-top-k enforcement;
- real vector gate evidence for the same corpus/profile/SHA.

```powershell
uv run pytest tests/layer4/integration/retrieval_planner -m integration -k "lexical or dense or hybrid or profile" -q
```

Expected:

- explicit DENSE/HYBRID never silently becomes lexical;
- profile/root mismatch returns `L4-M02-PROFILE-MISMATCH`;
- AUTO general-text may produce lexical-only plus `L4-M02-AUTO-DENSE-OMITTED`;
- all text steps use top-k <=20 and only supported authorized filters.

## 7. CP04 graph lane

Entry requirements:

- accepted graph/M04 CURRENT token mapping, or exact authorized PINNED selector;
- real L3-M03 path capability and typed accepted edge fixture;
- documented resolution of `DocumentMention -> Order` if AC02 is expected to become planned.

```powershell
uv run pytest tests/layer4/integration/retrieval_planner -m integration -k "graph or relationship or token" -q
```

Expected: structured anchor precedes graph, types/directions are exact, max hops <=3, max nodes <=100.
Without the new accepted relation, the order-mention case must remain an unsupported non-plan.

## 8. Full quality and CP06 lane

```powershell
uv run ruff format --check .
uv run ruff check .
uv run mypy
uv run python scripts/check_architecture.py
uv run python scripts/verify_contracts.py --json
uv run pytest
```

CP06 evidence must record one immutable SHA, environment, policy version/checksum, manifest pins,
profile roots, exact commands/results, local versus real target, failures/skips and performance
distribution. Any required upstream gate still BLOCKED, any full gate failure, or evidence assembled
from multiple SHAs keeps L4-CP06 BLOCKED.

## 9. Safe rollback verification

Disable M02 capability/wiring in Layer 4 composition, then prove no M01 business query route advertises
the planner. Retain schemas and evidence for audit. No database rollback or deletion exists because
M02 owns no persistence.
