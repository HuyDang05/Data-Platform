# CP03 security evidence

| Case | Local result | Production evidence |
| --- | --- | --- |
| Cross-tenant identifiers/references | denied by DTO/application/repository tests | PostgreSQL RLS/grant lane pending |
| Insufficient role | denied (`ROLE_DENIED`) | Layer 4 policy integration pending |
| Historical scope | auditor/admin only | external consumer acceptance pending |
| Restricted value | masked unless `pii` scope | raw-table grant proof pending |
| Missing/cross-tenant reference | write rejected | L3-M04 live resolver pending |
| Error/audit leakage | safe codes/counts/identifiers only | log-platform scan pending |

Commands: L3 security tests and architecture tests pass locally. Migration SQL statically defines
separate migrator/writer/reader roles and revokes public access, but T080 remains open because those
grants were not exercised against PostgreSQL. Sanitized evidence scan found zero secrets or raw PII.
