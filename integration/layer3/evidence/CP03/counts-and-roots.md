# CP03 counts and roots

Command: `.venv\\Scripts\\python.exe -m pytest tests/layer3/e2e/checkpoints/test_cp03_curated_store.py -q --no-cov`

| Group | Expected | Verified/accepted | Failed | Omitted | Replay duplicates |
| --- | ---: | ---: | ---: | ---: | ---: |
| ENTITY_RESOLUTION v1 | 3 | 3 | 0 | 0 | 0 |
| NORMALIZED_TEXT v1 | 120 | 120 | 0 | 0 | 0 (120 unchanged) |
| SEMANTIC_ARTIFACTS v1 | 1 accepted | 1 | 0 | 1 rejected candidate | 0 |
| ENTITY_RESOLUTION v2 | 1 | 1 | 0 | 0 | 0 |

Roots are computed by `L3-M01-CURATED-ROOT-1` over canonical JSON and asserted stable on replay and
crash recovery; hashes are intentionally not copied here because the current evidence tree is not an
immutable commit. After activation, all v1 memberships are `HISTORICAL`; the v2 membership is
`CURRENT`. The completed-receipt identifiers are bound into visibility commands, but authoritative
receipt validation remains owned by the missing L3-M04 dependency.
