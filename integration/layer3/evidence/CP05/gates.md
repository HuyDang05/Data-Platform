# CP05 gate results

| Gate | Result | Detail |
| --- | --- | --- |
| Contract registry/schema verification | PASS | 70 schemas |
| M03 focused contract/unit/architecture/security/fake integration | PASS | 26 passed |
| M03 real Neo4j capability | BLOCKED | approved target variables absent; one explicit skip |
| Architecture checker | PASS | `{"ok": true, "violations": []}` |
| Focused M03/foundation mypy | PASS | 53 source files |
| Full repository tests without coverage | PASS | 1426 passed, 14 skipped, 355.03s |
| Full repository Ruff | FAIL outside M03 | existing import order in `scripts/inspect_database_schemas.py` |
| Full repository mypy | FAIL outside M03 | seven existing M05/Layer5 errors |
| Real E2E/security/performance | BLOCKED | Neo4j and M04 unavailable |

No skip, fake repository result or local pass is counted as CP05 acceptance.
