# L4-M02 CP02 local candidate

Environment: Windows, Python 3.12 repository uv environment. Base HEAD:
`d6b22672ce6507909dcd849433b5f59c9a441020`; worktree is uncommitted and therefore not an immutable
candidate SHA.

Command:

`uv run pytest tests/layer4/unit/retrieval_planner tests/layer4/contract/retrieval_planner tests/layer4/security/retrieval_planner tests/layer4/architecture/retrieval_planner tests/layer4/integration/retrieval_planner tests/layer4/performance/retrieval_planner -q --no-cov`

Result: **62 passed in 0.66s**. Exact routing, ambiguity, authorization narrowing, snapshots, DAG,
lineage, text modes, graph gates, budgets, determinism, injection resistance, minimization, module
boundaries, schema drift and candidate p95 all passed locally.

Status: **local candidate PASS; integration BLOCKED**. Local fixtures do not prove real M08/L3 calls.
