# Quickstart and Validation Lanes

This is a planning artifact. Commands become runnable after implementation; passing local commands
produces **local candidate** evidence only. It does not unblock CP02-CP06 or release.

## Prerequisites

- Checkout the feature implementation on baseline-compatible source.
- Use Python 3.12 and the repository-managed virtual environment.
- Keep the M08 runtime capability disabled unless the corresponding checkpoint is accepted.
- Do not change `integration/layer4/checkpoints.md` from fake/fixture evidence.

## 1. Contract and architecture checks

```powershell
.venv\Scripts\python.exe -m jsonschema -i specs/025-l4-m08-access-policy-enforcement/contracts/examples/policy-decision.allow.json specs/025-l4-m08-access-policy-enforcement/contracts/policy-decision-v1.schema.json
.venv\Scripts\python.exe -m pytest tests/layer4/contract/access_policy tests/layer4/architecture/access_policy -q
.venv\Scripts\ruff.exe check src/data_platform/layer4/access_policy tests/layer4
.venv\Scripts\mypy.exe src/data_platform/layer4/access_policy
```

Expected: strict schemas reject unknown fields/states; public DTO/schema parity holds; domain has no
framework/import leakage; no new storage or direct private-module dependency exists.

## 2. CP01 local PRE/POST lane

```powershell
.venv\Scripts\python.exe -m pytest tests/layer4/unit/access_policy tests/layer4/security/access_policy -q
.venv\Scripts\python.exe -m pytest tests/layer4/integration/access_policy -m "cp01 and local_candidate" -q
```

Required fixtures include anonymous, forged authority, cross-tenant, denied purpose, invalid policy,
non-widening intersection, context replay, duplicate sensitive values on every M07 surface, malformed
RFC 6901 pointers, support removal and safe audit/error projections.

Expected: all PRE denials make zero prohibited calls; POST transforms a copy and repairs status;
evidence is stored under `integration/layer4/evidence/CP01` with exact SHA and `local_candidate` label.

## 3. Producer contract lanes

Run only after the relevant public producer contract and capability proof are accepted.

```powershell
.venv\Scripts\python.exe -m pytest tests/layer4/e2e/access_policy -m cp02 -q
.venv\Scripts\python.exe -m pytest tests/layer4/e2e/access_policy -m cp03 -q
.venv\Scripts\python.exe -m pytest tests/layer4/e2e/access_policy -m cp04 -q
.venv\Scripts\python.exe -m pytest tests/layer4/e2e/access_policy -m cp05 -q
```

- CP02: structured/lineage filtering before read/limit; historical access and pin semantics.
- CP03: vector exclusion before top-k; denied candidates affect neither rank nor count.
- CP04: graph exclusion before traversal/path selection; denied topology is never observed.
- CP05: accepted M07 address coverage, every obligation applied, citation/source graph repaired.

Any missing dimension/stage proof must produce `L4-FILTER-UNSUPPORTED` or `NOT_READY` and zero calls to
the affected producer. Broad-read then trim is a test failure.

## 4. CP06 release-candidate lane

```powershell
.venv\Scripts\python.exe -m pytest tests/layer4/e2e/access_policy -m "cp06 and real_dependencies" -q
.venv\Scripts\python.exe -m pytest tests/layer4/performance/access_policy -m cp06 -q
```

Use the real four-store path, real policy/pin authority, every enabled transport and one exact commit
SHA. Inject policy revision/revoke, head advance, asset revoke, authority timeout and deadline races.
Scan response/audit/log/error artifacts for raw query, token, vector, PII, snippet, policy rule,
SQL/Cypher, endpoint and DSN.

Expected: original eligible pins release; eligible changes wholly retry once; revoke/unverifiable
authority denies; attempts never mix; REST/internal/MCP governance is identical; bounded p95 budgets
and output limits pass.

## 5. Evidence and rollback checks

Each evidence pack records commit SHA, dependency versions, contract checksums, fixtures, command,
exit code, timestamps, artifact hashes and classification. On failure, leave the M08 capability off,
preserve accepted V1 contracts and owner data, record the failed gate, and do not weaken filters,
POST, revalidation or audit controls.
