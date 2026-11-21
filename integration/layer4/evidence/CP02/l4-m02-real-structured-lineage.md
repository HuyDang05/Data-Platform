# L4-M02 CP02 real structured and lineage target

Status on 2026-11-21: **BLOCKED / NOT RUN**.

Required accepted targets were unavailable: versioned M08 server-owned context, real L3-M01 curated
read, and L3-M04 completed head/receipt/lineage target. No credentials, endpoint, manifest pin or real
producer SHA was supplied. `test_cp02_structured_lineage.py` verifies that this blocker remains
declared; it is not counted as real integration PASS. No synthetic store was substituted.

Retest after producer owners publish accepted targets and immutable SHAs:
`uv run pytest tests/layer4/integration/retrieval_planner/test_cp02_structured_lineage.py -q`.
