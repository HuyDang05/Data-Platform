# Quickstart Validation Guide: L3-M03 — Knowledge Graph Store

This guide validates the future implementation. It does not claim M03 or CP05 currently
passes.

## 1. Prerequisites

- Record exact commit and clean/dirty worktree state.
- Use repository Python 3.12.11 environment.
- CP00–CP03 evidence exists, including a disposable/test Neo4j target and L3-M04 authority.
- Store Neo4j URI/credentials only in approved secret references; never print them.
- Lock organization, manifest/artifact IDs/checksums, expected M05 batch roots, M06 accepted
  roots and expected node/edge/path counts.
- Confirm the target is disposable before any migration test that could mutate schema.

## 2. Contract preflight

```powershell
uv run python -c "import json,pathlib; [json.loads(p.read_text(encoding='utf-8')) for p in pathlib.Path('specs/016-l3-m03-knowledge-graph/contracts').glob('*.schema.json')]"
uv run python scripts/verify_contracts.py --json
uv run pytest --no-cov -m contract tests/layer2/contract/entity_resolution/test_l3_graph_reader.py
uv run pytest --no-cov -m contract tests/layer2/contract/semantic_enrichment/test_l3_graph_reader.py
uv run pytest --no-cov -m contract tests/layer3/contract/knowledge_graph
```

Expected:

- M05 accepts L3-M03 only with exact tenant/batch/version/root/page bindings.
- Every relation endpoint resolves to a same-batch typed snapshot or materialization blocks.
- M06 L3-M03 requests are accepted-only; rejected/review-required refs cannot leak.
- Unknown fields/major versions, cross-tenant values and invalid bounds fail closed.

## 3. Static and architecture gates

```powershell
uv run ruff format --check .
uv run ruff check .
uv run mypy
uv run python scripts/check_architecture.py --json
uv run pytest --no-cov -m architecture tests/layer3/architecture
```

Expected: M03 domain is framework-free; cross-module imports use public packages only;
Neo4j driver remains infrastructure-only; M08 is not imported by M03; no M01/M02/M04
private storage access exists.

## 4. CP00 Neo4j capability probe

Against the approved disposable target, capture sanitized:

1. server and Python driver versions;
2. connectivity/database selection and credential scope;
3. supported composite node uniqueness and indexes;
4. relationship uniqueness/key/existence/type constraint support;
5. idempotent migration-ledger and CREATE/SHOW behavior;
6. transaction timeout/metadata support and error retryability;
7. Aura quota/capacity fit for the acceptance fixture.

If any required capability is absent, select the documented integrity-preserving fallback or
report BLOCKED. Never infer support from docs alone.

## 5. Migration and real integration

Run graph migrations twice. Expected: first run applies missing versions; second is unchanged.
Do not run destructive downgrade or delete the real graph.

```powershell
uv run pytest --no-cov -m integration tests/layer3/integration/knowledge_graph
```

Required scenarios:

- deterministic entity/version/relation MERGE and checksum conflict;
- endpoint validation and no dangling edge;
- full page rollback on mid-transaction failure;
- crash/unknown outcome after commit, receipt/root readback and replay;
- visibility CAS, late v1, revoke and scope-local tombstone;
- same-snapshot neighbor/path with true directions and deterministic cursor.

Fake adapters cannot prove constraints, driver retries, path predicates or latency.

## 6. Unit/application scenarios

```powershell
uv run pytest --no-cov -m unit tests/layer3/unit/knowledge_graph
```

Cover stable/version identities, M05 allowlist/direction, canonical roots, endpoint index,
M06 mapping/dedupe, page replay/conflict, membership transitions, authorization, query
bounds and visibility-lag outcomes.

## 7. Security scenarios

```powershell
uv run pytest --no-cov -m security tests/layer3/security/knowledge_graph
```

Expected:

- same stable ID in org A/B remains isolated;
- predicates cover anchors, every path node and both relationship endpoints;
- caller labels/types/property names and arbitrary Cypher are rejected;
- revoked, unreceipted and mismatched-snapshot objects are invisible;
- no raw PII, protected payload, secret, URI or internal Neo4j ID appears in response/logs.

## 8. CP05 end-to-end scenarios

```powershell
uv run pytest --no-cov -m e2e tests/layer3/e2e/checkpoints/test_cp05_knowledge_graph.py
```

### A — M05 graph and cross-source paths

Materialize exact Customer, Order, TicketComplaint and PDF DocumentMention artifacts.
Expected:

- Customer–Order–TicketComplaint is traversable while
  `CONCERNS_ORDER` remains TicketComplaint→Order;
- DocumentMention(PDF)→Customer(Mongo) exists with evidence;
- stable/version/relation/membership counts and roots match.

### B — M06 acceptance and deduplication

Offer rejected, review-required and accepted successor artifacts plus a relationship claim
with exact `upstream_relation`.
Expected: only accepted successor is eligible; one logical relation lineage; unknown
Claim/Topic/Policy mapping fails without graph object.

### C — replay, crash and conflict

Fail after graph commit before M04 ack, replay, fail mid-page and then submit a conflicting
checksum.
Expected: zero duplicate, equal final root/count, no partial page, conflict preserves prior
immutable version and current head.

### D — v1/v2 current and visibility lag

Complete v2 before v1, remove one edge, preserve another-scope membership, then simulate M04
CAS ahead of graph projection.
Expected: v2 remains current, v1 pin is historical, scope tombstone is local and lag returns
`NOT_READY` rather than mixed/old current.

## 9. Performance

```powershell
uv run pytest --no-cov -m performance tests/layer3/performance/knowledge_graph
```

Measure NEIGHBORS and PATH depth 1/2/3, cold/warm, declared repetitions. Record p50/p95,
node/edge counts, manifest/root, query family, server/driver version, Aura tier,
hardware/network and timeout. Compare depth≤3 p95 to ≤500 ms; report misses quantitatively.

## 10. Evidence handoff

Store redacted results under `integration/layer3/evidence/CP05/`:

- `README.md`, `capabilities.md`, `contracts.md`, `gates.md`;
- `counts-and-roots.md`, `paths.md`, `security.md`, `performance.md`;
- `metadata-authority.md`.

Update contract registry, checkpoint status, module README and
[traceability.md](traceability.md). Every PASS names exact commit, environment, command,
fixture and result. Local fake/skipped real lanes keep CP05 BLOCKED.
