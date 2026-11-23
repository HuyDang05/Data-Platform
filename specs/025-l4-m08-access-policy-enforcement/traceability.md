# Requirements Traceability

## Implementation candidate status — 2026-11-22

- Contract/domain/application/adapter/surface implementation: complete as a disabled-by-default
  local candidate.
- Focused M08 validation: 28 passed, 89.61% branch coverage, Ruff PASS, strict mypy PASS.
- Layer 4 regression: 405 passed.
- CP00 remains BLOCKED pending owner acceptance; CP01 is local candidate PASS only.
- CP02-CP06 remain BLOCKED on the real producer, policy-authority, store, race and transport gates
  listed below. No local result promotes those checkpoints.

The table maps specification requirements to planned components, primary tests and checkpoint
evidence. Checkpoint acceptance still requires the evidence classification defined in the spec.

| Requirements | Planned components | Primary verification | Checkpoints |
|---|---|---|---|
| FR01-FR04 | policy reader, PRE, principal/policy DTOs | anonymous, forged, cross-tenant, invalid/expired/revoked/checksum fixtures | CP00-01, CP06 |
| FR05-FR08 | grant/filter domain, PRE, context fingerprint | purpose/scope/mode/asset/source/classification/row/field/history matrix; replay tests | CP00-02 |
| FR09 | M02-M07 context adapters | DTO/schema parity; mandatory-obligation loss tests | CP00-01, CP05 |
| FR10-FR11 | capability evaluator/proof | missing/wrong-stage/wrong-checksum proof; zero-call assertions | CP00, CP02-04 |
| FR12 | PRE, M04 snapshot adapter | CURRENT/PINNED/historical reason matrix; no head call on denial | CP02, CP06 |
| FR13-FR14 | hit authorizer | malformed/stale metadata, pre-top-k and pre-path isolation | CP02-05, CP06 |
| FR15-FR18 | POST transformer, graph repair | all-surface duplicate leak mutation; address coverage; support/status downgrade | CP01, CP05-06 |
| FR19-FR21 | revalidation adapter/use case, M01 retry handoff | policy/head/asset races; required/optional failures; one whole retry | CP05-06 |
| FR22-FR25 | safe error/audit, cursor binding, transport composition | enumeration, leak scan, context mismatch, REST/internal/MCP parity | CP01, CP05-06 |
| FR26-FR27 | bounds, canonical ordering/fingerprints | deadline/output-limit/property/determinism/performance tests | CP01, CP06 |
| FR28-FR29 | public V1 contracts, architecture and evidence gates | breaking-change/schema parity/import checks; evidence classification audit | CP00-06 |

## Acceptance scenario map

| Scenario | Expected controlling tests | Evidence |
|---|---|---|
| AC01-AC05 | PRE denial/forgery/tenant/purpose/policy suite with exact zero-call spies | CP01 |
| AC06 | whole-output mask consistency and context binding | CP01, CP05 |
| AC07-AC09 | vector pre-top-k, unsupported dimension, graph pre-path isolation | CP03-04 |
| AC10-AC12 | catalog-safe projection and CURRENT/PINNED omission/history cases | CP02, CP06 |
| AC13-AC14 | policy/head/revoke race matrix and immutable attempt retry | CP06 |
| AC15 | malformed metadata-only hit denial before M07 | CP02-05 |
| AC16-AC17 | required/optional support removal and store failure status repair | CP05-06 |
| AC18 | same-fixture cross-transport decision/fingerprint/filter/action/audit equality | CP01, CP06 |
| AC19 | cursor/future-cache dimension mismatch rejection | CP05-06 |
| AC20 | response/audit/log/error forbidden-token and mutation leak scan | CP01, CP06 |
| AC21 | masking-without-prefilter proof produces zero producer calls | CP02-04 |

## Contract-to-owner handoffs

| Contract | Producer | Consumer | Acceptance condition |
|---|---|---|---|
| Verified principal | identity boundary/M01 | M08 PRE | server provenance; client claims ignored |
| Policy snapshot | Layer 5 owner or governed PoC | M08 | accepted version/checksum/revoke semantics |
| Authorized context | M08 | M01, M02-M07 adapters | strict V1; fingerprint and all obligations preserved |
| Capability proof | M02-M06 producer adapter | M08/M01 | contract checksum and correct limiting stage |
| Hit descriptor/decision | producer/M08 | M08/M01/M07 | metadata complete; denied hits never reach M07 |
| Provisional composition | M07 | M08 POST | accepted addresses, target graph, binding and checksum |
| Revalidation authority | policy owner, M06/L3-M04 | M08/M01 | latest state; release/retry/deny semantics accepted |
| Safe audit projection | M08 | M01/audit owner | allowlist and audit-view authorization accepted |

## Readiness rule

No row is READY because a file or fake exists. CP00 requires reviewed contracts; CP02-CP05 require
the named producer/handoff acceptance; CP06 requires same-SHA real-dependency evidence. Until then,
the affected capability stays disabled and status remains BLOCKED/local candidate.
