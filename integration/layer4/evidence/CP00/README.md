# L4-CP00 Contract Evidence

- Decision approver: Huy
- Decision date: 2026-11-23
- Source baseline: `f96ab16e7851911beb2ba2af5c75563657532d0d`
- Classification: local contract acceptance; not CP02/CP06 runtime readiness

## Reproducible checks

```powershell
.venv\Scripts\python.exe scripts/verify_contracts.py --json
.venv\Scripts\python.exe -m pytest --no-cov --basetemp=$env:TEMP\pytest-m01-contract tests/layer4/contract/unified_access tests/layer4/unit/unified_access -q
.venv\Scripts\ruff.exe check src/data_platform/layer4/unified_access tests/layer4/contract/unified_access tests/layer4/unit/unified_access scripts/verify_contracts.py
```

Observed results on 2026-11-23:

- contract verifier: `status=passed`, `schema_count=75`;
- M01 contract/domain focused suite: `15 passed`;
- Ruff: `All checks passed`.

## Contract hashes

| Artifact | SHA-256 |
|---|---|
| audit-metadata-v1.schema.json | `99a80e1fbd3518c293901be039acca1357a2bed747498d9f38e6b45fcd89e8c1` |
| governed-knowledge-response-v1.schema.json | `d5dc9af467010177fc86814386689e7ac225c11e22fe1c4a1cdbf420e44b2599` |
| knowledge-capability-v1.schema.json | `c6294a32d8f119d3141c03857907991bae2683e7dc66ead17dd03263c5b1474e` |
| knowledge-query-v1.schema.json | `b09fa4f91bb5bbed32f061668718b19a02c78d8e24b12bc86243bad57059f741` |
| safe-error-v1.schema.json | `0183c3fdf3a5735b71afa0c9769cf7c73440b52cb124996bce0ba0f180e76826` |
| openapi-knowledge-v1.yaml | `7c4b39d429b40ef87fb2730dda9d85ba67fbd835dcfe70036592d377365904cc` |

CP00 permits local CP01 implementation. Capabilities remain unavailable until their dependency and
checkpoint evidence is independently accepted.
